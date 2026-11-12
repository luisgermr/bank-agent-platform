# Bank Agent Platform

Plataforma de referencia para llevar un agente de IA a producción: el agente de un banco ficticio, empaquetado como API (REST y gRPC) y SDK versionados, con la capa de modelos aislada del dominio (ports & adapters), resiliencia (retries, circuit breaker, fallback entre modelos, límites de ejecución y costo) y observabilidad con OpenTelemetry.

Estado: en definición. La idea, el PRD, los requisitos y la arquitectura se escriben en `docs/` antes del código.

Stack previsto: Python 3.12 · LangGraph · Pydantic AI · LangChain · FastAPI · gRPC · OpenTelemetry · Azure OpenAI / Anthropic · cliente C#.

Todos los datos son ficticios.
