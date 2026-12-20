"""RetrievalPolicy: orden determinista, k, umbral y fuentes citadas."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from bank_agent.domain.models import RetrievalReport, RetrievedChunk, Source


def rank(scored: Iterable[RetrievedChunk]) -> list[RetrievedChunk]:
    """Puntuación descendente; a igualdad, `chunk_id` ascendente."""
    return sorted(scored, key=lambda item: (-item.score, item.chunk.chunk_id))


@dataclass(frozen=True, slots=True)
class RetrievalPolicy:
    k: int
    min_score: float

    def __post_init__(self) -> None:
        if not 1 <= self.k <= 20:
            raise ValueError("k debe estar entre 1 y 20")
        if not -1.0 <= self.min_score <= 1.0:
            raise ValueError("el umbral debe estar entre -1 y 1")

    def apply(self, scored: Iterable[RetrievedChunk]) -> RetrievalReport:
        """Toma los k primeros y después descarta los de puntuación menor que el umbral."""
        candidates = tuple(rank(scored)[: self.k])
        used = tuple(item for item in candidates if item.score >= self.min_score)
        return RetrievalReport(k=self.k, min_score=self.min_score, candidates=candidates, used=used)


def cited_sources(
    used: Sequence[RetrievedChunk], cited_chunk_ids: Iterable[str]
) -> tuple[Source, ...]:
    """Fuentes únicas (documento + sección) de las citas válidas, en orden de puntuación."""
    cited = set(cited_chunk_ids)
    seen: set[tuple[str, str]] = set()
    sources: list[Source] = []
    for item in used:
        chunk = item.chunk
        key = (chunk.document_id, chunk.section)
        if chunk.chunk_id in cited and key not in seen:
            seen.add(key)
            sources.append(Source(chunk.document_id, chunk.document_title, chunk.section))
    return tuple(sources)
