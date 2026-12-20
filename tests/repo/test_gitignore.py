"""Pruebas del repositorio: REPO-1."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _check_ignore(path: str) -> int:
    return subprocess.run(
        ["git", "check-ignore", "-q", path],
        cwd=ROOT,
        check=False,
    ).returncode


def test_repo_1_rutas_generadas_y_secretos_estan_ignorados() -> None:
    """REPO-1: var/ y .env se ignoran."""
    for path in ("var/index/x.sqlite", "var/evals/f3-fake.md", ".env"):
        assert _check_ignore(path) == 0, path


def test_repo_1_env_example_no_se_ignora() -> None:
    """REPO-1: .env.example se versiona."""
    assert _check_ignore(".env.example") == 1
