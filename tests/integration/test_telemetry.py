"""TRC-1, TRC-3, TRC-5: trazas del caso de uso con `InMemorySpanExporter` y sockets bloqueados."""

from collections.abc import Iterator
from decimal import Decimal

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from bank_agent.adapters.outbound.clock import SystemClock
from bank_agent.adapters.outbound.models.fake import FakeAnswerGenerator, HashingEmbedder
from bank_agent.adapters.outbound.telemetry.otel import OpenTelemetryTelemetry
from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.bootstrap.settings import load_settings
from bank_agent.bootstrap.telemetry_setup import configure_telemetry
from bank_agent.domain.cost import CostEstimator
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.models import AnswerResult, AnswerStatus
from bank_agent.domain.retrieval import RetrievalPolicy
from tests.unit.application.doubles import PRICES, RAG_1, kb_index, request

QUESTION_API_1 = "¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"


@pytest.fixture
def exporter(monkeypatch: pytest.MonkeyPatch) -> Iterator[InMemorySpanExporter]:
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)
    memory = InMemorySpanExporter()
    configure_telemetry(
        load_settings({}), extra_processors=[SimpleSpanProcessor(memory)], console=False
    )
    yield memory
    memory.clear()


def _use_case(
    generator: FakeAnswerGenerator | None = None, min_score: float = -1.0
) -> AnswerQuestion:
    return AnswerQuestion(
        embedder=HashingEmbedder(),
        index=kb_index(),
        generator=generator or FakeAnswerGenerator(),
        telemetry=OpenTelemetryTelemetry(),
        clock=SystemClock(),
        estimator=CostEstimator(PRICES),
        retrieval=RetrievalPolicy(4, min_score),
        limits=RequestLimits(5.0, 4, Decimal("0.01"), 400),
    )


def _span(exporter: InMemorySpanExporter, name: str) -> ReadableSpan:
    return next(s for s in exporter.get_finished_spans() if s.name == name)


async def _ask(use_case: AnswerQuestion, question: str) -> AnswerResult:
    return await use_case.execute(request(question))


async def test_trc_1_tramos_y_atributos_de_una_respuesta(exporter: InMemorySpanExporter) -> None:
    result = await _ask(_use_case(), QUESTION_API_1)
    assert result.answer.status is AnswerStatus.ANSWERED
    top = dict(_span(exporter, "answer_question").attributes or {})
    assert top["bank_agent.outcome"] == "answered"
    assert "bank_agent.latency_ms" in top
    assert top["gen_ai.provider.name"] == "fake"
    assert top["gen_ai.usage.input_tokens"] != 0
    assert top["gen_ai.usage.output_tokens"] != 0
    assert top["bank_agent.cost_usd"] != 0
    assert top["bank_agent.model_calls"] == 2
    retrieve = dict(_span(exporter, "rag.retrieve").attributes or {})
    assert retrieve["bank_agent.rag.k"] == 4
    assert retrieve["bank_agent.rag.min_score"] == -1.0
    assert retrieve["bank_agent.rag.candidates"] == 4
    assert retrieve["bank_agent.rag.chunks_used"] == 4
    assert len(retrieve["bank_agent.rag.chunk_ids"]) == 4  # type: ignore[arg-type]  # atributo OTel
    assert len(retrieve["bank_agent.rag.scores"]) == 4  # type: ignore[arg-type]  # atributo OTel
    names = {s.name for s in exporter.get_finished_spans()}
    assert {"rag.embed_query", "llm.generate"} <= names


async def test_trace_id_de_la_respuesta_es_el_de_los_tramos(exporter: InMemorySpanExporter) -> None:
    """Base de TRC-2: el puerto devuelve el id de la traza activa (32 hex)."""
    telemetry = OpenTelemetryTelemetry()
    with telemetry.span("probe"):
        trace_id = telemetry.current_trace_id()
    probe = _span(exporter, "probe")
    assert len(trace_id) == 32
    assert trace_id == format(probe.context.trace_id, "032x")


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("degraded", "degraded"),
        ("no_information", "no_information"),
        ("out_of_scope", "out_of_scope"),
    ],
)
async def test_trc_3_respuestas_sin_contenido_tambien_tienen_traza(
    exporter: InMemorySpanExporter, kind: str, status: str
) -> None:
    if kind == "degraded":
        use_case, question = _use_case(FakeAnswerGenerator("error")), RAG_1
    elif kind == "no_information":
        use_case, question = _use_case(min_score=0.99), RAG_1
    else:
        use_case, question = _use_case(), "¿Cuál es mi saldo?"
    await _ask(use_case, question)
    top = dict(_span(exporter, "answer_question").attributes or {})
    assert top["bank_agent.outcome"] == status
    assert "bank_agent.latency_ms" in top
    assert "gen_ai.usage.input_tokens" in top
    assert "gen_ai.usage.output_tokens" in top
    assert "bank_agent.cost_usd" in top
    if kind == "out_of_scope":
        assert top["gen_ai.usage.input_tokens"] == 0
        assert top["gen_ai.usage.output_tokens"] == 0
        assert top["bank_agent.cost_usd"] == 0
        assert {s.name for s in exporter.get_finished_spans()} == {"answer_question"}
    if kind == "degraded":
        assert top["bank_agent.degraded_reason"] == "provider_error"
        events = [e.name for e in _span(exporter, "llm.generate").events]
        assert "exception" in events


async def test_trc_5_sin_token_y_sin_red_la_peticion_termina(
    exporter: InMemorySpanExporter,
) -> None:
    """TRC-5: sin `LOGFIRE_TOKEN` y con sockets bloqueados (solo 127.0.0.1), sin error de red."""
    result = await _ask(_use_case(), QUESTION_API_1)
    assert result.answer.status is AnswerStatus.ANSWERED
    assert exporter.get_finished_spans()
