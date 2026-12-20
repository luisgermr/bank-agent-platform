"""IDX-2..IDX-6, IDX-8, IDX-9: indexación contra SQLite y Markdown reales."""

import shutil
import sqlite3
from collections.abc import Sequence
from pathlib import Path

import pytest

from bank_agent.adapters.outbound.knowledge_base.markdown_chunker import MarkdownSectionChunker
from bank_agent.adapters.outbound.knowledge_base.markdown_source import MarkdownDocumentSource
from bank_agent.adapters.outbound.models.fake import HashingEmbedder
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.adapters.outbound.vectorstore.sqlite_index import SqliteVectorIndex
from bank_agent.application.index_knowledge_base import (
    EmptyKnowledgeBaseError,
    IndexKnowledgeBase,
)
from bank_agent.application.ports import EmbeddingBatch, ModelProviderError
from bank_agent.domain.models import Document, IndexReport, Section

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "kb"


class CountingEmbedder(HashingEmbedder):
    """HashingEmbedder que cuenta llamadas y puede fallar con cierto texto."""

    def __init__(self, fail_on: str | None = None) -> None:
        self.calls = 0
        self._fail_on = fail_on

    async def embed(
        self, texts: Sequence[str], *, timeout_s: float | None = None
    ) -> EmbeddingBatch:
        self.calls += 1
        if self._fail_on is not None and any(self._fail_on in t for t in texts):
            raise ModelProviderError("fallo simulado del proveedor")
        return await super().embed(texts, timeout_s=timeout_s)


def _kb(tmp_path: Path) -> Path:
    kb = tmp_path / "kb"
    shutil.copytree(FIXTURES, kb)
    return kb


def _use_case(
    kb: Path, tmp_path: Path, embedder: CountingEmbedder | None = None
) -> tuple[IndexKnowledgeBase, CountingEmbedder, Path]:
    embedder = embedder or CountingEmbedder()
    index = SqliteVectorIndex.for_indexing(tmp_path / "index", embedder.embedder_id, 512)
    use_case = IndexKnowledgeBase(
        MarkdownDocumentSource(kb), MarkdownSectionChunker(), embedder, index
    )
    return use_case, embedder, tmp_path / "index" / f"{embedder.embedder_id}.sqlite"


def _dump(path: Path) -> dict[str, tuple[str, str, str, int, str, bytes]]:
    with sqlite3.connect(path) as conn:
        rows = conn.execute(
            "SELECT chunk_id, document_id, document_title, section, ordinal, text, vector "
            "FROM chunks"
        ).fetchall()
    return {r[0]: (r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows}


async def test_idx_2_reindexar_sin_cambios_no_llama_al_embedder(tmp_path: Path) -> None:
    """IDX-2."""
    use_case, embedder, path = _use_case(_kb(tmp_path), tmp_path)
    first = await use_case.execute()
    before = _dump(path)
    calls = embedder.calls
    second = await use_case.execute()
    assert first == IndexReport(3, 0, 0, 0, first.chunks)
    assert second == IndexReport(0, 0, 3, 0, first.chunks)
    assert embedder.calls == calls
    assert _dump(path) == before


async def test_idx_3_documento_editado_se_actualiza_y_los_demas_no_cambian(
    tmp_path: Path,
) -> None:
    """IDX-3."""
    kb = _kb(tmp_path)
    use_case, _, path = _use_case(kb, tmp_path)
    await use_case.execute()
    before = _dump(path)
    old_a = {v[4] for v in before.values() if v[0] == "a"}
    (kb / "a.md").write_text(
        "# Documento alfa\n\n## Primera sección\nTexto editado sobre otro asunto distinto.\n",
        encoding="utf-8",
    )
    report = await use_case.execute()
    after = _dump(path)
    assert (report.added, report.updated, report.unchanged, report.removed) == (0, 1, 2, 0)
    # El id de un fragmento es estable (documento|sección|ordinal): lo que cambia es su contenido.
    assert not old_a & {v[4] for v in after.values()}
    assert any(v[0] == "a" and "editado" in v[4] for v in after.values())
    assert {k: v for k, v in before.items() if v[0] != "a"} == {
        k: v for k, v in after.items() if v[0] != "a"
    }


async def test_idx_4_documento_borrado_se_elimina_del_indice(tmp_path: Path) -> None:
    """IDX-4."""
    kb = _kb(tmp_path)
    use_case, _, path = _use_case(kb, tmp_path)
    await use_case.execute()
    (kb / "b.md").unlink()
    report = await use_case.execute()
    assert report.removed == 1
    assert all(v[0] != "b" for v in _dump(path).values())


async def test_idx_5_documento_nuevo_se_anade(tmp_path: Path) -> None:
    """IDX-5."""
    kb = _kb(tmp_path)
    use_case, _, _ = _use_case(kb, tmp_path)
    await use_case.execute()
    (kb / "d.md").write_text("# Documento delta\n\n## Sección\nTexto nuevo de prueba.\n", "utf-8")
    report = await use_case.execute()
    assert (report.added, report.updated, report.unchanged, report.removed) == (1, 0, 3, 0)


def _body(length: int) -> str:
    return ("palabra " * 300)[: length - 1] + "x"


def _overlap(left: str, right: str) -> int:
    return max((n for n in range(len(left) + 1) if left.endswith(right[:n])), default=0)


@pytest.mark.parametrize("length", [999, 1000])
def test_idx_6_seccion_hasta_1000_caracteres_es_un_fragmento(length: int) -> None:
    """IDX-6."""
    document = Document("d", "T", (Section("S", _body(length)),), "h")
    chunks = MarkdownSectionChunker().split(document)
    assert [c.ordinal for c in chunks] == [0]
    assert len(chunks[0].text) == length


def test_idx_6_1001_caracteres_son_dos_fragmentos_con_solape_acotado() -> None:
    """IDX-6."""
    document = Document("d", "T", (Section("S", _body(1001)),), "h")
    chunks = MarkdownSectionChunker().split(document)
    assert [c.ordinal for c in chunks] == [0, 1]
    assert {c.section for c in chunks} == {"S"}
    assert all(len(c.text) <= 1000 for c in chunks)
    assert 0 < _overlap(chunks[0].text, chunks[1].text) <= 150
    assert len({c.chunk_id for c in chunks}) == 2


async def test_idx_8_fallo_del_proveedor_deja_completos_los_anteriores(tmp_path: Path) -> None:
    """IDX-8: a y b completos, ningún fragmento de c."""
    use_case, _, path = _use_case(
        _kb(tmp_path), tmp_path, CountingEmbedder(fail_on="documento gamma")
    )
    with pytest.raises(ModelProviderError):
        await use_case.execute()
    stored = {v[0] for v in _dump(path).values()}
    assert stored == {"a", "b"}
    with sqlite3.connect(path) as conn:
        assert {r[0] for r in conn.execute("SELECT document_id FROM documents")} == {"a", "b"}
    # Idempotente: repetir sin el fallo completa c y deja a y b sin cambios.
    retry, _, _ = _use_case(_kb_existing(tmp_path), tmp_path)
    report = await retry.execute()
    assert (report.added, report.unchanged) == (1, 2)


def _kb_existing(tmp_path: Path) -> Path:
    return tmp_path / "kb"


async def test_idx_9_el_fragmento_conserva_origen(tmp_path: Path) -> None:
    """IDX-9: documento, título y sección al leer del índice."""
    embedder = HashingEmbedder()
    use_case, _, _ = _use_case(_kb(tmp_path), tmp_path)
    await use_case.execute()
    index = SqliteVectorIndex.open_existing(tmp_path / "index", embedder.embedder_id, 512)
    found = await index.search(embedder.vectorize("subsección anidada gamma"), 20)
    by_section = {(r.chunk.document_id, r.chunk.document_title, r.chunk.section) for r in found}
    assert ("c", "Documento gamma", "Sección con detalle > Subsección anidada") in by_section
    assert ("a", "Documento alfa", "Primera sección") in by_section
    index.close()


async def test_indice_en_memoria_equivale_al_de_sqlite(tmp_path: Path) -> None:
    kb = _kb(tmp_path)
    embedder = CountingEmbedder()
    memory = InMemoryVectorIndex(embedder.embedder_id)
    await IndexKnowledgeBase(
        MarkdownDocumentSource(kb), MarkdownSectionChunker(), embedder, memory
    ).execute()
    use_case, _, _ = _use_case(kb, tmp_path)
    await use_case.execute()
    sqlite_index = SqliteVectorIndex.open_existing(tmp_path / "index", embedder.embedder_id, 512)
    query = embedder.vectorize("préstamos y cuotas mensuales")
    expected = [(r.chunk.chunk_id, round(r.score, 4)) for r in await memory.search(query, 3)]
    actual = [(r.chunk.chunk_id, round(r.score, 4)) for r in await sqlite_index.search(query, 3)]
    assert actual == expected
    assert await memory.count() == await sqlite_index.count()
    await memory.delete_document("a")
    assert "a" not in await memory.document_hashes()
    sqlite_index.close()


async def test_base_vacia_no_toca_el_indice(tmp_path: Path) -> None:
    """Base sin documentos: error y el archivo de índice no se crea ni cambia."""
    empty = tmp_path / "vacia"
    empty.mkdir()
    use_case, _, path = _use_case(empty, tmp_path)
    with pytest.raises(EmptyKnowledgeBaseError, match="no hay documentos"):
        await use_case.execute()
    assert not path.exists()
