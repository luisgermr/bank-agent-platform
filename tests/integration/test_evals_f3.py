"""EVAL-1..EVAL-4: evaluación F3 con el proveedor falso (EVAL-5 es manual)."""

import json
from pathlib import Path

import pytest
from evals.f3 import main

from bank_agent.bootstrap.settings import load_settings

ROOT = Path(__file__).resolve().parents[2]


def _run(tmp_path: Path, env: dict[str, str] | None = None) -> tuple[int, dict[str, object]]:
    code = main(["--provider", "fake", "--output-dir", str(tmp_path)], env or {})
    report = json.loads((tmp_path / "f3-fake.json").read_text(encoding="utf-8"))
    return code, report


def test_eval_1_escribe_ambos_informes_con_las_metricas(tmp_path: Path) -> None:
    code, report = _run(tmp_path)
    assert code == 0
    assert (tmp_path / "f3-fake.md").is_file()
    for key in ("hit_in_k", "s_pos", "s_neg", "margen", "umbral_calibrado", "cases"):
        assert key in report
    cases = report["cases"]
    assert isinstance(cases, list)
    assert len(cases) == 15
    assert all("score" in c and "status" in c for c in cases)
    assert all("hit_in_k" in c and "cited" in c for c in cases[:12])


def test_eval_1_el_json_es_determinista_y_sin_rutas_ni_tiempos(tmp_path: Path) -> None:
    _run(tmp_path)
    first = (tmp_path / "f3-fake.json").read_bytes()
    _run(tmp_path)
    assert (tmp_path / "f3-fake.json").read_bytes() == first
    text = first.decode("utf-8")
    assert str(ROOT) not in text
    assert "duration" not in text.lower()
    assert "timestamp" not in text.lower()
    data = json.loads(text)
    assert list(data) == sorted(data)


def test_eval_2_metas_del_modelo_falso(tmp_path: Path) -> None:
    code, report = _run(tmp_path)
    assert code == 0
    assert isinstance(report["hit_in_k"], int)
    assert report["hit_in_k"] >= 11
    assert report["negatives_ok"] is True
    assert isinstance(report["margen"], float)
    assert report["margen"] >= 0.02
    statuses = [c["status"] for c in report["cases"][12:]]  # type: ignore[index]  # lista de dicts
    assert statuses == ["no_information"] * 3


def test_eval_3_el_umbral_por_defecto_es_el_calibrado(tmp_path: Path) -> None:
    code, report = _run(tmp_path)
    calibrated = report["umbral_calibrado"]
    assert code == 0
    assert report["effective_min_score"] == calibrated
    assert load_settings({}).effective_min_score == calibrated
    example = {
        line.partition("=")[0]: line.partition("=")[2]
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    }
    assert float(example["BAP_RAG_MIN_SCORE"]) == calibrated


def test_eval_3_umbral_distinto_del_calibrado_termina_con_1(tmp_path: Path) -> None:
    calibrated = float(_run(tmp_path)[1]["umbral_calibrado"])  # type: ignore[arg-type]  # número
    code, report = _run(tmp_path, {"BAP_RAG_MIN_SCORE": str(round(calibrated + 0.01, 2))})
    assert code == 1
    assert report["effective_min_score"] == round(calibrated + 0.01, 2)


def test_eval_4_openai_sin_clave_termina_con_2_nombrando_la_variable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--provider", "openai", "--output-dir", str(tmp_path)], {}) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
