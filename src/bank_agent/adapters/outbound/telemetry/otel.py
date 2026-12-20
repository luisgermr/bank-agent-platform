"""OpenTelemetryTelemetry: puerto `Telemetry` sobre la API estándar de OpenTelemetry."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from bank_agent.application.ports import AttributeValue

TRACER_NAME = "bank_agent"


class OpenTelemetryTelemetry:
    """El SDK y el exportador los configura `bootstrap` (logfire); aquí solo la API."""

    @contextmanager
    def span(
        self, name: str, attributes: Mapping[str, AttributeValue] | None = None
    ) -> Iterator[None]:
        tracer = trace.get_tracer(TRACER_NAME)
        with tracer.start_as_current_span(name, attributes=dict(attributes or {})):
            yield

    def set_attributes(self, attributes: Mapping[str, AttributeValue]) -> None:
        trace.get_current_span().set_attributes(dict(attributes))

    def record_error(self, error: BaseException) -> None:
        span = trace.get_current_span()
        span.record_exception(error)
        span.set_status(Status(StatusCode.ERROR, type(error).__name__))

    def current_trace_id(self) -> str:
        return format(trace.get_current_span().get_span_context().trace_id, "032x")
