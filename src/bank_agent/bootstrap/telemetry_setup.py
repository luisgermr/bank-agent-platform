"""Configuración del SDK de OpenTelemetry mediante logfire (único lugar que lo hace)."""

import logging
from collections.abc import Sequence

import logfire
from opentelemetry.sdk.trace import SpanProcessor

from bank_agent.bootstrap.settings import Settings

SERVICE_NAME = "bank-agent"


def configure_telemetry(
    settings: Settings,
    *,
    extra_processors: Sequence[SpanProcessor] = (),
    console: bool = True,
) -> None:
    """Exporta a Logfire solo si hay `LOGFIRE_TOKEN`; sin él, las trazas quedan locales.

    La instrumentación de Pydantic AI no captura contenido salvo con
    `BAP_TELEMETRY_CAPTURE_CONTENT=true`.
    """
    token = settings.logfire_token.get_secret_value() if settings.logfire_token else None
    logfire.configure(
        send_to_logfire="if-token-present",
        token=token or None,
        service_name=SERVICE_NAME,
        console=None if console else False,
        metrics=False,
        additional_span_processors=list(extra_processors) or None,
    )
    logfire.instrument_pydantic_ai(include_content=settings.telemetry_capture_content)
    _correlate_logs()


def _correlate_logs() -> None:
    """Los logs de `bank_agent` salen por `logging` y se correlacionan con la traza activa."""
    logger = logging.getLogger("bank_agent")
    for handler in list(logger.handlers):
        if isinstance(handler, logfire.LogfireLoggingHandler):
            logger.removeHandler(handler)
    logger.addHandler(logfire.LogfireLoggingHandler())
    logger.setLevel(logging.INFO)
