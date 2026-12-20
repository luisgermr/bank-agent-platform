# Bank Agent Platform — estado del proyecto

Revisión: 2026-12-20 ([registro](../../../work-logs/2026-12/20261220T200348Z-claude-a726b682-7cc7-4c40-b43d-a3e54a8a86a2.md))

## Situación actual
Producto en Software Factory (`bank-agent-platform`, `product-delivery` v13, sin UI ni diseño). Repositorio público `luisgermr/bank-agent-platform`. Objetivo de Luis: proyecto de portafolio para vacantes de AI Software Engineer (sector financiero) y aprender RAG/top-k para la mentoría.

C1 (HU-001, RAG de productos y procedimientos por REST) cerrada el 2026-12-20, run `9cd6d232`: contrato v0.4, review PASS en la ronda 2 (74/76 escenarios; EVAL-5 y TRC-6 manuales con claves de Luis), `verify` (215 pruebas, cobertura 98,2 %, F3 fake 12/12), `integration_check` y `build` (pip-audit sin vulnerabilidades) en verde.

## Decisiones vigentes
- Idea (2026-11-17), PRD v0.2 y requisitos v0.1 aprobados por Luis (2026-12-07). DEC-01 OpenAI con clave en entorno; DEC-03 Logfire; DEC-04 Pydantic Evals; DEC-02 orden C1 RAG → C2 movimientos/saldo → C3 reclamo → C4 resiliencia → C5 gRPC, SDK y cliente C#.
- Arquitectura y estándares v0.2 aprobados por Luis el 2026-12-20 (ARQ-001, ADR-15): pydantic-ai-slim ≥ 1.107.7, < 2; openai ≥ 2.29, < 3; OpenTelemetry ≥ 1.45.2 sin tope; pip-audit sin exclusiones; paquetes transitivos nuevos con su atestación.
- Contrato HU-001 v0.4 aprobado por Luis el 2026-12-20: DP-01..05 (2026-12-07), DP-06 (acepta tiktoken, regex y dos exportadores OTel sin atestación), DP-07 (`modifica NFR-003`: la guía de operación va en `README.md`; `docs/operation.md` se deriva en product-release).

## Pendiente
- Manual de Luis con sus claves: EVAL-5 (`uv run python -m evals.f3 --provider openai`, calibrar el umbral de openai) y TRC-6 (trazas en Logfire). Nunca en el repo.
- Revisar la asunción leve del Lead: exportadores OTel en 0.66b3 frente a 0.67b2 de la tabla de DP-06.
- PRD §11 (línea 127) aún dice `docs/operation.md`: actualizar con el criterio de DP-07 (Lead, fuera de la historia).
- Menores de la revisión fuera de HU-001: frases de la base que copian preguntas de la evaluación (lo decide Luis), código `http_error` fuera de los estándares, `scripts/factory-target.js` como CommonJS bajo un padre ESM, mensajes `too_short`/`too_long`, colisión de `###` duplicadas.

## Próximo paso
C2 (consulta de movimientos/saldo) como HU-002, cuando Luis lo decida.

## Límites
Nada probado contra OpenAI ni Logfire reales. `.claude/` excluido localmente (`.git/info/exclude`), sin versionar.
