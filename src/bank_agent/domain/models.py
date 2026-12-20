"""Modelo de dominio: objetos inmutables sin E/S."""

import hashlib
import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

CUSTOMER_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")
QUESTION_MAX_LENGTH = 1000


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    NO_INFORMATION = "no_information"
    OUT_OF_SCOPE = "out_of_scope"
    DEGRADED = "degraded"


class DegradedReason(StrEnum):
    TIMEOUT = "timeout"
    MAX_MODEL_CALLS = "max_model_calls"
    MAX_COST = "max_cost"
    PROVIDER_ERROR = "provider_error"


def content_hash(text: str) -> str:
    """sha256 del texto normalizado a LF."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def make_chunk_id(document_id: str, section: str, ordinal: int) -> str:
    """Identificador estable: sha256(document_id | section | ordinal), 16 hex."""
    raw = f"{document_id}|{section}|{ordinal}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True, slots=True)
class Section:
    """Sección de un documento; `name` es la ruta de encabezados `Sección > Subsección`."""

    name: str
    text: str


@dataclass(frozen=True, slots=True)
class Document:
    document_id: str
    title: str
    sections: tuple[Section, ...]
    content_hash: str

    def __post_init__(self) -> None:
        if not self.document_id or not self.title:
            raise ValueError("un documento necesita identificador y título")
        if not self.sections:
            raise ValueError("un documento necesita al menos una sección")


@dataclass(frozen=True, slots=True)
class Chunk:
    chunk_id: str
    document_id: str
    document_title: str
    section: str
    ordinal: int
    text: str

    def __post_init__(self) -> None:
        if self.ordinal < 0:
            raise ValueError("el ordinal de un fragmento no puede ser negativo")

    @property
    def embedding_text(self) -> str:
        """Texto que se embebe: lleva delante `Título > Sección`."""
        return f"{self.document_title} > {self.section}\n{self.text}"


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk: Chunk
    score: float


@dataclass(frozen=True, slots=True)
class Source:
    document_id: str
    document_title: str
    section: str


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    def __post_init__(self) -> None:
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise ValueError("los tokens no pueden ser negativos")

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
        )


@dataclass(frozen=True, slots=True)
class Answer:
    text: str
    status: AnswerStatus
    sources: tuple[Source, ...] = ()

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("la respuesta no puede estar vacía")
        if self.sources and self.status is not AnswerStatus.ANSWERED:
            raise ValueError("solo una respuesta answered lleva fuentes")


@dataclass(frozen=True, slots=True)
class QuestionRequest:
    customer_id: str
    question: str

    def __post_init__(self) -> None:
        if CUSTOMER_ID_PATTERN.fullmatch(self.customer_id) is None:
            raise ValueError("customer_id no cumple el formato")
        if not self.question or len(self.question) > QUESTION_MAX_LENGTH:
            raise ValueError("la pregunta debe tener entre 1 y 1000 caracteres")
        if self.question != self.question.strip():
            raise ValueError("la pregunta no puede tener espacios en los extremos")


@dataclass(frozen=True, slots=True)
class RetrievalReport:
    k: int
    min_score: float
    candidates: tuple[RetrievedChunk, ...] = ()
    used: tuple[RetrievedChunk, ...] = ()


@dataclass(frozen=True, slots=True)
class AnswerResult:
    answer: Answer
    retrieval: RetrievalReport | None = None
    usage: TokenUsage = field(default_factory=TokenUsage)
    cost_usd: Decimal = Decimal(0)
    model_calls: int = 0
    degraded_reason: DegradedReason | None = None


@dataclass(frozen=True, slots=True)
class IndexReport:
    added: int
    updated: int
    unchanged: int
    removed: int
    chunks: int
