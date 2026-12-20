"""OpenAIEmbedder: puerto `Embedder` sobre `AsyncOpenAI.embeddings` (sin reintentos)."""

from collections.abc import Sequence

import httpx
from openai import AsyncOpenAI, OpenAIError

from bank_agent.application.errors import ConfigurationError
from bank_agent.application.ports import EmbeddingBatch, ModelProviderError
from bank_agent.domain.models import TokenUsage

DIMENSIONS_BY_MODEL = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
}


class OpenAIEmbedder:
    """El cliente se crea en `bootstrap` con `max_retries=0`."""

    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        if model not in DIMENSIONS_BY_MODEL:
            raise ConfigurationError(
                "BAP_OPENAI_EMBEDDING_MODEL: modelo no soportado; admitidos: "
                + ", ".join(sorted(DIMENSIONS_BY_MODEL))
            )
        self._client = client
        self._model = model

    @property
    def embedder_id(self) -> str:
        return f"openai-{self._model}"

    @property
    def model_id(self) -> str:
        return self._model

    @property
    def dimensions(self) -> int:
        return DIMENSIONS_BY_MODEL[self._model]

    async def embed(
        self, texts: Sequence[str], *, timeout_s: float | None = None
    ) -> EmbeddingBatch:
        try:
            response = await self._client.embeddings.create(
                model=self._model,
                input=list(texts),
                encoding_format="float",
                timeout=timeout_s,
            )
            ordered = sorted(response.data, key=lambda item: item.index)
            vectors = tuple(tuple(float(x) for x in item.embedding) for item in ordered)
            usage = TokenUsage(response.usage.prompt_tokens, 0)
        except (OpenAIError, httpx.HTTPError, ValueError, AttributeError) as error:
            raise ModelProviderError(
                f"fallo del proveedor de embeddings: {type(error).__name__}"
            ) from None
        if len(vectors) != len(texts):
            raise ModelProviderError("el proveedor devolvió un número inesperado de embeddings")
        return EmbeddingBatch(vectors, usage, self._model)
