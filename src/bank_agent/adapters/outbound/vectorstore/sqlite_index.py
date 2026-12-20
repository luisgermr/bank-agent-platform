"""SqliteVectorIndex: un archivo SQLite por embedder, búsqueda exacta por coseno con numpy."""

import sqlite3
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from bank_agent.adapters.outbound.vectorstore.scoring import top_k
from bank_agent.application.ports import IndexNotFoundError, Vector
from bank_agent.domain.models import Chunk, RetrievedChunk

SCHEMA_VERSION = "1"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
    document_title TEXT NOT NULL,
    section TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    text TEXT NOT NULL,
    vector BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
"""


def index_path(directory: Path, embedder_id: str) -> Path:
    return directory / f"{embedder_id}.sqlite"


class SqliteVectorIndex:
    """Conexión perezosa: no toca el archivo hasta la primera operación."""

    def __init__(self, path: Path, embedder_id: str, dimensions: int, *, create: bool) -> None:
        self._path = path
        self._embedder_id = embedder_id
        self._dimensions = dimensions
        self._create = create
        self._conn: sqlite3.Connection | None = None
        self._cache: tuple[list[Chunk], np.ndarray] | None = None

    @classmethod
    def for_indexing(
        cls, directory: Path, embedder_id: str, dimensions: int
    ) -> "SqliteVectorIndex":
        return cls(index_path(directory, embedder_id), embedder_id, dimensions, create=True)

    @classmethod
    def open_existing(
        cls, directory: Path, embedder_id: str, dimensions: int
    ) -> "SqliteVectorIndex":
        """Abre un índice existente, lo valida y lo carga en memoria."""
        index = cls(index_path(directory, embedder_id), embedder_id, dimensions, create=False)
        index._load()
        return index

    def _connection(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        if not self._create and not self._path.is_file():
            raise IndexNotFoundError(f"no hay índice en {self._path}: ejecuta `bank-agent index`")
        if self._create:
            self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path)
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            self._init_meta(conn)
        except BaseException:
            conn.close()
            raise
        self._conn = conn
        return conn

    def _init_meta(self, conn: sqlite3.Connection) -> None:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        meta: dict[str, str] = {}
        if "meta" in tables:
            meta = dict(conn.execute("SELECT key, value FROM meta"))
        if meta.get("embedder_id") == self._embedder_id and meta.get("schema_version") == (
            SCHEMA_VERSION
        ):
            return
        if not self._create:
            raise IndexNotFoundError(
                f"el índice {self._path} no corresponde al embedder {self._embedder_id}: "
                "ejecuta `bank-agent index`"
            )
        with conn:
            for table in ("chunks", "documents", "meta"):
                conn.execute(f"DROP TABLE IF EXISTS {table}")  # nombres fijos
            conn.executescript(_SCHEMA)
            conn.executemany(
                "INSERT INTO meta (key, value) VALUES (?, ?)",
                [
                    ("embedder_id", self._embedder_id),
                    ("dimensions", str(self._dimensions)),
                    ("schema_version", SCHEMA_VERSION),
                ],
            )

    async def upsert_document(
        self,
        document_id: str,
        content_hash: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
    ) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("fragmentos y vectores deben coincidir")
        conn = self._connection()
        rows = [
            (
                c.chunk_id,
                document_id,
                c.document_title,
                c.section,
                c.ordinal,
                c.text,
                np.asarray(v, dtype=np.float32).tobytes(),
            )
            for c, v in zip(chunks, vectors, strict=True)
        ]
        with conn:  # una transacción por documento
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
            conn.execute(
                "INSERT INTO documents (document_id, content_hash) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET content_hash = excluded.content_hash",
                (document_id, content_hash),
            )
            conn.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        self._cache = None

    async def delete_document(self, document_id: str) -> None:
        conn = self._connection()
        with conn:
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
            conn.execute("DELETE FROM documents WHERE document_id = ?", (document_id,))
        self._cache = None

    async def document_hashes(self) -> Mapping[str, str]:
        rows = self._connection().execute("SELECT document_id, content_hash FROM documents")
        return dict(rows.fetchall())

    def _load(self) -> tuple[list[Chunk], np.ndarray]:
        if self._cache is not None:
            return self._cache
        rows = (
            self._connection()
            .execute(
                "SELECT chunk_id, document_id, document_title, section, ordinal, text, vector "
                "FROM chunks ORDER BY chunk_id"
            )
            .fetchall()
        )
        chunks = [Chunk(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]
        matrix = (
            np.vstack([np.frombuffer(r[6], dtype=np.float32) for r in rows])
            if rows
            else np.zeros((0, self._dimensions), dtype=np.float32)
        )
        self._cache = (chunks, matrix)
        return self._cache

    async def search(self, vector: Vector, k: int) -> list[RetrievedChunk]:
        chunks, matrix = self._load()
        return top_k(vector, chunks, matrix, k)

    async def count(self) -> int:
        row = self._connection().execute("SELECT COUNT(*) FROM chunks").fetchone()
        return int(row[0])

    async def embedder_id(self) -> str:
        return self._embedder_id

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
