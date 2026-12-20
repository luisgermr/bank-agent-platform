"""Caso de uso AnswerQuestion: ámbito, recuperación, presupuesto, generación y citas."""

import asyncio
import logging
from dataclasses import dataclass, field
from decimal import Decimal

from bank_agent.application.ports import (
    AnswerGenerator,
    Clock,
    Embedder,
    ModelProviderError,
    Telemetry,
    VectorIndex,
)
from bank_agent.domain import messages
from bank_agent.domain.cost import CostEstimator, prompt_chars
from bank_agent.domain.limits import RequestLimits
from bank_agent.domain.models import (
    Answer,
    AnswerResult,
    AnswerStatus,
    DegradedReason,
    QuestionRequest,
    RetrievalReport,
    TokenUsage,
)
from bank_agent.domain.retrieval import RetrievalPolicy, cited_sources
from bank_agent.domain.scope import ScopeDecision, ScopePolicy

logger = logging.getLogger("bank_agent.answer_question")


class _Degraded(Exception):
    def __init__(self, reason: DegradedReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(slots=True)
class _Run:
    """Estado mutable de una petición."""

    model_calls: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
    cost: Decimal = Decimal(0)
    report: RetrievalReport | None = None


class AnswerQuestion:
    def __init__(
        self,
        *,
        embedder: Embedder,
        index: VectorIndex,
        generator: AnswerGenerator,
        telemetry: Telemetry,
        clock: Clock,
        estimator: CostEstimator,
        retrieval: RetrievalPolicy,
        limits: RequestLimits,
        capture_content: bool = False,
    ) -> None:
        self._embedder = embedder
        self._index = index
        self._generator = generator
        self._telemetry = telemetry
        self._clock = clock
        self._estimator = estimator
        self._retrieval = retrieval
        self._limits = limits
        self._capture_content = capture_content
        self._scope = ScopePolicy()

    async def execute(self, request: QuestionRequest) -> AnswerResult:
        started = self._clock.monotonic()
        run = _Run()
        degraded: DegradedReason | None = None
        with self._telemetry.span("answer_question"):
            try:
                async with asyncio.timeout(self._limits.max_duration_s):
                    answer = await self._answer(request, run, started)
            except TimeoutError:
                degraded = DegradedReason.TIMEOUT
            except ModelProviderError as error:
                self._telemetry.record_error(error)
                degraded = DegradedReason.PROVIDER_ERROR
            except _Degraded as signal:
                degraded = signal.reason
            if degraded is not None:
                answer = Answer(messages.DEGRADED, AnswerStatus.DEGRADED)
                logger.warning(
                    "respuesta degradada reason=%s trace_id=%s",
                    degraded.value,
                    self._telemetry.current_trace_id(),
                )
            self._finish(request, answer, run, degraded, started)
        return AnswerResult(
            answer=answer,
            retrieval=run.report,
            usage=run.usage,
            cost_usd=run.cost,
            model_calls=run.model_calls,
            degraded_reason=degraded,
        )

    def _finish(
        self,
        request: QuestionRequest,
        answer: Answer,
        run: _Run,
        degraded: DegradedReason | None,
        started: float,
    ) -> None:
        attributes: dict[str, str | int | float | bool] = {
            "bank_agent.outcome": answer.status.value,
            "bank_agent.latency_ms": round((self._clock.monotonic() - started) * 1000, 3),
            "gen_ai.provider.name": self._generator.provider_name,
            "gen_ai.usage.input_tokens": run.usage.input_tokens,
            "gen_ai.usage.output_tokens": run.usage.output_tokens,
            "bank_agent.cost_usd": float(run.cost),
            "bank_agent.model_calls": run.model_calls,
        }
        if degraded is not None:
            attributes["bank_agent.degraded_reason"] = degraded.value
        if self._capture_content:
            attributes["bank_agent.question"] = request.question
            attributes["bank_agent.answer"] = answer.text
        self._telemetry.set_attributes(attributes)

    def _remaining(self, started: float) -> float:
        return max(self._limits.max_duration_s - (self._clock.monotonic() - started), 0.001)

    def _check_model_call(self, run: _Run) -> None:
        if not self._limits.allows_model_call(run.model_calls):
            raise _Degraded(DegradedReason.MAX_MODEL_CALLS)

    async def _answer(self, request: QuestionRequest, run: _Run, started: float) -> Answer:
        if self._scope.classify(request.question) is ScopeDecision.OUT_OF_SCOPE:
            return Answer(messages.OUT_OF_SCOPE, AnswerStatus.OUT_OF_SCOPE)

        self._check_model_call(run)
        run.model_calls += 1
        with self._telemetry.span("rag.embed_query"):
            batch = await self._embedder.embed(
                [request.question], timeout_s=self._remaining(started)
            )
        run.usage += batch.usage
        run.cost += self._estimator.cost(self._embedder.model_id, batch.usage)

        with self._telemetry.span("rag.retrieve"):
            found = await self._index.search(batch.vectors[0], self._retrieval.k)
            report = self._retrieval.apply(found)
            run.report = report
            self._telemetry.set_attributes(
                {
                    "bank_agent.rag.k": report.k,
                    "bank_agent.rag.min_score": report.min_score,
                    "bank_agent.rag.candidates": len(report.candidates),
                    "bank_agent.rag.chunks_used": len(report.used),
                    "bank_agent.rag.chunk_ids": [c.chunk.chunk_id for c in report.candidates],
                    "bank_agent.rag.scores": [c.score for c in report.candidates],
                }
            )
        if not report.used:
            return Answer(messages.NO_INFORMATION, AnswerStatus.NO_INFORMATION)

        self._check_model_call(run)
        chars = prompt_chars(request.question, [item.chunk for item in report.used])
        estimated = self._estimator.estimate_generation(
            self._generator.model_id, run.cost, chars, self._limits.max_output_tokens
        )
        if not self._limits.allows_cost(estimated):
            raise _Degraded(DegradedReason.MAX_COST)
        run.model_calls += 1
        with self._telemetry.span("llm.generate"):
            generated = await self._generator.generate(
                request.question,
                report.used,
                self._limits.max_output_tokens,
                timeout_s=self._remaining(started),
            )
        run.usage += generated.usage
        run.cost += self._estimator.cost(self._generator.model_id, generated.usage)

        used_ids = {item.chunk.chunk_id for item in report.used}
        valid = [cid for cid in generated.cited_chunk_ids if cid in used_ids]
        if not generated.has_answer or not valid or not generated.text.strip():
            return Answer(messages.NO_INFORMATION, AnswerStatus.NO_INFORMATION)
        return Answer(
            generated.text,
            AnswerStatus.ANSWERED,
            cited_sources(report.used, valid),
        )
