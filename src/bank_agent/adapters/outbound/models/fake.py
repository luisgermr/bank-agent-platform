"""Adaptadores falsos y deterministas de los puertos de modelos."""

import asyncio
import hashlib
import math
from collections.abc import Sequence
from itertools import pairwise
from typing import Literal

from bank_agent.application.ports import (
    EmbeddingBatch,
    GeneratedAnswer,
    ModelProviderError,
    Vector,
)
from bank_agent.domain.cost import estimate_input_tokens, prompt_chars
from bank_agent.domain.models import RetrievedChunk, TokenUsage
from bank_agent.domain.text import normalize_words

HASHING_EMBEDDER_ID = "fake-hashing-512-v1"
DIMENSIONS = 512
STEM_LENGTH = 6

STOPWORDS = frozenset(
    [
        "a",
        "al",
        "algo",
        "ante",
        "con",
        "como",
        "cual",
        "cuales",
        "cuando",
        "cuanto",
        "cuanta",
        "cuantos",
        "cuantas",
        "de",
        "del",
        "desde",
        "debo",
        "debes",
        "donde",
        "e",
        "el",
        "ella",
        "ellos",
        "en",
        "entre",
        "era",
        "es",
        "esta",
        "estan",
        "este",
        "esto",
        "ha",
        "hay",
        "la",
        "las",
        "le",
        "les",
        "lo",
        "los",
        "mas",
        "me",
        "mi",
        "mis",
        "muy",
        "no",
        "o",
        "para",
        "pero",
        "por",
        "puede",
        "pueden",
        "puedo",
        "que",
        "quiero",
        "se",
        "si",
        "sin",
        "son",
        "su",
        "sus",
        "te",
        "tiene",
        "tienen",
        "tu",
        "tus",
        "un",
        "una",
        "uno",
        "unos",
        "unas",
        "y",
        "ya",
        "yo",
    ]
)


def _stem(word: str) -> str:
    return word[:STEM_LENGTH]


def _features(text: str) -> list[str]:
    stems = [_stem(w) for w in normalize_words(text) if w not in STOPWORDS]
    bigrams = [f"{a}_{b}" for a, b in pairwise(stems)]
    return stems + bigrams


class HashingEmbedder:
    """Bolsa de palabras con unigramas y bigramas hasheados con `blake2b` (512 dimensiones)."""

    @property
    def embedder_id(self) -> str:
        return HASHING_EMBEDDER_ID

    @property
    def model_id(self) -> str:
        return HASHING_EMBEDDER_ID

    @property
    def dimensions(self) -> int:
        return DIMENSIONS

    def vectorize(self, text: str) -> Vector:
        values = [0.0] * DIMENSIONS
        for feature in _features(text):
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % DIMENSIONS
            values[index] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in values))
        if norm == 0.0:
            return tuple(values)
        return tuple(v / norm for v in values)

    async def embed(
        self, texts: Sequence[str], *, timeout_s: float | None = None
    ) -> EmbeddingBatch:
        vectors = tuple(self.vectorize(text) for text in texts)
        words = sum(len(text.split()) for text in texts)
        return EmbeddingBatch(vectors, TokenUsage(words, 0), HASHING_EMBEDDER_ID)


FAKE_CHAT_MODEL_ID = "fake-chat-v1"
ANSWER_MAX_CHARS = 300
SENTENCE_END = ".!?"

FakeMode = Literal["normal", "slow", "error", "hallucinate", "no_answer", "cite_all"]


def _excerpt(text: str, max_output_tokens: int) -> str:
    """Inicio del fragmento (≤ 300 caracteres, cortado en fin de frase) y ≤ tope de palabras."""
    if len(text) > ANSWER_MAX_CHARS:
        head = text[:ANSWER_MAX_CHARS]
        cut = max(head.rfind(mark) for mark in SENTENCE_END)
        text = head[: cut + 1] if cut >= 0 else head
    return " ".join(text.split()[:max_output_tokens])


class FakeAnswerGenerator:
    """Generador extractivo y determinista; los modos se inyectan en las pruebas."""

    def __init__(self, mode: FakeMode = "normal", slow_seconds: float = 2.0) -> None:
        self._mode = mode
        self._slow_seconds = slow_seconds
        self.calls = 0

    @property
    def provider_name(self) -> str:
        return "fake"

    @property
    def model_id(self) -> str:
        return FAKE_CHAT_MODEL_ID

    async def generate(
        self,
        question: str,
        chunks: Sequence[RetrievedChunk],
        max_output_tokens: int,
        *,
        timeout_s: float | None = None,
    ) -> GeneratedAnswer:
        self.calls += 1
        if self._mode == "error":
            raise ModelProviderError("fallo simulado del proveedor")
        if self._mode == "slow":
            await asyncio.sleep(self._slow_seconds)
        input_tokens = estimate_input_tokens(prompt_chars(question, [c.chunk for c in chunks]))
        if self._mode == "no_answer" or not chunks:
            return GeneratedAnswer("", False, (), TokenUsage(input_tokens, 0), FAKE_CHAT_MODEL_ID)
        best = max(chunks, key=lambda item: item.score)
        text = _excerpt(best.chunk.text, max_output_tokens)
        cited: tuple[str, ...] = (best.chunk.chunk_id,)
        if self._mode == "hallucinate":
            cited = ("chunk-no-recuperado",)
        elif self._mode == "cite_all":
            cited = tuple(item.chunk.chunk_id for item in reversed(chunks))
        usage = TokenUsage(input_tokens, len(text.split()))
        return GeneratedAnswer(text, True, cited, usage, FAKE_CHAT_MODEL_ID)
