"""ScopePolicy: qué preguntas de C1 son operaciones fuera de ámbito."""

from dataclasses import dataclass
from enum import StrEnum

from bank_agent.domain.text import normalize_words

Phrase = tuple[str, ...]
Term = tuple[Phrase, ...]  # alternativas («|»)
Conjunction = tuple[Term, ...]  # todos deben estar («+»)


class ScopeDecision(StrEnum):
    RAG = "rag"
    OUT_OF_SCOPE = "out_of_scope"


def _term(*alternatives: str) -> Term:
    return tuple(tuple(alt.split()) for alt in alternatives)


@dataclass(frozen=True, slots=True)
class _Rule:
    alternatives: tuple[Conjunction, ...]  # basta que coincida una conjunción
    decision: ScopeDecision


_RULES: tuple[_Rule, ...] = (
    # 1. Datos propios de cuenta.
    _Rule(
        (
            (_term("mi", "mis", "tengo"), _term("saldo", "movimientos")),
            (_term("gaste", "he gastado", "mis gastos"),),
        ),
        ScopeDecision.OUT_OF_SCOPE,
    ),
    # 2. Procedimiento o producto.
    _Rule(
        (
            (
                _term(
                    "como",
                    "cuando",
                    "donde",
                    "que es",
                    "que necesito",
                    "requisitos",
                    "cuanto cuesta",
                    "cuanto cuestan",
                    "comisiones",
                    "cual es el plazo",
                    "cual es la tasa",
                    "saldo minimo",
                ),
            ),
        ),
        ScopeDecision.RAG,
    ),
    # 3. Operación.
    _Rule(
        (
            (_term("abrir", "crear", "presentar", "poner"), _term("reclamo")),
            (
                _term(
                    "reclamar",
                    "transferir",
                    "transfiere",
                    "pagar",
                    "paga",
                    "enviar dinero",
                    "mover dinero",
                ),
            ),
            (_term("muestrame"), _term("mis")),
        ),
        ScopeDecision.OUT_OF_SCOPE,
    ),
)


def _contains(words: tuple[str, ...], phrase: Phrase) -> bool:
    size = len(phrase)
    return any(words[i : i + size] == phrase for i in range(len(words) - size + 1))


def _term_matches(words: tuple[str, ...], term: Term) -> bool:
    return any(_contains(words, phrase) for phrase in term)


class ScopePolicy:
    """Regla determinista: gana la primera regla que coincide; si ninguna, RAG (regla 4)."""

    def classify(self, question: str) -> ScopeDecision:
        words = normalize_words(question)
        for rule in _RULES:
            for conjunction in rule.alternatives:
                if all(_term_matches(words, term) for term in conjunction):
                    return rule.decision
        return ScopeDecision.RAG
