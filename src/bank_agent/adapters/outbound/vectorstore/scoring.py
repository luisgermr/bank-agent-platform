"""Similitud coseno exacta compartida por los índices."""

from collections.abc import Sequence

import numpy as np

from bank_agent.application.ports import Vector
from bank_agent.domain.models import Chunk, RetrievedChunk
from bank_agent.domain.retrieval import rank

SCORE_DECIMALS = 6


def top_k(
    query: Vector, chunks: Sequence[Chunk], matrix: np.ndarray, k: int
) -> list[RetrievedChunk]:
    """Los `k` mejores por coseno; desempate por `chunk_id` ascendente."""
    if not chunks:
        return []
    q = np.asarray(query, dtype=np.float64)
    m = matrix.astype(np.float64)
    denominators = np.linalg.norm(m, axis=1) * np.linalg.norm(q)
    dots = m @ q
    scores = np.divide(dots, denominators, out=np.zeros_like(dots), where=denominators > 0)
    scored = [
        RetrievedChunk(chunk, round(float(score), SCORE_DECIMALS))
        for chunk, score in zip(chunks, scores, strict=True)
    ]
    return rank(scored)[:k]
