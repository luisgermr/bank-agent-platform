"""InMemoryVectorIndex: índice en memoria para pruebas y composición sin disco."""

from collections.abc import Mapping, Sequence

import numpy as np

from bank_agent.adapters.outbound.vectorstore.scoring import top_k
from bank_agent.application.ports import Vector
from bank_agent.domain.models import Chunk, RetrievedChunk


class InMemoryVectorIndex:
    def __init__(self, embedder_id: str = "fake-hashing-512-v1") -> None:
        self._embedder_id = embedder_id
        self._hashes: dict[str, str] = {}
        self._chunks: dict[str, list[tuple[Chunk, Vector]]] = {}

    async def upsert_document(
        self,
        document_id: str,
        content_hash: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
    ) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("fragmentos y vectores deben coincidir")
        self._hashes[document_id] = content_hash
        self._chunks[document_id] = list(zip(chunks, vectors, strict=True))

    async def delete_document(self, document_id: str) -> None:
        self._hashes.pop(document_id, None)
        self._chunks.pop(document_id, None)

    async def document_hashes(self) -> Mapping[str, str]:
        return dict(self._hashes)

    async def search(self, vector: Vector, k: int) -> list[RetrievedChunk]:
        pairs = [pair for doc in self._chunks.values() for pair in doc]
        if not pairs:
            return []
        matrix = np.asarray([v for _, v in pairs], dtype=np.float64)
        return top_k(vector, [c for c, _ in pairs], matrix, k)

    async def count(self) -> int:
        return sum(len(doc) for doc in self._chunks.values())

    async def embedder_id(self) -> str:
        return self._embedder_id
