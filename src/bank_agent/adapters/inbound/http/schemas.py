"""Modelos DTO de la API REST v1 (el OpenAPI se genera de aquí)."""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

CustomerId = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$"),
]


def _strip_like_domain(value: object) -> object:
    """Mismo recorte que el dominio (`str.strip()` de Python, que incluye \x1c-\x1f)."""
    return value.strip() if isinstance(value, str) else value


Question = Annotated[
    str,
    BeforeValidator(_strip_like_domain),
    StringConstraints(min_length=1, max_length=1000),
]


class QuestionRequestDTO(BaseModel):
    """Pregunta de un cliente sobre productos y procedimientos del banco."""

    model_config = ConfigDict(extra="forbid")

    customer_id: CustomerId = Field(
        description="Identidad del cliente que envía el canal (el servicio no la verifica).",
        examples=["cli-001"],
    )
    question: Question = Field(
        description="Pregunta en lenguaje natural, de 1 a 1000 caracteres sin contar los "
        "espacios en los extremos.",
        examples=["¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"],
    )


class SourceDTO(BaseModel):
    """Fuente documental que respalda la respuesta."""

    document_id: str = Field(description="Identificador del documento.", examples=["comisiones"])
    document_title: str = Field(description="Título del documento.", examples=["Comisiones"])
    section: str = Field(description="Sección citada.", examples=["Cuenta Sueldo"])


class AnswerResponseDTO(BaseModel):
    """Respuesta del agente."""

    answer: str = Field(
        description="Respuesta, o mensaje fijo según `status`.",
        examples=["Mantenimiento mensual: S/ 8,00."],
    )
    status: Literal["answered", "no_information", "out_of_scope", "degraded"] = Field(
        description="Resultado de negocio de la consulta.",
        examples=["answered"],
    )
    sources: list[SourceDTO] = Field(
        description="Fuentes citadas (únicas por documento y sección, por puntuación "
        "descendente); vacía salvo con `answered`.",
    )
    trace_id: str = Field(
        description="Identificador de la traza OpenTelemetry de la petición (32 hex).",
        pattern=r"^[0-9a-f]{32}$",
        examples=["0af7651916cd43dd8448eb211c80319c"],  # pragma: allowlist secret
    )


class ErrorDetailDTO(BaseModel):
    """Defecto de un campo."""

    field: str = Field(description="Campo inválido.", examples=["question"])
    message: str = Field(
        description="Explicación en español.", examples=["el campo es obligatorio"]
    )


class ErrorBodyDTO(BaseModel):
    """Contenido del error."""

    code: Literal["validation_error", "not_found", "internal_error", "http_error"] = Field(
        description="Código de error.", examples=["validation_error"]
    )
    message: str = Field(description="Mensaje en español.", examples=["La petición no es válida."])
    details: list[ErrorDetailDTO] = Field(default_factory=list, description="Un detalle por campo.")
    trace_id: str = Field(description="Traza de la petición (32 hex).", examples=["0" * 32])


class ErrorResponseDTO(BaseModel):
    """Forma común de los errores HTTP."""

    error: ErrorBodyDTO


class HealthDTO(BaseModel):
    """Estado del servicio."""

    status: Literal["ok"] = Field(
        description="Siempre `ok` si el servicio responde.", examples=["ok"]
    )
