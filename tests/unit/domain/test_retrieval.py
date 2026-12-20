"""RAG-5 y reglas de recuperación."""

import pytest

from bank_agent.domain.models import Chunk, RetrievedChunk
from bank_agent.domain.retrieval import RetrievalPolicy, cited_sources, rank


def _rc(chunk_id: str, score: float, doc: str = "d", section: str = "s") -> RetrievedChunk:
    return RetrievedChunk(Chunk(chunk_id, doc, doc.upper(), section, 0, "texto"), score)


def test_rag_5_empate_se_ordena_por_chunk_id_y_es_estable() -> None:
    items = [_rc("b", 0.5), _rc("a", 0.5), _rc("c", 0.9)]
    first = [i.chunk.chunk_id for i in rank(items)]
    again = [i.chunk.chunk_id for i in rank(reversed(items))]
    assert first == ["c", "a", "b"]
    assert again == first


def test_politica_toma_k_y_luego_descarta_bajo_umbral() -> None:
    items = [_rc("a", 0.9), _rc("b", 0.5), _rc("c", 0.4), _rc("d", 0.1)]
    report = RetrievalPolicy(k=3, min_score=0.45).apply(items)
    assert [i.chunk.chunk_id for i in report.candidates] == ["a", "b", "c"]
    assert [i.chunk.chunk_id for i in report.used] == ["a", "b"]
    assert report.k == 3
    assert report.min_score == 0.45


def test_umbral_igual_a_la_puntuacion_se_conserva() -> None:
    report = RetrievalPolicy(k=2, min_score=0.5).apply([_rc("a", 0.5)])
    assert len(report.used) == 1


@pytest.mark.parametrize(("k", "min_score"), [(0, 0.0), (21, 0.0), (1, -1.01), (1, 1.01)])
def test_politica_rechaza_valores_fuera_de_rango(k: int, min_score: float) -> None:
    with pytest.raises(ValueError, match="debe estar entre"):
        RetrievalPolicy(k=k, min_score=min_score)


@pytest.mark.parametrize(("k", "min_score"), [(1, -1.0), (20, 1.0)])
def test_politica_acepta_bordes(k: int, min_score: float) -> None:
    assert RetrievalPolicy(k=k, min_score=min_score).k == k


def test_fuentes_unicas_en_orden_de_puntuacion_y_solo_citadas() -> None:
    used = [_rc("a", 0.9, "d1", "S1"), _rc("b", 0.8, "d1", "S1"), _rc("c", 0.7, "d2", "S2")]
    sources = cited_sources(used, ["c", "b", "a", "zzz"])
    assert [(s.document_id, s.section) for s in sources] == [("d1", "S1"), ("d2", "S2")]
    assert cited_sources(used, ["zzz"]) == ()
