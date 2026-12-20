"""Evaluación F3 (Pydantic Evals): recuperación, citas y sin información.

Uso: `uv run python -m evals.f3 --provider fake|openai [--output-dir var/evals]`.
Códigos de salida: 0 metas cumplidas (o `openai`, sin metas); 1 metas incumplidas; 2 configuración.
"""

import argparse
import asyncio
import io
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator, EvaluatorContext

from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.application.errors import ConfigurationError
from bank_agent.application.ports import IndexNotFoundError, VectorIndex
from bank_agent.bootstrap.container import (
    build_answer_question,
    build_embedder,
    build_memory_index,
    open_index,
)
from bank_agent.bootstrap.settings import Settings, load_settings
from bank_agent.domain.models import AnswerStatus, QuestionRequest

CASES_FILE = Path(__file__).with_name("f3_cases.yaml")
HIT_RATE_GOAL = 11 / 12
MARGIN_GOAL = 0.02
SCORE_DECIMALS = 6

EXIT_OK = 0
EXIT_GOALS = 1
EXIT_CONFIG = 2


@dataclass(frozen=True)
class Expected:
    document_id: str
    section: str


@dataclass(frozen=True)
class CaseInput:
    question: str


@dataclass(frozen=True)
class CaseOutput:
    status: str
    sources: tuple[tuple[str, str], ...]
    candidates: tuple[tuple[str, str], ...]
    scores: tuple[float, ...]


@dataclass
class HitInK(Evaluator[CaseInput, CaseOutput, Expected]):
    """La fuente esperada está entre los candidatos (antes del umbral)."""

    def evaluate(self, ctx: EvaluatorContext[CaseInput, CaseOutput, Expected]) -> dict[str, bool]:
        if ctx.metadata is None:
            return {}
        key = (ctx.metadata.document_id, ctx.metadata.section)
        return {"hit_in_k": key in ctx.output.candidates}


@dataclass
class Cited(Evaluator[CaseInput, CaseOutput, Expected]):
    """La respuesta cita la fuente esperada."""

    def evaluate(self, ctx: EvaluatorContext[CaseInput, CaseOutput, Expected]) -> dict[str, bool]:
        if ctx.metadata is None:
            return {}
        key = (ctx.metadata.document_id, ctx.metadata.section)
        return {"cited": key in ctx.output.sources}


@dataclass
class CorrectNoInformation(Evaluator[CaseInput, CaseOutput, Expected]):
    """Casos sin fuente esperada: la respuesta debe ser `no_information`."""

    def evaluate(self, ctx: EvaluatorContext[CaseInput, CaseOutput, Expected]) -> dict[str, bool]:
        if ctx.metadata is not None:
            return {}
        return {"no_information": ctx.output.status == AnswerStatus.NO_INFORMATION.value}


def load_cases(path: Path = CASES_FILE) -> list[dict[str, Any]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = data["cases"]
    return cases


def build_dataset(cases: Sequence[Mapping[str, Any]]) -> Dataset[CaseInput, CaseOutput, Expected]:
    return Dataset(
        name="f3",
        cases=[
            Case(
                name=str(case["id"]),
                inputs=CaseInput(case["question"]),
                metadata=Expected(**case["expected"]) if case["expected"] else None,
            )
            for case in cases
        ],
        evaluators=[HitInK(), Cited(), CorrectNoInformation()],
    )


def _rounded(value: float) -> float:
    return round(value, SCORE_DECIMALS)


async def run_cases(use_case: AnswerQuestion) -> dict[str, CaseOutput]:
    """Ejecuta los casos con Pydantic Evals; cada pregunta pasa por el caso de uso."""
    outputs: dict[str, CaseOutput] = {}
    cases = load_cases()
    dataset = build_dataset(cases)

    async def task(inputs: CaseInput) -> CaseOutput:
        result = await use_case.execute(QuestionRequest("evaluacion", inputs.question))
        report = result.retrieval
        candidates = report.candidates if report else ()
        output = CaseOutput(
            status=result.answer.status.value,
            sources=tuple((s.document_id, s.section) for s in result.answer.sources),
            candidates=tuple((c.chunk.document_id, c.chunk.section) for c in candidates),
            scores=tuple(_rounded(c.score) for c in candidates),
        )
        outputs[inputs.question] = output
        return output

    report = await dataset.evaluate(task, max_concurrency=1, progress=False)
    failed = [case.name for case in report.failures]
    if failed:
        raise RuntimeError(f"fallaron casos de evaluación: {failed}")
    return {str(case["id"]): outputs[case["question"]] for case in cases}


def summarize(
    cases: Sequence[Mapping[str, Any]],
    outputs: Mapping[str, CaseOutput],
    settings: Settings,
) -> dict[str, Any]:
    """Métricas y calibración; solo valores deterministas (sin marcas de tiempo ni rutas)."""
    rows: list[dict[str, Any]] = []
    s_pos_values: list[float] = []
    s_neg_values: list[float] = []
    hits = 0
    positives = 0
    negatives_ok = True
    for case in cases:
        output = outputs[str(case["id"])]
        expected = case["expected"]
        row: dict[str, Any] = {
            "id": case["id"],
            "question": case["question"],
            "status": output.status,
            "top1_score": output.scores[0] if output.scores else None,
        }
        if expected:
            key = (expected["document_id"], expected["section"])
            hit = key in output.candidates
            score = output.scores[output.candidates.index(key)] if hit else None
            positives += 1
            hits += int(hit)
            if score is not None:
                s_pos_values.append(score)
            row |= {
                "expected": f"{key[0]} > {key[1]}",
                "hit_in_k": hit,
                "cited": key in output.sources,
                "score": score,
            }
        else:
            ok = output.status == AnswerStatus.NO_INFORMATION.value
            negatives_ok = negatives_ok and ok
            if output.scores:
                s_neg_values.append(output.scores[0])
            row |= {"expected": None, "no_information": ok, "score": row["top1_score"]}
        rows.append(row)

    s_pos = min(s_pos_values) if s_pos_values else 0.0
    s_neg = max(s_neg_values) if s_neg_values else 0.0
    margin = _rounded(s_pos - s_neg)
    calibrated = round((s_pos + s_neg) / 2, 2)
    effective = settings.effective_min_score
    return {
        "provider": settings.model_provider,
        "k": settings.rag_top_k,
        "effective_min_score": effective,
        "cases": rows,
        "hit_in_k": hits,
        "hit_in_k_total": positives,
        "negatives_ok": negatives_ok,
        "s_pos": s_pos,
        "s_neg": s_neg,
        "margen": margin,
        "umbral_calibrado": calibrated,
        "umbral_efectivo_coincide": effective == calibrated,
    }


def goals_met(summary: Mapping[str, Any]) -> bool:
    return bool(
        summary["hit_in_k"] / summary["hit_in_k_total"] >= HIT_RATE_GOAL
        and summary["negatives_ok"]
        and summary["margen"] >= MARGIN_GOAL
        and summary["umbral_efectivo_coincide"]
    )


def render_markdown(summary: Mapping[str, Any]) -> str:
    lines = [
        f"# Evaluación F3 — proveedor {summary['provider']}",
        "",
        f"- k: {summary['k']}",
        f"- Umbral efectivo: {summary['effective_min_score']}",
        f"- Acierto en k (casos 1-12): {summary['hit_in_k']}/{summary['hit_in_k_total']}",
        f"- Casos 13-15 sin información: {'sí' if summary['negatives_ok'] else 'no'}",
        f"- s_pos: {summary['s_pos']}",
        f"- s_neg: {summary['s_neg']}",
        f"- Margen: {summary['margen']}",
        f"- Umbral calibrado: {summary['umbral_calibrado']}",
        "",
        "| Caso | Estado | Acierto en k | Cita | Sin información | Puntuación | Pregunta |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in summary["cases"]:
        lines.append(
            "| {id} | {status} | {hit} | {cited} | {noinfo} | {score} | {question} |".format(
                id=row["id"],
                status=row["status"],
                hit=_mark(row.get("hit_in_k")),
                cited=_mark(row.get("cited")),
                noinfo=_mark(row.get("no_information")),
                score=row["score"],
                question=row["question"],
            )
        )
    return "\n".join(lines) + "\n"


def _mark(value: bool | None) -> str:
    return "-" if value is None else ("sí" if value else "no")


def write_reports(summary: Mapping[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    provider = summary["provider"]
    payload = json.dumps(summary, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    (output_dir / f"f3-{provider}.json").write_text(payload, encoding="utf-8", newline="\n")
    (output_dir / f"f3-{provider}.md").write_text(
        render_markdown(summary), encoding="utf-8", newline="\n"
    )


async def evaluate(settings: Settings, output_dir: Path) -> int:
    embedder = build_embedder(settings)
    index: VectorIndex
    if settings.model_provider == "fake":
        index = await build_memory_index(settings)
    else:
        index = open_index(settings, embedder)
    use_case = build_answer_question(settings, index, embedder=embedder)
    cases = load_cases()
    summary = summarize(cases, await run_cases(use_case), settings)
    write_reports(summary, output_dir)
    met = goals_met(summary)
    print(
        f"f3 provider={summary['provider']} acierto_en_k={summary['hit_in_k']}/"
        f"{summary['hit_in_k_total']} margen={summary['margen']} "
        f"umbral_calibrado={summary['umbral_calibrado']} "
        f"umbral_efectivo={summary['effective_min_score']}"
    )
    if settings.model_provider == "openai":
        return EXIT_OK
    if not met:
        print("f3: metas no cumplidas", file=sys.stderr)
    return EXIT_OK if met else EXIT_GOALS


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evals.f3", description="Evaluación F3")
    parser.add_argument("--provider", choices=["fake", "openai"], required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("var/evals"))
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    overrides = {"BAP_MODEL_PROVIDER": args.provider}
    try:
        settings = load_settings(env, overrides)
        return asyncio.run(evaluate(settings, args.output_dir))
    except ConfigurationError as error:
        print(error, file=sys.stderr)
        return EXIT_CONFIG
    except IndexNotFoundError as error:
        print(error, file=sys.stderr)
        return EXIT_CONFIG


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
