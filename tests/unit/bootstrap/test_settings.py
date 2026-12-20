"""CFG-3, CFG-4, CFG-7, CFG-8: Settings y .env.example."""

from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from bank_agent.application.errors import ConfigurationError
from bank_agent.bootstrap.prices import load_prices
from bank_agent.bootstrap.settings import Settings, load_settings

ROOT = Path(__file__).resolve().parents[3]


def test_cfg_3_proveedor_desconocido_nombra_variable_y_valores_admitidos() -> None:
    with pytest.raises(ConfigurationError) as error:
        load_settings({"BAP_MODEL_PROVIDER": "azure"})
    message = str(error.value)
    assert "BAP_MODEL_PROVIDER" in message
    assert "'fake'" in message
    assert "'openai'" in message
    assert "azure" not in message


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("BAP_RAG_TOP_K", "1"),
        ("BAP_RAG_TOP_K", "20"),
        ("BAP_RAG_MIN_SCORE", "-1"),
        ("BAP_RAG_MIN_SCORE", "1"),
        ("BAP_LIMIT_MAX_DURATION_S", "0.001"),
        ("BAP_LIMIT_MAX_DURATION_S", "120"),
        ("BAP_LIMIT_MAX_MODEL_CALLS", "1"),
        ("BAP_LIMIT_MAX_MODEL_CALLS", "10"),
        ("BAP_LIMIT_MAX_COST_USD", "0.000001"),
        ("BAP_MAX_OUTPUT_TOKENS", "1"),
        ("BAP_MAX_OUTPUT_TOKENS", "4000"),
    ],
)
def test_cfg_4_cfg_8_bordes_validos_se_aceptan(variable: str, value: str) -> None:
    assert load_settings({variable: value})


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("BAP_RAG_TOP_K", "0"),
        ("BAP_RAG_TOP_K", "21"),
        ("BAP_RAG_MIN_SCORE", "-1.01"),
        ("BAP_RAG_MIN_SCORE", "1.01"),
        ("BAP_LIMIT_MAX_DURATION_S", "0"),
        ("BAP_LIMIT_MAX_DURATION_S", "120.01"),
        ("BAP_LIMIT_MAX_MODEL_CALLS", "0"),
        ("BAP_LIMIT_MAX_MODEL_CALLS", "11"),
        ("BAP_LIMIT_MAX_COST_USD", "0"),
        ("BAP_MAX_OUTPUT_TOKENS", "0"),
        ("BAP_MAX_OUTPUT_TOKENS", "4001"),
    ],
)
def test_cfg_4_cfg_8_fuera_de_rango_nombra_la_variable_sin_el_valor(
    variable: str, value: str
) -> None:
    with pytest.raises(ConfigurationError) as error:
        load_settings({variable: value})
    assert variable in str(error.value)
    assert "input_value" not in str(error.value)


def test_openai_exige_clave_y_no_la_imprime() -> None:
    with pytest.raises(ConfigurationError) as error:
        load_settings({"BAP_MODEL_PROVIDER": "openai", "LOGFIRE_TOKEN": "tok-prueba-123"})
    assert "OPENAI_API_KEY" in str(error.value)
    assert "tok-prueba-123" not in str(error.value)


def test_valores_por_defecto_dependen_del_proveedor() -> None:
    fake = load_settings({})
    assert fake.effective_max_duration_s == 5
    assert fake.rag_top_k == 4
    assert fake.limit_max_cost_usd == Decimal("0.01")
    openai = load_settings({"BAP_MODEL_PROVIDER": "openai", "OPENAI_API_KEY": "sk-x"})
    assert openai.effective_max_duration_s == 20
    assert openai.effective_min_score == 0.30
    assert load_settings({"BAP_RAG_MIN_SCORE": "0.5"}).effective_min_score == 0.5


def _env_example() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, _, value = line.partition("=")
            values[name] = value
    return values


def test_cfg_7_env_example_coincide_con_settings() -> None:
    fields: dict[str, Any] = dict(Settings.model_fields)
    names = {field.alias for field in fields.values()}
    secrets = {field.alias for field in fields.values() if "SecretStr" in str(field.annotation)}
    example = _env_example()
    assert set(example) == names
    assert secrets == {"OPENAI_API_KEY", "LOGFIRE_TOKEN"}
    assert all(example[name] == "" for name in secrets)


def test_env_example_carga_sin_errores() -> None:
    settings = load_settings(_env_example())
    assert settings.model_provider == "fake"


def test_tabla_de_precios_versionada() -> None:
    prices = load_prices(ROOT / "config" / "model_prices.toml")
    assert prices["fake-chat-v1"].input_per_million == Decimal("1.00")
    assert prices["fake-chat-v1"].output_per_million == Decimal("2.00")
    assert prices["fake-hashing-512-v1"].input_per_million == Decimal("0.10")
    assert {"gpt-4o-mini", "text-embedding-3-small"} <= set(prices)


def test_tabla_de_precios_invalida(tmp_path: Path) -> None:
    broken = tmp_path / "p.toml"
    broken.write_text("[models.x]\ninput_per_million = 'a'\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="BAP_PRICES_FILE"):
        load_prices(broken)
    with pytest.raises(ConfigurationError, match="BAP_PRICES_FILE"):
        load_prices(tmp_path / "no-existe.toml")
