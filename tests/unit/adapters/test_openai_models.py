"""LIM-5..LIM-8 y mapeo de los adaptadores de OpenAI con transporte HTTP simulado (sin red)."""

import json
from collections.abc import Callable, Iterator
from decimal import Decimal

import httpx
import pytest
from openai import AsyncOpenAI
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from bank_agent.adapters.outbound.clock import SystemClock
from bank_agent.adapters.outbound.models.openai_embedder import OpenAIEmbedder
from bank_agent.adapters.outbound.models.openai_generator import (
    PydanticAIAnswerGenerator,
    render_user_prompt,
)
from bank_agent.adapters.outbound.telemetry.otel import OpenTelemetryTelemetry
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.application.errors import ConfigurationError
from bank_agent.application.ports import ModelProviderError
from bank_agent.bootstrap.settings import load_settings
from bank_agent.bootstrap.telemetry_setup import configure_telemetry
from bank_agent.domain.cost import PROMPT_OVERHEAD_CHARS, CostEstimator, ModelPrice
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.models import (
    AnswerResult,
    AnswerStatus,
    Chunk,
    DegradedReason,
    RetrievedChunk,
)
from bank_agent.domain.retrieval import RetrievalPolicy
from tests.unit.application.doubles import request

QUESTION = "¿Qué documentos necesito para abrir una cuenta?"
ANSWER_TEXT = "Necesitas tu documento de identidad vigente según la documentación."
CHUNK = Chunk(
    "chunk-0001", "cuenta", "Cuenta de prueba", "Requisitos", 0, "Documento de identidad."
)
PRICES = {
    "gpt-4o-mini": ModelPrice(Decimal("0.15"), Decimal("0.60")),
    "text-embedding-3-small": ModelPrice(Decimal("0.02"), Decimal("0")),
}

Handler = Callable[[httpx.Request], httpx.Response]


class Recorder:
    """Transporte simulado: responde por ruta y cuenta las peticiones."""

    def __init__(self, embeddings: Handler, chat: Handler) -> None:
        self._routes = {"/v1/embeddings": embeddings, "/v1/chat/completions": chat}
        self.requests: list[httpx.Request] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        return self._routes[req.url.path](req)

    def count(self, path: str) -> int:
        return sum(1 for r in self.requests if r.url.path == path)

    def client(self) -> AsyncOpenAI:
        return AsyncOpenAI(
            api_key="sk-prueba",  # pragma: allowlist secret
            base_url="https://api.openai.test/v1",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(self)),
        )


def embeddings_ok(_: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "object": "list",
            "model": "text-embedding-3-small",
            "data": [{"object": "embedding", "index": 0, "embedding": [1.0, 0.0, 0.0, 0.0]}],
            "usage": {"prompt_tokens": 7, "total_tokens": 7},
        },
    )


def chat_response(arguments: dict[str, object] | str) -> httpx.Response:
    text = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-1",
            "object": "chat.completion",
            "created": 1,
            "model": "gpt-4o-mini",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "final_result", "arguments": text},
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 321, "completion_tokens": 45, "total_tokens": 366},
        },
    )


def chat_ok(_: httpx.Request) -> httpx.Response:
    return chat_response(
        {"has_answer": True, "answer": ANSWER_TEXT, "cited_chunk_ids": [CHUNK.chunk_id]}
    )


def server_error(_: httpx.Request) -> httpx.Response:
    return httpx.Response(500, json={"error": {"message": "boom", "type": "server_error"}})


async def _use_case(
    recorder: Recorder, telemetry: OpenTelemetryTelemetry | None = None
) -> AnswerQuestion:
    client = recorder.client()
    index = InMemoryVectorIndex("openai-text-embedding-3-small")
    await index.upsert_document("cuenta", "h", [CHUNK], [(1.0, 0.0, 0.0, 0.0)])
    return AnswerQuestion(
        embedder=OpenAIEmbedder(client, "text-embedding-3-small"),
        index=index,
        generator=PydanticAIAnswerGenerator(client, "gpt-4o-mini"),
        telemetry=telemetry or OpenTelemetryTelemetry(),
        clock=SystemClock(),
        estimator=CostEstimator(PRICES),
        retrieval=RetrievalPolicy(1, -1.0),
        limits=RequestLimits(20.0, 4, Decimal("0.01"), 400),
    )


@pytest.fixture
def exporter(monkeypatch: pytest.MonkeyPatch) -> Iterator[InMemorySpanExporter]:
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)
    memory = InMemorySpanExporter()
    configure_telemetry(
        load_settings({}), extra_processors=[SimpleSpanProcessor(memory)], console=False
    )
    yield memory
    memory.clear()


async def _ask(use_case: AnswerQuestion) -> AnswerResult:
    return await use_case.execute(request(QUESTION))


async def test_lim_5_error_500_en_la_generacion_degrada_sin_reintentos(
    exporter: InMemorySpanExporter,
) -> None:
    recorder = Recorder(embeddings_ok, server_error)
    result = await _ask(await _use_case(recorder))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.PROVIDER_ERROR
    assert recorder.count("/v1/chat/completions") == 1


async def test_lim_6_salida_que_incumple_el_esquema_degrada(exporter: InMemorySpanExporter) -> None:
    recorder = Recorder(embeddings_ok, lambda _: chat_response({"has_answer": "quizá"}))
    result = await _ask(await _use_case(recorder))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.PROVIDER_ERROR
    assert recorder.count("/v1/chat/completions") == 1


async def test_lim_6_argumentos_que_no_son_json_degradan(exporter: InMemorySpanExporter) -> None:
    recorder = Recorder(embeddings_ok, lambda _: chat_response("esto no es json"))
    result = await _ask(await _use_case(recorder))
    assert result.degraded_reason is DegradedReason.PROVIDER_ERROR


async def test_lim_7_error_500_en_embeddings_degrada_sin_llamar_a_la_generacion(
    exporter: InMemorySpanExporter,
) -> None:
    recorder = Recorder(server_error, chat_ok)
    result = await _ask(await _use_case(recorder))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.PROVIDER_ERROR
    assert recorder.count("/v1/embeddings") == 1
    assert recorder.count("/v1/chat/completions") == 0


async def test_lim_8_respuestas_grabadas_validas_y_sin_contenido_en_la_traza(
    exporter: InMemorySpanExporter,
) -> None:
    recorder = Recorder(embeddings_ok, chat_ok)
    result = await _ask(await _use_case(recorder))
    assert result.answer.status is AnswerStatus.ANSWERED
    assert result.answer.text == ANSWER_TEXT
    assert [(s.document_id, s.section) for s in result.answer.sources] == [("cuenta", "Requisitos")]
    assert recorder.count("/v1/embeddings") == recorder.count("/v1/chat/completions") == 1

    spans = exporter.get_finished_spans()
    top = next(s for s in spans if s.name == "answer_question")
    assert top.attributes is not None
    assert top.attributes["gen_ai.usage.input_tokens"] == 7 + 321
    assert top.attributes["gen_ai.usage.output_tokens"] == 45
    assert top.attributes["gen_ai.provider.name"] == "openai"
    assert top.attributes["bank_agent.model_calls"] == 2

    # Debe haber tramos de Pydantic AI y ninguno con la pregunta ni la respuesta.
    assert any(
        "pydantic" in (s.instrumentation_scope.name if s.instrumentation_scope else "")
        for s in spans
    )
    dump = json.dumps(
        [
            [dict(s.attributes or {}), [dict(e.attributes or {}) for e in s.events], s.name]
            for s in spans
        ],
        default=str,
        ensure_ascii=False,
    )
    assert QUESTION not in dump
    assert ANSWER_TEXT not in dump
    assert "documentos necesito" not in dump


async def test_prompt_renderizado_con_20_fragmentos_vacios_cabe_en_el_sobrecosto(
    exporter: InMemorySpanExporter,
) -> None:
    """Petición renderizada (plantilla, separadores, chunk_id, esquema) <= PROMPT_OVERHEAD_CHARS."""
    recorder = Recorder(embeddings_ok, chat_ok)
    generator = PydanticAIAnswerGenerator(recorder.client(), "gpt-4o-mini")
    chunks = [RetrievedChunk(Chunk(f"{n:016x}", "d", "", "", 0, ""), 0.5) for n in range(20)]
    await generator.generate("", chunks, 400)
    body = recorder.requests[0].content.decode("utf-8")
    assert len(body) <= PROMPT_OVERHEAD_CHARS, len(body)
    assert all(f"{n:016x}" in body for n in range(20))


def test_el_prompt_delimita_contexto_y_pregunta() -> None:
    prompt = render_user_prompt("¿hola {x}?", [RetrievedChunk(CHUNK, 0.9)])
    assert prompt.index("<contexto>") < prompt.index("[chunk-0001]") < prompt.index("<pregunta>")
    assert "¿hola {x}?" in prompt


async def test_embedder_mapea_vectores_uso_y_ids() -> None:
    recorder = Recorder(embeddings_ok, chat_ok)
    embedder = OpenAIEmbedder(recorder.client(), "text-embedding-3-small")
    batch = await embedder.embed(["uno"], timeout_s=5.0)
    assert batch.vectors == ((1.0, 0.0, 0.0, 0.0),)
    assert batch.usage.input_tokens == 7
    assert batch.usage.output_tokens == 0
    assert batch.model_id == "text-embedding-3-small"
    assert embedder.embedder_id == "openai-text-embedding-3-small"
    assert embedder.dimensions == 1536
    body = json.loads(recorder.requests[0].content)
    assert body["model"] == "text-embedding-3-small"
    assert body["input"] == ["uno"]


async def test_embedder_con_cantidad_inesperada_falla() -> None:
    recorder = Recorder(embeddings_ok, chat_ok)
    embedder = OpenAIEmbedder(recorder.client(), "text-embedding-3-small")
    with pytest.raises(ModelProviderError):
        await embedder.embed(["uno", "dos"])


async def test_embedder_traduce_errores_del_sdk() -> None:
    embedder = OpenAIEmbedder(Recorder(server_error, chat_ok).client(), "text-embedding-3-small")
    with pytest.raises(ModelProviderError) as error:
        await embedder.embed(["uno"])
    assert "sk-prueba" not in str(error.value)


def test_embedder_rechaza_modelo_desconocido() -> None:
    with pytest.raises(ConfigurationError, match="BAP_OPENAI_EMBEDDING_MODEL"):
        OpenAIEmbedder(Recorder(embeddings_ok, chat_ok).client(), "modelo-x")


async def test_generador_mapea_salida_y_uso() -> None:
    recorder = Recorder(embeddings_ok, chat_ok)
    generator = PydanticAIAnswerGenerator(recorder.client(), "gpt-4o-mini")
    generated = await generator.generate(QUESTION, [RetrievedChunk(CHUNK, 0.9)], 400, timeout_s=9.0)
    assert generated.has_answer
    assert generated.text == ANSWER_TEXT
    assert generated.cited_chunk_ids == ("chunk-0001",)
    assert (generated.usage.input_tokens, generated.usage.output_tokens) == (321, 45)
    body = json.loads(recorder.requests[0].content)
    assert body["max_completion_tokens"] == 400 or body.get("max_tokens") == 400
    assert generator.provider_name == "openai"
