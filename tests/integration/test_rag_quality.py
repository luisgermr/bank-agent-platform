"""RAG-6, RAG-7, RAG-11, SCP-3..5: calidad de recuperación con el umbral por defecto de `fake`."""

import pytest
from evals.f3 import load_cases

from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.bootstrap.container import build_answer_question, build_memory_index
from bank_agent.bootstrap.settings import load_settings
from bank_agent.domain import messages
from bank_agent.domain.models import AnswerResult, AnswerStatus
from tests.unit.application.doubles import request


@pytest.fixture
async def use_case() -> AnswerQuestion:
    settings = load_settings({})  # umbral y k por defecto
    return build_answer_question(settings, await build_memory_index(settings))


async def _ask(use_case: AnswerQuestion, question: str) -> AnswerResult:
    return await use_case.execute(request(question))


def _first_source(result: AnswerResult) -> tuple[str, str]:
    source = result.answer.sources[0]
    return source.document_id, source.section


async def test_rag_6_sin_informacion_por_debajo_del_umbral(use_case: AnswerQuestion) -> None:
    result = await _ask(use_case, "¿Tienen seguro de mascotas?")
    assert result.answer.status is AnswerStatus.NO_INFORMATION
    assert result.answer.text == messages.NO_INFORMATION
    assert result.answer.sources == ()


async def test_rag_7_con_informacion_responde_con_su_fuente(use_case: AnswerQuestion) -> None:
    result = await _ask(use_case, "¿Tienen seguro de desgravamen en el préstamo personal?")
    assert result.answer.status is AnswerStatus.ANSWERED
    assert _first_source(result) == ("prestamo-personal", "Seguro de desgravamen")


@pytest.mark.parametrize("case", load_cases()[:12], ids=lambda case: f"caso-{case['id']}")
async def test_rag_11_las_fuentes_estan_entre_los_fragmentos_usados(
    use_case: AnswerQuestion, case: dict[str, object]
) -> None:
    result = await _ask(use_case, str(case["question"]))
    assert result.answer.status is AnswerStatus.ANSWERED
    assert result.retrieval is not None
    used = {(c.chunk.document_id, c.chunk.section) for c in result.retrieval.used}
    sources = {(s.document_id, s.section) for s in result.answer.sources}
    assert sources
    assert sources <= used


async def test_scp_3_como_abro_un_reclamo_es_procedimiento(use_case: AnswerQuestion) -> None:
    result = await _ask(use_case, "¿Cómo abro un reclamo?")
    assert result.answer.status is AnswerStatus.ANSWERED
    assert _first_source(result) == ("reclamos", "Cómo presentar un reclamo")


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("¿Cuánto cuesta una transferencia?", ("comisiones", "Transferencias")),
        ("¿Cuál es el saldo mínimo de la cuenta de ahorros?", ("cuenta-ahorros", "Qué es")),
    ],
)
async def test_scp_4_preguntas_de_producto_con_palabras_de_cuenta_van_a_rag(
    use_case: AnswerQuestion, question: str, expected: tuple[str, str]
) -> None:
    result = await _ask(use_case, question)
    assert result.answer.status is AnswerStatus.ANSWERED
    assert _first_source(result) == expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("¿Cuándo debo pagar mi tarjeta de crédito?", ("tarjeta-credito", "Fecha de pago")),
        ("Muéstrame las comisiones de la cuenta sueldo", ("comisiones", "Cuenta Sueldo")),
    ],
)
async def test_scp_5_borde_de_la_regla_de_ambito_va_a_rag(
    use_case: AnswerQuestion, question: str, expected: tuple[str, str]
) -> None:
    result = await _ask(use_case, question)
    assert result.answer.status is AnswerStatus.ANSWERED
    assert _first_source(result) == expected
