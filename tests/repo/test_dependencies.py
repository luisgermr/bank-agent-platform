"""Pruebas del repositorio: REPO-5 (rangos de dependencias de ADR-15)."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = ROOT / "pyproject.toml"


def _load() -> dict[str, object]:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def _specs() -> list[str]:
    data = _load()
    project = data["project"]
    assert isinstance(project, dict)
    groups = data["dependency-groups"]
    assert isinstance(groups, dict)
    tool_uv = data["tool"]
    assert isinstance(tool_uv, dict)
    uv = tool_uv["uv"]
    assert isinstance(uv, dict)
    return [
        *project["dependencies"],
        *groups["dev"],
        *uv["constraint-dependencies"],
    ]


def test_repo_5_rangos_de_la_tabla_stack() -> None:
    """REPO-5: pydantic-ai-slim, pydantic-evals y openai declaran los rangos de los estándares."""
    specs = _specs()
    assert "pydantic-ai-slim[openai]>=1.107.7,<2" in specs
    assert "pydantic-evals>=1.107.7,<2" in specs
    assert "openai>=2.29,<3" in specs


def test_repo_5_suelos_de_opentelemetry_sin_tope() -> None:
    """REPO-5: constraint-dependencies fija los suelos 1.45.2 y ninguna spec de otel lleva tope."""
    data = _load()
    tool = data["tool"]
    assert isinstance(tool, dict)
    constraints = tool["uv"]["constraint-dependencies"]
    assert "opentelemetry-api>=1.45.2" in constraints
    assert "opentelemetry-sdk>=1.45.2" in constraints
    for spec in _specs():
        if spec.startswith("opentelemetry-"):
            assert "<" not in spec, spec


def test_repo_5_suelo_de_opentelemetry_tiene_comentario_de_motivo() -> None:
    """REPO-5: el comentario de motivo está justo encima de constraint-dependencies (texto)."""
    lines = PYPROJECT.read_text(encoding="utf-8").splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith("constraint-dependencies"))
    comment: list[str] = []
    for line in reversed(lines[:index]):
        if not line.startswith("#"):
            break
        comment.append(line.lstrip("# ").strip())
    assert comment, "constraint-dependencies no lleva comentario de motivo"
    assert re.search(r"\w{4,}", " ".join(comment))
    assert "1.45.2" in " ".join(comment)
