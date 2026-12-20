"""Caso de uso de indexación con dobles de los puertos."""

import pytest

from bank_agent.adapters.outbound.knowledge_base.markdown_chunker import MarkdownSectionChunker
from bank_agent.adapters.outbound.models.fake import HashingEmbedder
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.application.index_knowledge_base import EmptyKnowledgeBaseError, IndexKnowledgeBase
from bank_agent.domain.models import Document, Section, content_hash


class _Source:
    def __init__(self, documents: list[Document]) -> None:
        self.documents = documents

    async def list_documents(self) -> list[Document]:
        return list(self.documents)


def _doc(document_id: str, text: str) -> Document:
    return Document(document_id, document_id.upper(), (Section("S", text),), content_hash(text))


async def test_sincroniza_anade_actualiza_conserva_y_elimina() -> None:
    source = _Source([_doc("b", "uno"), _doc("a", "dos")])
    index = InMemoryVectorIndex()
    use_case = IndexKnowledgeBase(source, MarkdownSectionChunker(), HashingEmbedder(), index)
    first = await use_case.execute()
    assert (first.added, first.updated, first.unchanged, first.removed, first.chunks) == (
        2,
        0,
        0,
        0,
        2,
    )
    source.documents = [_doc("a", "dos"), _doc("c", "tres")]
    second = await use_case.execute()
    assert (second.added, second.updated, second.unchanged, second.removed) == (1, 0, 1, 1)
    source.documents = [_doc("a", "cambiado"), _doc("c", "tres")]
    third = await use_case.execute()
    assert (third.added, third.updated, third.unchanged, third.removed) == (0, 1, 1, 0)
    assert set(await index.document_hashes()) == {"a", "c"}


async def test_sin_documentos_falla_sin_tocar_el_indice() -> None:
    index = InMemoryVectorIndex()
    use_case = IndexKnowledgeBase(_Source([]), MarkdownSectionChunker(), HashingEmbedder(), index)
    with pytest.raises(EmptyKnowledgeBaseError):
        await use_case.execute()
    assert await index.count() == 0
