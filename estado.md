# Bank Agent Platform — estado del proyecto

Revisión: 2026-12-07 ([registro](../../../work-logs/2026-12/20261207T233728Z-claude-8b91dba9-9a33-40af-b059-6b7d65116707.md))

## Situación actual
Producto en Software Factory (`bank-agent-platform`, `product-delivery` v13, sin UI ni diseño). Repositorio público `luisgermr/bank-agent-platform`. Objetivo de Luis: proyecto de portafolio para vacantes de AI Software Engineer (sector financiero) y aprender RAG/top-k para la mentoría.

## Decisiones vigentes
- Idea (2026-11-17) y PRD aprobados por Luis; PRD v0.2 (2026-12-07): DEC-02 con C1 = RAG de productos y procedimientos (F3) → C2 consulta de movimientos/saldo → C3 reclamo → C4 resiliencia → C5 gRPC, SDK y cliente C#. DEC-01 OpenAI con clave en entorno; DEC-03 Logfire; DEC-04 Pydantic Evals.
- Requisitos v0.1 (`docs/requirements.md`, REQ-RAG-001..006, REQ-PLT-001..005, NFR-001..003, RST-001) aprobados por Luis el 2026-12-07.
- Contrato HU-001 v0.3 aprobado por Luis el 2026-12-07 con DP-01 modelo chat «mini» vigente + `text-embedding-3-small`; DP-02 0,01 USD por petición; DP-03 sin contenido en Logfire por defecto; DP-04 «Banco Ejemplo» y S/; DP-05 umbral openai 0,30 hasta EVAL-5.
- Arquitectura v0.1 (`docs/architecture.md`, ADR-01..14) y `docs/standards/app.md` escritas en el nodo `solution` (el flujo v13 no tiene aprobación de Luis ahí).

## Entregable y fase
HU-001 «Preguntas sobre productos con RAG, por REST», run `9cd6d232-0ea2-4888-9d8a-28e016188f59`, nodo `implementation` (conducción detenida). Runs anteriores: `0a3937d4` (vencido, flujo v10) y `a0d0fae6` (bloqueado por 3 intentos de contract_review).
- T-APP-1..12 implementadas y marcadas X en `tasks.md`. `node scripts/factory-target.js verify` → EXIT 0 (2026-12-07, ejecutado por el Lead): 206 pruebas, cobertura 98,2 %, evaluación F3 fake 12/12, umbral calibrado 0,32. `integration_check` EXIT 0 según el dev (no repetido por el Lead).
- T-APP-13 incompleta: la factory no permite escribir `docs/operation.md` en `implementation`. Borrador en `work-logs/2026-12/hu001-bank-anexos/operation.md` de Personal (con el informe de implementación) — el dev reporta OPS-1 comprobado con él en copia limpia.
- `build` falla en `pip-audit` (5 vulnerabilidades): el tope `openai<2` de los estándares fija `pydantic-ai-slim` 1.30.1, que exige `opentelemetry<1.44` (añadido en `pyproject.toml`).

## Decisiones pendientes de Luis
1. T-APP-13 / `docs/operation.md`: cómo encajar ese artefacto (rechazar implementación hacia el contrato para que el plan lo saque de T-APP-13 y lo trate en otro nodo, o ajustar la factory para permitirlo en implementation).
2. `build`/pip-audit: `/architecture-change` para permitir `openai` 2.x (y versiones sin vulnerabilidades), o aceptar el fallo temporalmente.
Además a confirmar: modelo de chat por defecto `gpt-4o-mini` elegido por el dev como «mini vigente» (DP-01).

## Próximo paso
Resolver las dos decisiones; luego registrar `implementation`, `factory step` de `verify` y `review` (incluye EVAL-5 y TRC-6 manuales de Luis con sus claves). `/factory-run bank-agent-platform HU-001`.

## Límites
Sin commit de esta historia (PRD v0.2, requisitos, arquitectura, contrato y código en el árbol de trabajo); commits `50797a5`, `30997f8` sin push. Nada probado contra OpenAI ni Logfire reales. `.claude/` sin seguimiento. Luis necesitará claves de OpenAI y Logfire en su entorno; nunca en el repo. `uv` 0.13.13 instalado con winget el 2026-12-07.
