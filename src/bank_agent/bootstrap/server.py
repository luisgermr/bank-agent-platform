"""Composición y arranque del servicio HTTP."""

from collections.abc import Sequence

import logfire
import uvicorn
from fastapi import FastAPI
from opentelemetry.sdk.trace import SpanProcessor

from bank_agent.adapters.inbound.http.app import create_app
from bank_agent.adapters.outbound.telemetry.otel import OpenTelemetryTelemetry
from bank_agent.application.ports import VectorIndex
from bank_agent.bootstrap.container import build_answer_question, build_embedder, open_index
from bank_agent.bootstrap.settings import Settings
from bank_agent.bootstrap.telemetry_setup import configure_telemetry

HOST = "127.0.0.1"


def build_app(
    settings: Settings,
    index: VectorIndex | None = None,
    *,
    extra_processors: Sequence[SpanProcessor] = (),
    console: bool = True,
) -> FastAPI:
    """Compone la app. Lanza `IndexNotFoundError` si falta el índice o es de otro embedder.

    `index` solo lo inyectan las pruebas; el servicio abre el índice en disco.
    """
    embedder = build_embedder(settings)
    index = index or open_index(settings, embedder)
    configure_telemetry(settings, extra_processors=extra_processors, console=console)
    telemetry = OpenTelemetryTelemetry()
    use_case = build_answer_question(settings, index, embedder=embedder, telemetry=telemetry)
    app = create_app(use_case, telemetry)
    # Los argumentos de la petición (pregunta, `customer_id`) no se registran en el tramo de
    # servidor: devolver `None` desactiva `fastapi.arguments.*` de logfire.
    logfire.instrument_fastapi(app, capture_headers=False, request_attributes_mapper=_no_arguments)
    return app


def _no_arguments(_request: object, _attributes: object) -> None:
    return None


def serve(settings: Settings) -> None:
    uvicorn.run(build_app(settings), host=HOST, port=settings.port)
