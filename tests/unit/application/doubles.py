"""Dobles de los puertos para pruebas de aplicación (y reutilizables en integración)."""

import asyncio
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from bank_agent.adapters.outbound.knowledge_base.markdown_chunker import MarkdownSectionChunker
from bank_agent.adapters.outbound.knowledge_base.markdown_source import MarkdownDocumentSource
from bank_agent.adapters.outbound.models.fake import FakeAnswerGenerator, HashingEmbedder
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.application.index_knowledge_base import IndexKnowledgeBase
from bank_agent.application.ports import AttributeValue, Embedder, EmbeddingBatch, VectorIndex
from bank_agent.domain.cost import CostEstimator, ModelPrice
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.models import Chunk, QuestionRequest
from bank_agent.domain.retrieval import RetrievalPolicy

KB_DIR = Path(__file__).resolve().parents[3] / "data" / "kb"
PRICES = {
    "fake-chat-v1": ModelPrice(Decimal("1.00"), Decimal("2.00")),
    "fake-hashing-512-v1": ModelPrice(Decimal("0.10"), Decimal("0.00")),
}
RAG_1 = "¿Cómo bloqueo mi tarjeta si me la roban?"


class FakeClock:
    """Reloj controlable: cada lectura avanza `step` segundos."""

    def __init__(self, step: float = 0.0) -> None:
        self.now = 0.0
        self._step = step

    def monotonic(self) -> float:
        value = self.now
        self.now += self._step
        return value


@dataclass
class RecordedSpan:
    name: str
    attributes: dict[str, AttributeValue] = field(default_factory=dict)
    errors: list[BaseException] = field(default_factory=list)
    exception: BaseException | None = None


class RecordingTelemetry:
    def __init__(self) -> None:
        self.spans: list[RecordedSpan] = []
        self._stack: list[RecordedSpan] = []

    @contextmanager
    def span(
        self, name: str, attributes: Mapping[str, AttributeValue] | None = None
    ) -> Iterator[None]:
        recorded = RecordedSpan(name, dict(attributes or {}))
        self.spans.append(recorded)
        self._stack.append(recorded)
        try:
            yield
        except BaseException as error:
            recorded.exception = error
            raise
        finally:
            self._stack.pop()

    def set_attributes(self, attributes: Mapping[str, AttributeValue]) -> None:
        self._stack[-1].attributes.update(attributes)

    def record_error(self, error: BaseException) -> None:
        self._stack[-1].errors.append(error)

    def current_trace_id(self) -> str:
        return "0" * 32

    def named(self, name: str) -> RecordedSpan:
        return next(span for span in self.spans if span.name == name)

    def names(self) -> list[str]:
        return [span.name for span in self.spans]


class CountingEmbedder:
    """Envuelve un `Embedder` y cuenta las llamadas."""

    def __init__(self, inner: Embedder) -> None:
        self._inner = inner
        self.calls = 0

    @property
    def embedder_id(self) -> str:
        return self._inner.embedder_id

    @property
    def model_id(self) -> str:
        return self._inner.model_id

    @property
    def dimensions(self) -> int:
        return self._inner.dimensions

    async def embed(
        self, texts: Sequence[str], *, timeout_s: float | None = None
    ) -> EmbeddingBatch:
        self.calls += 1
        return await self._inner.embed(texts, timeout_s=timeout_s)


class FailingSearchIndex(InMemoryVectorIndex):
    """Índice cuya búsqueda lanza `RuntimeError` (API-9)."""

    async def search(self, vector: Sequence[float], k: int) -> list:  # type: ignore[type-arg]  # prueba
        raise RuntimeError("fallo interno simulado")


_KB_CACHE: dict[str, InMemoryVectorIndex] = {}


def kb_index(kb_dir: Path = KB_DIR) -> InMemoryVectorIndex:
    """Índice en memoria con la base documental (calculado una vez por directorio)."""
    key = str(kb_dir)
    if key not in _KB_CACHE:
        index = InMemoryVectorIndex()
        use_case = IndexKnowledgeBase(
            MarkdownDocumentSource(kb_dir), MarkdownSectionChunker(), HashingEmbedder(), index
        )
        # `asyncio.run` no puede llamarse con un bucle activo: se ejecuta en un hilo aparte.
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(asyncio.run, use_case.execute()).result()
        _KB_CACHE[key] = index
    return _KB_CACHE[key]


def chunk(
    chunk_id: str = "c1", title: str = "Título", section: str = "Sección", text: str = "x"
) -> Chunk:
    return Chunk(chunk_id, "doc", title, section, 0, text)


@dataclass
class Rig:
    use_case: AnswerQuestion
    telemetry: RecordingTelemetry
    generator: FakeAnswerGenerator
    embedder: CountingEmbedder
    clock: FakeClock


def make_rig(
    *,
    generator: FakeAnswerGenerator | None = None,
    index: VectorIndex | None = None,
    top_k: int = 4,
    min_score: float = -1.0,
    max_duration_s: float = 5.0,
    max_model_calls: int = 4,
    max_cost_usd: Decimal = Decimal("0.01"),
    max_output_tokens: int = 400,
    capture_content: bool = False,
) -> Rig:
    telemetry = RecordingTelemetry()
    generator = generator or FakeAnswerGenerator()
    embedder = CountingEmbedder(HashingEmbedder())
    clock = FakeClock()
    use_case = AnswerQuestion(
        embedder=embedder,
        index=index or kb_index(),
        generator=generator,
        telemetry=telemetry,
        clock=clock,
        estimator=CostEstimator(PRICES),
        retrieval=RetrievalPolicy(top_k, min_score),
        limits=RequestLimits(max_duration_s, max_model_calls, max_cost_usd, max_output_tokens),
        capture_content=capture_content,
    )
    return Rig(use_case, telemetry, generator, embedder, clock)


def request(question: str, customer_id: str = "cli-001") -> QuestionRequest:
    return QuestionRequest(customer_id, question.strip())
