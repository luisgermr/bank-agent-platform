"""App FastAPI: valida, llama al caso de uso y mapea. Sin lógica de negocio."""

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from bank_agent.adapters.inbound.http.schemas import (
    AnswerResponseDTO,
    ErrorBodyDTO,
    ErrorDetailDTO,
    ErrorResponseDTO,
    HealthDTO,
    QuestionRequestDTO,
    SourceDTO,
)
from bank_agent.application.answer_question import AnswerQuestion
from bank_agent.application.ports import Telemetry
from bank_agent.domain.models import QuestionRequest

_MESSAGES = {
    "missing": "el campo es obligatorio",
    "extra_forbidden": "campo no permitido",
    "string_too_short": "no puede estar vacío",
    "string_too_long": "supera la longitud máxima permitida",
    "string_pattern_mismatch": "no cumple el formato permitido",
    "string_type": "debe ser texto",
    "json_invalid": "el cuerpo no es un JSON válido",
}


def _field_of(location: tuple[int | str, ...]) -> str:
    parts = [str(part) for part in location if part != "body"]
    return parts[0] if parts and not parts[0].isdigit() else "body"


def _error(
    status_code: int, code: str, message: str, trace_id: str, details: list[ErrorDetailDTO] | None
) -> JSONResponse:
    body = ErrorResponseDTO(
        error=ErrorBodyDTO(
            code=code,
            message=message,
            details=details or [],
            trace_id=trace_id,
        )
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def create_app(answer_question: AnswerQuestion, telemetry: Telemetry) -> FastAPI:
    app = FastAPI(
        title="Bank Agent Platform",
        version="1.0.0",
        description="Agente de atención de un banco ficticio: preguntas sobre productos y "
        "procedimientos con respuesta que cita su fuente.",
    )
    router = APIRouter(prefix="/v1")

    @router.post(
        "/questions",
        response_model=AnswerResponseDTO,
        summary="Pregunta sobre productos y procedimientos",
        description="Responde con la documentación del banco y cita sus fuentes. Los estados de "
        "negocio (`answered`, `no_information`, `out_of_scope`, `degraded`) son HTTP 200.",
        responses={
            422: {"model": ErrorResponseDTO, "description": "Petición inválida."},
            500: {"model": ErrorResponseDTO, "description": "Error no previsto."},
        },
    )
    async def ask(body: QuestionRequestDTO) -> AnswerResponseDTO:
        result = await answer_question.execute(QuestionRequest(body.customer_id, body.question))
        return AnswerResponseDTO(
            answer=result.answer.text,
            status=result.answer.status.value,
            sources=[
                SourceDTO(
                    document_id=s.document_id, document_title=s.document_title, section=s.section
                )
                for s in result.answer.sources
            ],
            trace_id=telemetry.current_trace_id(),
        )

    @app.get("/health", response_model=HealthDTO, summary="Estado del servicio")
    async def health() -> HealthDTO:
        return HealthDTO(status="ok")

    app.include_router(router)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        details: dict[str, ErrorDetailDTO] = {}
        for item in error.errors():
            field = _field_of(tuple(item["loc"]))
            message = _MESSAGES.get(item["type"], "valor inválido")
            details.setdefault(field, ErrorDetailDTO(field=field, message=message))
        return _error(
            422,
            "validation_error",
            "La petición no es válida.",
            telemetry.current_trace_id(),
            list(details.values()),
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
        if error.status_code == 400:  # cuerpo ilegible (p. ej. bytes que no son UTF-8)
            return _error(
                422,
                "validation_error",
                "La petición no es válida.",
                telemetry.current_trace_id(),
                [ErrorDetailDTO(field="body", message=_MESSAGES["json_invalid"])],
            )
        code = "not_found" if error.status_code == 404 else "http_error"
        message = "Recurso no encontrado." if error.status_code == 404 else "Petición no admitida."
        return _error(error.status_code, code, message, telemetry.current_trace_id(), None)

    @app.exception_handler(Exception)
    async def on_unexpected_error(_: Request, __: Exception) -> JSONResponse:
        return _error(
            500,
            "internal_error",
            "Error interno del servicio.",
            telemetry.current_trace_id(),
            None,
        )

    return app
