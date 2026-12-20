"""Estimación y cálculo de costo en `Decimal` (USD)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from bank_agent.domain.models import Chunk, TokenUsage

PROMPT_OVERHEAD_CHARS = 2000
CHARS_PER_TOKEN = 3
_MILLION = Decimal(1_000_000)


class UnknownModelPriceError(KeyError):
    """No hay precio para el modelo en la tabla."""


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """USD por millón de tokens."""

    input_per_million: Decimal
    output_per_million: Decimal


def prompt_chars(question: str, chunks: Sequence[Chunk]) -> int:
    """Caracteres estimados del prompt de generación."""
    body = sum(len(f"{c.document_title} > {c.section}\n{c.text}") for c in chunks)
    return len(question.strip()) + body + PROMPT_OVERHEAD_CHARS


def estimate_input_tokens(chars: int) -> int:
    """⌈caracteres / 3⌉."""
    return -(-chars // CHARS_PER_TOKEN)


class CostEstimator:
    def __init__(self, prices: Mapping[str, ModelPrice]) -> None:
        self._prices = dict(prices)

    def price(self, model_id: str) -> ModelPrice:
        try:
            return self._prices[model_id]
        except KeyError:
            raise UnknownModelPriceError(model_id) from None

    def cost(self, model_id: str, usage: TokenUsage) -> Decimal:
        price = self.price(model_id)
        return (
            usage.input_tokens * price.input_per_million
            + usage.output_tokens * price.output_per_million
        ) / _MILLION

    def estimate_generation(
        self,
        model_id: str,
        accumulated: Decimal,
        chars: int,
        max_output_tokens: int,
    ) -> Decimal:
        """Peor caso antes de generar: acumulado + entrada estimada + salida máxima."""
        usage = TokenUsage(estimate_input_tokens(chars), max_output_tokens)
        return accumulated + self.cost(model_id, usage)
