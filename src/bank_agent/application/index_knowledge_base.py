"""Caso de uso IndexKnowledgeBase: sincronización idempotente de la base documental."""

from bank_agent.application.ports import Chunker, DocumentSource, Embedder, VectorIndex
from bank_agent.domain.models import IndexReport


class EmptyKnowledgeBaseError(Exception):
    """La fuente no tiene documentos; el índice no se toca."""


class IndexKnowledgeBase:
    def __init__(
        self,
        source: DocumentSource,
        chunker: Chunker,
        embedder: Embedder,
        index: VectorIndex,
    ) -> None:
        self._source = source
        self._chunker = chunker
        self._embedder = embedder
        self._index = index

    async def execute(self) -> IndexReport:
        documents = sorted(await self._source.list_documents(), key=lambda d: d.document_id)
        if not documents:
            raise EmptyKnowledgeBaseError("no hay documentos")
        indexed = dict(await self._index.document_hashes())
        added = updated = unchanged = 0
        for document in documents:
            previous = indexed.get(document.document_id)
            if previous == document.content_hash:
                unchanged += 1
                continue
            chunks = self._chunker.split(document)
            batch = await self._embedder.embed([chunk.embedding_text for chunk in chunks])
            await self._index.upsert_document(
                document.document_id, document.content_hash, chunks, batch.vectors
            )
            if previous is None:
                added += 1
            else:
                updated += 1
        current = {d.document_id for d in documents}
        removed = 0
        for document_id in sorted(set(indexed) - current):
            await self._index.delete_document(document_id)
            removed += 1
        return IndexReport(added, updated, unchanged, removed, await self._index.count())
