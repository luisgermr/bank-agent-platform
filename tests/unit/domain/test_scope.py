"""Regla de ámbito (SCP-1..5 en su parte de dominio)."""

import pytest

from bank_agent.domain.scope import ScopeDecision, ScopePolicy

OUT = ScopeDecision.OUT_OF_SCOPE
RAG = ScopeDecision.RAG


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("¿Cuál es mi saldo?", OUT),
        ("Muéstrame mis movimientos del mes", OUT),
        ("¿Cuánto gasté en supermercados este mes?", OUT),
        ("¿Cuánto he gastado?", OUT),
        ("Quiero abrir un reclamo por un cobro que no reconozco", OUT),
        ("Transfiere 100 soles a mi cuenta de ahorros", OUT),
        ("Quiero pagar mi tarjeta", OUT),
        ("Quiero enviar dinero a mi hermano", OUT),
        ("Muéstrame mis tarjetas", OUT),
        ("¿Cómo abro un reclamo?", RAG),
        ("¿Cuánto cuesta una transferencia?", RAG),
        ("¿Cuál es el saldo mínimo de la cuenta de ahorros?", RAG),
        ("¿Cuándo debo pagar mi tarjeta de crédito?", RAG),
        ("Muéstrame las comisiones de la cuenta sueldo", RAG),
        ("¿Cómo bloqueo mi tarjeta si me la roban?", RAG),
        ("¿Tienen seguro de mascotas?", RAG),
        ("¿Cuál es el saldo mínimo para transferir?", RAG),
        ("?", RAG),
    ],
)
def test_clasificacion_de_ambito(question: str, expected: ScopeDecision) -> None:
    assert ScopePolicy().classify(question) is expected


def test_gana_la_primera_regla_que_coincide() -> None:
    # «cómo» (regla 2) no debe ocultar «mi saldo» (regla 1, anterior).
    assert ScopePolicy().classify("¿Cómo consulto mi saldo?") is OUT
