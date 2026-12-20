"""IDX-1, IDX-7, CFG-4, CFG-8 (CLI): `bank-agent index` en proceso."""

import re
import sqlite3
from pathlib import Path

import pytest

from bank_agent.bootstrap.entrypoint import main

ROOT = Path(__file__).resolve().parents[2]


def _env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {
        "BAP_MODEL_PROVIDER": "fake",
        "BAP_KB_DIR": str(ROOT / "data" / "kb"),
        "BAP_INDEX_DIR": str(tmp_path / "index"),
        **extra,
    }


def test_idx_1_indexa_la_base_con_fake(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """IDX-1: código 0, añadidos=12 y fragmentos=N >= 12."""
    assert main(["index"], _env(tmp_path)) == 0
    out = capsys.readouterr().out.strip()
    match = re.fullmatch(
        r"añadidos=12 actualizados=0 sin_cambios=0 eliminados=0 fragmentos=(\d+)", out
    )
    assert match is not None, out
    chunks = int(match.group(1))
    assert chunks >= 12
    index_file = tmp_path / "index" / "fake-hashing-512-v1.sqlite"
    with sqlite3.connect(index_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] == chunks
    assert main(["index"], _env(tmp_path)) == 0
    assert f"sin_cambios=12 eliminados=0 fragmentos={chunks}" in capsys.readouterr().out


def test_idx_7_base_vacia_termina_con_2_y_no_toca_el_indice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """IDX-7."""
    empty = tmp_path / "vacia"
    empty.mkdir()
    assert main(["index"], _env(tmp_path)) == 0
    index_file = tmp_path / "index" / "fake-hashing-512-v1.sqlite"
    before = index_file.read_bytes()
    capsys.readouterr()
    assert main(["index"], _env(tmp_path, BAP_KB_DIR=str(empty))) == 2
    assert f"no hay documentos en {empty}" in capsys.readouterr().err
    assert index_file.read_bytes() == before


def test_documento_mal_formado_termina_con_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "roto.md").write_text("## Sin título\ntexto\n", encoding="utf-8")
    assert main(["index"], _env(tmp_path, BAP_KB_DIR=str(kb))) == 2
    assert "roto.md" in capsys.readouterr().err


def test_documento_no_utf8_o_con_seccion_duplicada_termina_con_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "latin.md").write_bytes(b"# T\n## S\ncaf\xe9\n")
    assert main(["index"], _env(tmp_path, BAP_KB_DIR=str(kb))) == 2
    assert "latin.md" in capsys.readouterr().err
    (kb / "latin.md").unlink()
    (kb / "dup.md").write_text("# T\n## S\na\n## S\nb\n", encoding="utf-8")
    assert main(["index"], _env(tmp_path, BAP_KB_DIR=str(kb))) == 2
    assert "dup.md" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("BAP_RAG_TOP_K", "0"),
        ("BAP_RAG_MIN_SCORE", "1.01"),
        ("BAP_LIMIT_MAX_DURATION_S", "120.01"),
        ("BAP_LIMIT_MAX_MODEL_CALLS", "11"),
        ("BAP_LIMIT_MAX_COST_USD", "0"),
        ("BAP_MAX_OUTPUT_TOKENS", "4001"),
        ("BAP_MODEL_PROVIDER", "azure"),
    ],
)
def test_cfg_4_cfg_8_index_con_configuracion_invalida_termina_con_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], variable: str, value: str
) -> None:
    assert main(["index"], _env(tmp_path, **{variable: value})) == 2
    assert variable in capsys.readouterr().err
    assert not (tmp_path / "index").exists()
