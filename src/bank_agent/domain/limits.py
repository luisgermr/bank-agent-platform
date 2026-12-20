"""Límites por petición."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class RequestLimits:
    max_duration_s: float
    max_model_calls: int
    max_cost_usd: Decimal
    max_output_tokens: int

    def __post_init__(self) -> None:
        if not 0 < self.max_duration_s <= 120:
            raise ValueError("max_duration_s debe ser > 0 y <= 120")
        if not 1 <= self.max_model_calls <= 10:
            raise ValueError("max_model_calls debe estar entre 1 y 10")
        if self.max_cost_usd <= 0:
            raise ValueError("max_cost_usd debe ser > 0")
        if not 1 <= self.max_output_tokens <= 4000:
            raise ValueError("max_output_tokens debe estar entre 1 y 4000")

    def allows_model_call(self, calls_made: int) -> bool:
        """`llamadas + 1 <= máximo`."""
        return calls_made + 1 <= self.max_model_calls

    def allows_cost(self, estimated_cost: Decimal) -> bool:
        return estimated_cost <= self.max_cost_usd
