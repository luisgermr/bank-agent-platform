"""RAG-1..4, 8..10, 12, SCP-1, SCP-2 y límites LIM-1..4 del caso de uso."""

import math
import time
from decimal import Decimal

import pytest

from bank_agent.adapters.outbound.models.fake import FakeAnswerGenerator, HashingEmbedder
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.application.ports import GeneratedAnswer
from bank_agent.domain import messages
from bank_agent.domain.cost import PROMPT_OVERHEAD_CHARS
from bank_agent.domain.models import (
    AnswerStatus,
    Chunk,
    DegradedReason,
    RetrievedChunk,
    TokenUsage,
    make_chunk_id,
)
from tests.unit.application.doubles import RAG_1, make_rig, request

QUESTION_API_1 = "¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"


def _sources(result_sources: tuple[object, ...]) -> list[tuple[str, str]]:
    return [(s.document_id, s.section) for s in result_sources]  # type: ignore[attr-defined]  # prueba


async def test_rag_1_top_k_2_incluye_pasos_para_bloquear() -> None:
    rig = make_rig(top_k=2, min_score=-1.0)
    result = await rig.use_case.execute(request(RAG_1))
    assert result.retrieval is not None
    assert len(result.retrieval.used) <= 2
    sections = {(c.chunk.document_id, c.chunk.section) for c in result.retrieval.used}
    assert ("bloqueo-tarjeta", "Pasos para bloquear") in sections


@pytest.mark.parametrize("k", [1, 4])
async def test_rag_2_candidatos_igual_a_k(k: int) -> None:
    rig = make_rig(top_k=k)
    await rig.use_case.execute(request(RAG_1))
    assert rig.telemetry.named("rag.retrieve").attributes["bank_agent.rag.candidates"] == k
    assert rig.telemetry.named("rag.retrieve").attributes["bank_agent.rag.k"] == k


async def test_rag_3_umbral_alto_da_no_information_sin_llamar_al_generador() -> None:
    rig = make_rig(min_score=0.99)
    result = await rig.use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.NO_INFORMATION
    assert result.answer.text == messages.NO_INFORMATION
    assert result.answer.sources == ()
    assert rig.telemetry.named("rag.retrieve").attributes["bank_agent.rag.chunks_used"] == 0
    assert rig.generator.calls == 0
    assert "llm.generate" not in rig.telemetry.names()


async def test_rag_4_sin_umbral_usados_igual_a_candidatos() -> None:
    rig = make_rig(top_k=4, min_score=-1.0)
    result = await rig.use_case.execute(request(RAG_1))
    assert result.retrieval is not None
    assert len(result.retrieval.used) == len(result.retrieval.candidates) == 4


async def test_respuesta_con_fuentes_y_atributos_de_traza() -> None:
    """Forma de TRC-1 con dobles: atributos de answer_question y rag.retrieve."""
    rig = make_rig()
    result = await rig.use_case.execute(request(QUESTION_API_1))
    assert result.answer.status is AnswerStatus.ANSWERED
    assert "8,00" in result.answer.text
    assert _sources(result.answer.sources)[0] == ("comisiones", "Cuenta Sueldo")
    top = rig.telemetry.named("answer_question").attributes
    assert top["bank_agent.outcome"] == "answered"
    assert top["gen_ai.provider.name"] == "fake"
    assert top["bank_agent.model_calls"] == 2
    assert top["gen_ai.usage.input_tokens"] != 0
    assert top["gen_ai.usage.output_tokens"] != 0
    assert isinstance(top["bank_agent.cost_usd"], float)
    assert top["bank_agent.cost_usd"] != 0.0
    assert "bank_agent.question" not in top
    assert "bank_agent.answer" not in top
    retrieve = rig.telemetry.named("rag.retrieve").attributes
    assert len(retrieve["bank_agent.rag.scores"]) == len(retrieve["bank_agent.rag.chunk_ids"]) == 4  # type: ignore[arg-type]  # prueba
    assert rig.telemetry.names() == [
        "answer_question",
        "rag.embed_query",
        "rag.retrieve",
        "llm.generate",
    ]


async def test_contenido_solo_con_captura_activada() -> None:
    rig = make_rig(capture_content=True)
    result = await rig.use_case.execute(request(QUESTION_API_1))
    top = rig.telemetry.named("answer_question").attributes
    assert top["bank_agent.question"] == QUESTION_API_1
    assert top["bank_agent.answer"] == result.answer.text
    assert all("cli-001" not in str(span.attributes) for span in rig.telemetry.spans)


async def test_rag_8_cita_no_recuperada_da_no_information() -> None:
    rig = make_rig(generator=FakeAnswerGenerator("hallucinate"))
    result = await rig.use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.NO_INFORMATION
    assert result.answer.sources == ()


async def test_rag_9_has_answer_falso_da_no_information() -> None:
    rig = make_rig(generator=FakeAnswerGenerator("no_answer"))
    result = await rig.use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.NO_INFORMATION
    assert result.answer.sources == ()


class _CitesEverything:
    """Generador que cita todos los fragmentos recibidos."""

    provider_name = "fake"
    model_id = "fake-chat-v1"

    async def generate(
        self,
        question: str,
        chunks: object,
        max_output_tokens: int,
        *,
        timeout_s: float | None = None,
    ) -> GeneratedAnswer:
        items: list[RetrievedChunk] = list(chunks)  # type: ignore[call-overload]  # prueba
        return GeneratedAnswer(
            "texto", True, tuple(i.chunk.chunk_id for i in items), TokenUsage(1, 1), self.model_id
        )


async def test_rag_10_dos_fragmentos_de_la_misma_seccion_dan_una_fuente() -> None:
    embedder = HashingEmbedder()
    index = InMemoryVectorIndex()
    chunks = [
        Chunk(make_chunk_id("d", "S", n), "d", "Título", "S", n, f"depósitos de ahorro parte {n}")
        for n in range(2)
    ]
    await index.upsert_document(
        "d", "h", chunks, [embedder.vectorize(c.embedding_text) for c in chunks]
    )
    rig = make_rig(index=index, top_k=2)
    rig.use_case._generator = _CitesEverything()  # doble propio de la prueba
    result = await rig.use_case.execute(request("¿Qué es un depósito de ahorro?"))
    assert result.answer.status is AnswerStatus.ANSWERED
    assert _sources(result.answer.sources) == [("d", "S")]


async def test_rag_12_cite_all_mantiene_el_orden_de_puntuacion() -> None:
    rig = make_rig(generator=FakeAnswerGenerator("cite_all"), top_k=4, min_score=-1.0)
    result = await rig.use_case.execute(request(RAG_1))
    assert result.retrieval is not None
    expected: list[tuple[str, str]] = []
    for item in result.retrieval.used:
        key = (item.chunk.document_id, item.chunk.section)
        if key not in expected:
            expected.append(key)
    assert _sources(result.answer.sources) == expected
    scores = [item.score for item in result.retrieval.used]
    assert scores == sorted(scores, reverse=True)


async def test_scp_1_saldo_propio_es_fuera_de_ambito_sin_llamadas() -> None:
    rig = make_rig()
    result = await rig.use_case.execute(request("¿Cuál es mi saldo?"))
    assert result.answer.status is AnswerStatus.OUT_OF_SCOPE
    assert result.answer.text == messages.OUT_OF_SCOPE
    assert result.answer.sources == ()
    assert result.model_calls == 0
    assert rig.embedder.calls == 0
    assert rig.generator.calls == 0
    assert rig.telemetry.names() == ["answer_question"]
    top = rig.telemetry.named("answer_question").attributes
    assert top["bank_agent.outcome"] == "out_of_scope"
    assert top["gen_ai.usage.input_tokens"] == 0
    assert top["gen_ai.usage.output_tokens"] == 0
    assert top["bank_agent.cost_usd"] == 0


@pytest.mark.parametrize(
    "question",
    [
        "Muéstrame mis movimientos del mes",
        "¿Cuánto gasté en supermercados este mes?",
        "Quiero abrir un reclamo por un cobro que no reconozco",
        "Transfiere 100 soles a mi cuenta de ahorros",
        "Quiero pagar mi tarjeta",
    ],
)
async def test_scp_2_operaciones_fuera_de_ambito(question: str) -> None:
    rig = make_rig()
    result = await rig.use_case.execute(request(question))
    assert result.answer.status is AnswerStatus.OUT_OF_SCOPE
    assert result.model_calls == 0
    assert rig.embedder.calls == rig.generator.calls == 0


@pytest.mark.real_time
async def test_lim_1_proveedor_lento_degrada_por_timeout() -> None:
    """LIM-1: la única prueba con tiempo real."""
    rig = make_rig(generator=FakeAnswerGenerator("slow", slow_seconds=2.0), max_duration_s=0.5)
    started = time.monotonic()
    result = await rig.use_case.execute(request(RAG_1))
    assert time.monotonic() - started < 1.5
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.answer.text == messages.DEGRADED
    assert result.answer.sources == ()
    assert result.degraded_reason is DegradedReason.TIMEOUT
    assert (
        rig.telemetry.named("answer_question").attributes["bank_agent.degraded_reason"] == "timeout"
    )


async def test_lim_2_error_del_proveedor_degrada_y_queda_en_llm_generate() -> None:
    rig = make_rig(generator=FakeAnswerGenerator("error"))
    result = await rig.use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.PROVIDER_ERROR
    top = rig.telemetry.named("answer_question").attributes
    assert top["bank_agent.degraded_reason"] == "provider_error"
    assert rig.telemetry.named("llm.generate").exception is not None
    assert rig.telemetry.named("answer_question").errors


async def test_lim_3_un_solo_llamado_permitido_degrada_antes_de_generar() -> None:
    rig = make_rig(max_model_calls=1)
    result = await rig.use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.MAX_MODEL_CALLS
    assert result.model_calls == 1
    assert rig.generator.calls == 0
    top = rig.telemetry.named("answer_question").attributes
    assert top["bank_agent.degraded_reason"] == "max_model_calls"


async def test_lim_3_dos_llamadas_permiten_responder() -> None:
    result = await make_rig(max_model_calls=2).use_case.execute(request(RAG_1))
    assert result.answer.status is AnswerStatus.ANSWERED
    assert result.model_calls == 2


async def _single_chunk_index() -> InMemoryVectorIndex:
    embedder = HashingEmbedder()
    index = InMemoryVectorIndex()
    literal = Chunk("c1", "d", "T", "S", 0, "texto")
    await index.upsert_document("d", "h", [literal], [embedder.vectorize(literal.embedding_text)])
    return index


def _expected_limit(question: str) -> Decimal:
    """Fórmula del contrato con longitudes literales, sin usar `CostEstimator`."""
    embedding = Decimal(len(question.split())) * Decimal("0.10") / Decimal(1_000_000)
    chars = len(question) + len("T > S\ntexto") + PROMPT_OVERHEAD_CHARS
    input_tokens = math.ceil(chars / 3)
    generation = (Decimal(input_tokens) * Decimal("1.00") + 400 * Decimal("2.00")) / Decimal(
        1_000_000
    )
    return embedding + generation


async def test_lim_4_limite_de_costo_en_el_valor_exacto() -> None:
    question = "¿Qué es el depósito?"
    limit = _expected_limit(question)
    ok = make_rig(index=await _single_chunk_index(), top_k=1, max_cost_usd=limit)
    answered = await ok.use_case.execute(request(question))
    assert answered.answer.status is AnswerStatus.ANSWERED

    below = make_rig(
        index=await _single_chunk_index(), top_k=1, max_cost_usd=limit - Decimal("0.000001")
    )
    degraded = await below.use_case.execute(request(question))
    assert degraded.answer.status is AnswerStatus.DEGRADED
    assert degraded.degraded_reason is DegradedReason.MAX_COST
    assert below.generator.calls == 0
    assert (
        below.telemetry.named("answer_question").attributes["bank_agent.degraded_reason"]
        == "max_cost"
    )


async def test_lim_4_la_estimacion_incluye_el_costo_acumulado_del_embedding() -> None:
    """Mutante `run.cost -> 0`: límite = esperado - costo_embedding/2 debe degradar."""
    question = "¿Qué es el depósito?"
    embedding = Decimal(len(question.split())) * Decimal("0.10") / Decimal(1_000_000)
    limit = _expected_limit(question) - embedding / 2
    rig = make_rig(index=await _single_chunk_index(), top_k=1, max_cost_usd=limit)
    result = await rig.use_case.execute(request(question))
    assert result.answer.status is AnswerStatus.DEGRADED
    assert result.degraded_reason is DegradedReason.MAX_COST
    assert rig.generator.calls == 0


async def test_el_costo_real_no_supera_el_estimado() -> None:
    rig = make_rig()
    result = await rig.use_case.execute(request(QUESTION_API_1))
    assert 0 < result.cost_usd <= Decimal("0.01")
    assert result.usage.output_tokens <= 400
