"""PydanticAIAnswerGenerator: puerto `AnswerGenerator` con Pydantic AI y salida estructurada."""

from collections.abc import Sequence
from pathlib import Path

import httpx
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent
from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.settings import ModelSettings

from bank_agent.application.ports import GeneratedAnswer, ModelProviderError
from bank_agent.domain.models import RetrievedChunk, TokenUsage

PROMPTS_DIR = Path(__file__).parent / "prompts"


class AnswerOutput(BaseModel):
    """Salida estructurada que el modelo debe cumplir."""

    has_answer: bool = Field(description="true si los fragmentos permiten responder")
    answer: str = Field(description="respuesta en español")
    cited_chunk_ids: list[str] = Field(description="id de los fragmentos usados")


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()


def render_user_prompt(question: str, chunks: Sequence[RetrievedChunk]) -> str:
    context = "\n".join(
        f"[{item.chunk.chunk_id}] {item.chunk.document_title} > {item.chunk.section}\n"
        f"{item.chunk.text}\n"
        for item in chunks
    )
    return load_prompt("answer_user.md").format(context=context, question=question)


class PydanticAIAnswerGenerator:
    """El cliente se crea en `bootstrap` con `max_retries=0`; el agente tampoco reintenta."""

    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self._model = model
        self._agent = Agent(
            OpenAIChatModel(model, provider=OpenAIProvider(openai_client=client)),
            output_type=AnswerOutput,
            instructions=load_prompt("answer_system.md"),
            retries=0,
        )

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_id(self) -> str:
        return self._model

    async def generate(
        self,
        question: str,
        chunks: Sequence[RetrievedChunk],
        max_output_tokens: int,
        *,
        timeout_s: float | None = None,
    ) -> GeneratedAnswer:
        settings = ModelSettings(max_tokens=max_output_tokens, temperature=0.0)
        if timeout_s is not None:
            settings["timeout"] = timeout_s
        try:
            result = await self._agent.run(
                render_user_prompt(question, chunks), model_settings=settings
            )
        except (AgentRunError, OpenAIError, httpx.HTTPError, ValidationError) as error:
            raise ModelProviderError(
                f"fallo del proveedor de generación: {type(error).__name__}"
            ) from None
        usage = result.usage
        output = result.output
        return GeneratedAnswer(
            text=output.answer,
            has_answer=output.has_answer,
            cited_chunk_ids=tuple(output.cited_chunk_ids),
            usage=TokenUsage(usage.input_tokens, usage.output_tokens),
            model_id=self._model,
        )
