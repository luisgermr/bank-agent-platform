"""Carga de la tabla de precios versionada."""

import tomllib
from decimal import Decimal, InvalidOperation
from pathlib import Path

from bank_agent.application.errors import ConfigurationError
from bank_agent.domain.cost import ModelPrice


def load_prices(path: Path) -> dict[str, ModelPrice]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        models = data["models"]
        return {
            model_id: ModelPrice(
                Decimal(values["input_per_million"]), Decimal(values["output_per_million"])
            )
            for model_id, values in models.items()
        }
    except (OSError, tomllib.TOMLDecodeError, KeyError, InvalidOperation, TypeError):
        raise ConfigurationError(f"BAP_PRICES_FILE: tabla de precios inválida en {path}") from None
