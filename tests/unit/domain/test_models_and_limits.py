"""Invariantes de modelos, límites, costo y texto."""

from decimal import Decimal

import pytest

from bank_agent.domain import messages
from bank_agent.domain.cost import (
    PROMPT_OVERHEAD_CHARS,
    CostEstimator,
    ModelPrice,
    UnknownModelPriceError,
    estimate_input_tokens,
    prompt_chars,
)
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.models import (
    Answer,
    AnswerStatus,
    Chunk,
    Document,
    QuestionRequest,
    Section,
    Source,
    TokenUsage,
    content_hash,
    make_chunk_id,
)
from bank_agent.domain.text import normalize_words


def test_normalize_words_quita_tildes_y_puntuacion() -> None:
    assert normalize_words("¿Cuánto cuesta el AÑO, S/ 8,00?") == (
        "cuanto",
        "cuesta",
        "el",
        "ano",
        "s",
        "8",
        "00",
    )


def test_mensajes_fijos_literales() -> None:
    assert (
        messages.NO_INFORMATION == "No tengo información sobre eso en la documentación del banco."
    )
    assert messages.OUT_OF_SCOPE.startswith("Esa operación aún no está disponible")
    assert messages.DEGRADED.endswith("en unos minutos.")


def test_content_hash_normaliza_saltos_de_linea() -> None:
    assert content_hash("a\r\nb\r\n") == content_hash("a\nb\n")
    assert content_hash("a") != content_hash("b")


def test_chunk_id_estable_de_16_hex() -> None:
    first = make_chunk_id("doc", "Sec", 0)
    assert first == make_chunk_id("doc", "Sec", 0)
    assert len(first) == 16
    assert first != make_chunk_id("doc", "Sec", 1)


def test_chunk_y_documento_validan_invariantes() -> None:
    chunk = Chunk("id", "d", "Título", "Sec", 0, "texto")
    assert chunk.embedding_text == "Título > Sec\ntexto"
    with pytest.raises(ValueError, match="negativo"):
        Chunk("id", "d", "T", "S", -1, "x")
    with pytest.raises(ValueError, match="identificador"):
        Document("", "T", (Section("S", "x"),), "h")
    with pytest.raises(ValueError, match="sección"):
        Document("d", "T", (), "h")


def test_token_usage_suma_y_rechaza_negativos() -> None:
    assert TokenUsage(1, 2) + TokenUsage(3, 4) == TokenUsage(4, 6)
    with pytest.raises(ValueError, match="negativos"):
        TokenUsage(-1, 0)


def test_answer_valida_texto_y_fuentes() -> None:
    source = Source("d", "T", "S")
    assert Answer("ok", AnswerStatus.ANSWERED, (source,)).sources == (source,)
    with pytest.raises(ValueError, match="vacía"):
        Answer("", AnswerStatus.NO_INFORMATION)
    with pytest.raises(ValueError, match="answered"):
        Answer("x", AnswerStatus.DEGRADED, (source,))


def test_question_request_valida_formato() -> None:
    assert QuestionRequest("a", "?").question == "?"
    assert QuestionRequest("x" * 64, "q" * 1000)
    for customer_id, question in [
        ("", "q"),
        ("x" * 65, "q"),
        ("cli 001", "q"),
        ("a", ""),
        ("a", "q" * 1001),
        ("a", " q"),
    ]:
        with pytest.raises(ValueError, match=r"debe|no cumple|no puede"):
            QuestionRequest(customer_id, question)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_duration_s": 0.0},
        {"max_duration_s": 120.01},
        {"max_model_calls": 0},
        {"max_model_calls": 11},
        {"max_cost_usd": Decimal(0)},
        {"max_output_tokens": 0},
        {"max_output_tokens": 4001},
    ],
)
def test_limites_rechazan_fuera_de_rango(kwargs: dict[str, float | int | Decimal]) -> None:
    base: dict[str, float | int | Decimal] = {
        "max_duration_s": 5.0,
        "max_model_calls": 4,
        "max_cost_usd": Decimal("0.01"),
        "max_output_tokens": 400,
    }
    base.update(kwargs)
    with pytest.raises(ValueError, match="max_"):
        RequestLimits(**base)  # type: ignore[arg-type]  # dict heterogéneo de la prueba


def test_limites_aceptan_bordes_y_deciden() -> None:
    limits = RequestLimits(0.001, 1, Decimal("0.000001"), 1)
    assert RequestLimits(120.0, 10, Decimal(1), 4000).max_model_calls == 10
    assert limits.allows_model_call(0)
    assert not limits.allows_model_call(1)
    assert limits.allows_cost(Decimal("0.000001"))
    assert not limits.allows_cost(Decimal("0.0000011"))


def test_costo_y_estimacion_con_precios() -> None:
    estimator = CostEstimator({"m": ModelPrice(Decimal(1), Decimal(2))})
    assert estimator.cost("m", TokenUsage(1_000_000, 500_000)) == Decimal(2)
    chunk = Chunk("i", "d", "AB", "CD", 0, "xyz")
    chars = prompt_chars("  hola  ", [chunk])
    assert chars == 4 + len("AB > CD\nxyz") + PROMPT_OVERHEAD_CHARS
    assert estimate_input_tokens(chars) == -(-chars // 3)
    estimated = estimator.estimate_generation("m", Decimal("0.5"), 30, 10)
    assert estimated == Decimal("0.5") + (Decimal(10) * 1 + 10 * 2) / Decimal(1_000_000)
    with pytest.raises(UnknownModelPriceError):
        estimator.price("otro")
