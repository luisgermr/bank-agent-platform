"""Settings: única lectura del entorno (variables `BAP_*`, `OPENAI_API_KEY`, `LOGFIRE_TOKEN`)."""

import os
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from bank_agent.application.errors import ConfigurationError

# Umbral por embedder: las escalas de similitud de `fake` y `openai` no son comparables.
FAKE_DEFAULT_MIN_SCORE = 0.32  # `umbral_calibrado` de `python -m evals.f3 --provider fake` (EVAL-3)
OPENAI_DEFAULT_MIN_SCORE = 0.30  # DP-05 hasta que Luis ejecute EVAL-5
FAKE_DEFAULT_MAX_DURATION_S = 5.0
OPENAI_DEFAULT_MAX_DURATION_S = 20.0


def _default_port() -> int:
    return 8000 + int(os.environ.get("FACTORY_SLOT", "0") or "0")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    model_provider: Literal["fake", "openai"] = Field("fake", alias="BAP_MODEL_PROVIDER")
    openai_api_key: SecretStr | None = Field(None, alias="OPENAI_API_KEY")
    openai_chat_model: str = Field("gpt-4o-mini", alias="BAP_OPENAI_CHAT_MODEL", min_length=1)
    openai_embedding_model: str = Field(
        "text-embedding-3-small", alias="BAP_OPENAI_EMBEDDING_MODEL", min_length=1
    )
    rag_top_k: int = Field(4, alias="BAP_RAG_TOP_K", ge=1, le=20)
    rag_min_score: float | None = Field(None, alias="BAP_RAG_MIN_SCORE", ge=-1, le=1)
    limit_max_duration_s: float | None = Field(None, alias="BAP_LIMIT_MAX_DURATION_S", gt=0, le=120)
    limit_max_model_calls: int = Field(4, alias="BAP_LIMIT_MAX_MODEL_CALLS", ge=1, le=10)
    limit_max_cost_usd: Decimal = Field(Decimal("0.01"), alias="BAP_LIMIT_MAX_COST_USD", gt=0)
    max_output_tokens: int = Field(400, alias="BAP_MAX_OUTPUT_TOKENS", ge=1, le=4000)
    kb_dir: Path = Field(Path("data/kb"), alias="BAP_KB_DIR")
    index_dir: Path = Field(Path("var/index"), alias="BAP_INDEX_DIR")
    prices_file: Path = Field(Path("config/model_prices.toml"), alias="BAP_PRICES_FILE")
    telemetry_capture_content: bool = Field(False, alias="BAP_TELEMETRY_CAPTURE_CONTENT")
    logfire_token: SecretStr | None = Field(None, alias="LOGFIRE_TOKEN")
    port: int = Field(default_factory=_default_port, alias="BAP_PORT", ge=1, le=65535)

    @model_validator(mode="after")
    def _provider_rules(self) -> Self:
        if self.model_provider == "openai" and (
            self.openai_api_key is None or not self.openai_api_key.get_secret_value()
        ):
            raise ValueError("OPENAI_API_KEY es obligatoria con BAP_MODEL_PROVIDER=openai")
        return self

    @property
    def effective_min_score(self) -> float:
        if self.rag_min_score is not None:
            return self.rag_min_score
        if self.model_provider == "openai":
            return OPENAI_DEFAULT_MIN_SCORE
        return FAKE_DEFAULT_MIN_SCORE

    @property
    def effective_max_duration_s(self) -> float:
        if self.limit_max_duration_s is not None:
            return self.limit_max_duration_s
        if self.model_provider == "openai":
            return OPENAI_DEFAULT_MAX_DURATION_S
        return FAKE_DEFAULT_MAX_DURATION_S


def _describe(error: ValidationError) -> str:
    """Una línea por defecto con la variable y la regla; nunca el valor recibido."""
    lines: list[str] = []
    for item in error.errors(include_input=False, include_url=False, include_context=False):
        variable = ".".join(str(part) for part in item["loc"])
        message = item["msg"].removeprefix("Value error, ")
        lines.append(f"{variable}: {message}" if variable else message)
    return "configuración inválida:\n" + "\n".join(f"  - {line}" for line in lines)


def load_settings(
    env: Mapping[str, str] | None = None, overrides: Mapping[str, str] | None = None
) -> Settings:
    """Lee `Settings` del entorno real (y `.env`), o de `env` si se indica (pruebas).

    `overrides` (claves por alias) gana sobre el entorno real, p. ej. `--provider` de la evaluación.
    """
    try:
        if env is None:
            return Settings(**dict(overrides or {}))  # type: ignore[arg-type]  # claves por alias
        return Settings.model_validate({**env, **(overrides or {})})
    except ValidationError as error:
        raise ConfigurationError(_describe(error)) from None
