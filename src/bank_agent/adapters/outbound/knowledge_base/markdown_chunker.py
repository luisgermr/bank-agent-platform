"""MarkdownSectionChunker: una o más piezas (≤ 1 000 caracteres) por sección."""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from bank_agent.domain.models import Chunk, Document, make_chunk_id

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


class MarkdownSectionChunker:
    def __init__(self, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP) -> None:
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )

    def split(self, document: Document) -> list[Chunk]:
        """Fragmentos con `ordinal` consecutivo desde 0 dentro de cada sección."""
        chunks: list[Chunk] = []
        for section in document.sections:
            pieces = self._splitter.split_text(section.text) or [section.text]
            for ordinal, piece in enumerate(pieces):
                chunks.append(
                    Chunk(
                        chunk_id=make_chunk_id(document.document_id, section.name, ordinal),
                        document_id=document.document_id,
                        document_title=document.title,
                        section=section.name,
                        ordinal=ordinal,
                        text=piece,
                    )
                )
        return chunks
