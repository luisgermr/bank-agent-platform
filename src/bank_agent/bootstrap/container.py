"""Composición: único lugar que instancia adaptadores a partir de `Settings`."""

from decimal import Decimal

from openai import AsyncOpenAI

from bank_agent.adapters.outbound.clock import SystemClock
from bank_agent.adapters.outbound.knowledge_base.markdown_chunker import MarkdownSectionChunker
from bank_agent.adapters.outbound.knowledge_base.markdown_source import MarkdownDocumentSource
from bank_agent.adapters.outbound.models.fake import FakeAnswerGenerator, HashingEmbedder
from bank_agent.adapters.outbound.models.openai_embedder import OpenAIEmbedder
from bank_agent.adapters.outbound.models.openai_generator import PydanticAIAnswerGenerator
from bank_agent.adapters.outbound.telemetry.otel import OpenTelemetryTelemetry
from bank_agent.adapters.outbound.vectorstore.memory_index import InMemoryVectorIndex
from bank_agent.adapters.outbound.vectorstore.sqlite_index import SqliteVectorIndex
from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.application.errors import ConfigurationError
from bank_agent.application.index_knowledge_base import IndexKnowledgeBase
from bank_agent.application.ports import (
    AnswerGenerator,
    Embedder,
    Telemetry,
    VectorIndex,
)
from bank_agent.bootstrap.prices import load_prices
from bank_agent.bootstrap.settings import Settings
from bank_agent.domain.cost import CostEstimator
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.retrieval import RetrievalPolicy


def _openai_client(settings: Settings) -> AsyncOpenAI:
    """Cliente sin reintentos implícitos (`max_retries=0`): el comportamiento es el declarado."""
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    return AsyncOpenAI(api_key=key, max_retries=0)


def build_embedder(settings: Settings) -> Embedder:
    if settings.model_provider == "openai":
        return OpenAIEmbedder(_openai_client(settings), settings.openai_embedding_model)
    return HashingEmbedder()


def build_generator(settings: Settings) -> AnswerGenerator:
    if settings.model_provider == "openai":
        return PydanticAIAnswerGenerator(_openai_client(settings), settings.openai_chat_model)
    return FakeAnswerGenerator()


def build_index_knowledge_base(
    settings: Settings, index: VectorIndex | None = None
) -> IndexKnowledgeBase:
    embedder = build_embedder(settings)
    target = index or SqliteVectorIndex.for_indexing(
        settings.index_dir, embedder.embedder_id, embedder.dimensions
    )
    return IndexKnowledgeBase(
        MarkdownDocumentSource(settings.kb_dir), MarkdownSectionChunker(), embedder, target
    )


def open_index(settings: Settings, embedder: Embedder) -> SqliteVectorIndex:
    """Índice existente del embedder configurado; `IndexNotFoundError` si no hay o no coincide."""
    return SqliteVectorIndex.open_existing(
        settings.index_dir, embedder.embedder_id, embedder.dimensions
    )


async def build_memory_index(settings: Settings) -> InMemoryVectorIndex:
    """Indexa la base documental en memoria (evaluación sin estado en disco)."""
    embedder = build_embedder(settings)
    index = InMemoryVectorIndex(embedder.embedder_id)
    await build_index_knowledge_base(settings, index).execute()
    return index


def build_answer_question(
    settings: Settings,
    index: VectorIndex,
    *,
    embedder: Embedder | None = None,
    generator: AnswerGenerator | None = None,
    telemetry: Telemetry | None = None,
) -> AnswerQuestion:
    embedder = embedder or build_embedder(settings)
    generator = generator or build_generator(settings)
    prices = load_prices(settings.prices_file)
    for model_id in (embedder.model_id, generator.model_id):
        if model_id not in prices:
            raise ConfigurationError(
                f"BAP_PRICES_FILE: falta el precio del modelo {model_id} en {settings.prices_file}"
            )
    return AnswerQuestion(
        embedder=embedder,
        index=index,
        generator=generator,
        telemetry=telemetry or OpenTelemetryTelemetry(),
        clock=SystemClock(),
        estimator=CostEstimator(prices),
        retrieval=RetrievalPolicy(settings.rag_top_k, settings.effective_min_score),
        limits=RequestLimits(
            settings.effective_max_duration_s,
            settings.limit_max_model_calls,
            Decimal(settings.limit_max_cost_usd),
            settings.max_output_tokens,
        ),
        capture_content=settings.telemetry_capture_content,
    )
