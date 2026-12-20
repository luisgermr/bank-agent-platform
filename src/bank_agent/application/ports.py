"""Puertos de salida (`typing.Protocol`) y excepciones de puerto."""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from bank_agent.domain.models import Chunk, Document, RetrievedChunk, TokenUsage

Vector = tuple[float, ...]
AttributeValue = str | int | float | bool | Sequence[str] | Sequence[int] | Sequence[float]


class ModelProviderError(Exception):
    """Fallo del proveedor de modelos (red, HTTP, esquema de salida inválido...)."""


class IndexNotFoundError(Exception):
    """No hay índice o pertenece a otro embedder."""


class DocumentFormatError(Exception):
    """Documento de la base documental mal formado; el mensaje nombra archivo y defecto."""


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vectors: tuple[Vector, ...]
    usage: TokenUsage
    model_id: str


@dataclass(frozen=True, slots=True)
class GeneratedAnswer:
    text: str
    has_answer: bool
    cited_chunk_ids: tuple[str, ...]
    usage: TokenUsage
    model_id: str


class Embedder(Protocol):
    @property
    def embedder_id(self) -> str:
        """Identifica el índice (`<embedder_id>.sqlite`)."""
        ...

    @property
    def model_id(self) -> str:
        """Clave de la tabla de precios."""
        ...

    @property
    def dimensions(self) -> int: ...

    async def embed(
        self, texts: Sequence[str], *, timeout_s: float | None = None
    ) -> EmbeddingBatch: ...


class AnswerGenerator(Protocol):
    @property
    def provider_name(self) -> str: ...

    @property
    def model_id(self) -> str: ...

    async def generate(
        self,
        question: str,
        chunks: Sequence[RetrievedChunk],
        max_output_tokens: int,
        *,
        timeout_s: float | None = None,
    ) -> GeneratedAnswer: ...


class VectorIndex(Protocol):
    async def upsert_document(
        self,
        document_id: str,
        content_hash: str,
        chunks: Sequence[Chunk],
        vectors: Sequence[Vector],
    ) -> None: ...

    async def delete_document(self, document_id: str) -> None: ...

    async def document_hashes(self) -> Mapping[str, str]: ...

    async def search(self, vector: Vector, k: int) -> list[RetrievedChunk]: ...

    async def count(self) -> int: ...

    async def embedder_id(self) -> str: ...


class DocumentSource(Protocol):
    async def list_documents(self) -> list[Document]: ...


class Chunker(Protocol):
    def split(self, document: Document) -> list[Chunk]: ...


class Telemetry(Protocol):
    def span(
        self, name: str, attributes: Mapping[str, AttributeValue] | None = None
    ) -> AbstractContextManager[None]:
        """Abre un tramo hijo del activo; al salir con excepción la registra."""
        ...

    def set_attributes(self, attributes: Mapping[str, AttributeValue]) -> None:
        """Atributos del tramo activo."""
        ...

    def record_error(self, error: BaseException) -> None: ...

    def current_trace_id(self) -> str:
        """32 hex."""
        ...


class Clock(Protocol):
    def monotonic(self) -> float: ...
