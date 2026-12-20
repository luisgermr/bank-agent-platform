# Informe de implementación — HU-001 T-APP-14 y T-APP-13 (bank-agent-platform--dev-app), 2026-12-20

T-APP-1..12 implementadas antes (informe previo del 2026-12-07, abajo). Esta pasada: T-APP-14 y T-APP-13. Sin editar tasks.md, contrato ni scripts/factory-target.js.

## T-APP-14 (REPO-5)
- pyproject.toml: pydantic-ai-slim[openai]>=1.107.7,<2; pydantic-evals>=1.107.7,<2; openai>=2.29,<3; constraint-dependencies opentelemetry-api/sdk >=1.45.2 con comentario de motivo; eliminado el filterwarnings «Deprecated since version 1.39.0» (ya no coincide con ningún aviso; suite completa sin él).
- uv.lock regenerado (uv lock; uv lock --upgrade-package langsmith).
- openai_generator.py: output_retries=0 → retries=0 (output_retries hereda de retries); LIM-5 pasa.
- tests/repo/test_dependencies.py (3 pruebas: rangos de la tabla, suelos OTel sin tope, comentario de motivo leyendo el texto).
- `uv run pytest tests/repo/test_dependencies.py` EXIT 0 (3 passed); `node scripts/factory-target.js build` EXIT 0, pip-audit «No known vulnerabilities found» sin --ignore-vuln; `node scripts/factory-target.js verify` EXIT 0: 209 passed, cobertura 98,20 %, ruff OK, F3 acierto_en_k=12/12 margen=0.264899 umbral_calibrado=0.32.
- Fallos intermedios corregidos: build falló primero por orjson (langsmith 0.16.9 en el lock) → --upgrade-package langsmith (0.18.0) + uv sync; un E501 en la prueba nueva.
- Paquetes nuevos del lock vs tabla del contrato (DP-06): meteorjson 3.13.0, tiktoken 0.14.0, regex 2026.12.19 coinciden; opentelemetry-exporter-http-transport y opentelemetry-exporter-otlp-common en 0.66b3 (tabla: 0.67b2). Ningún paquete fuera de la tabla. Salen orjson, griffe, griffecli. Otros: pydantic-ai-slim/evals/graph 1.107.12, openai 2.54.0, opentelemetry-* 1.45.3, genai-prices 0.3.0 → 0.0.73 (resuelto por uv).
- Avisos nuevos no tratados: PydanticAIDeprecationWarning result.usage() (openai_generator.py:81); PydanticEvalsDeprecationWarning Dataset sin name (evals/f3.py:101).

## T-APP-13 (OPS-1)
- README.md: «Guía de operación» (requisitos y arranque con fake, estados y errores, proveedor, k, umbral y límites, traza, códigos de salida, targets, problemas frecuentes); contrastada con settings.py, .env.example, answer_question.py y factory-target.js. docs/operation.md sin tocar.
- Copia limpia (sin .venv, var, dist, .git) siguiendo el README con fake: uv sync EXIT 0; index EXIT 0 (añadidos=12, fragmentos=37); segundo index sin_cambios=12; GET /health ok; POST /v1/questions → answered, «S/ 8,00», fuente comisiones › Cuenta Sueldo, trace_id 32 hex. Servidor detenido, copia borrada.

## Sin comprobar
integration_check; README con openai/Logfire (sin claves); variantes PowerShell y -d @pregunta.json; sin commits.

---

# Informe previo (2026-12-07): T-APP-1..12

# Informe de implementación — HU-001 (run 9cd6d232, nodo implementation)

Repo: `bank-agent-platform` (copia principal, sin worktree). Sin commits. Todo lo de abajo fue ejecutado por mí salvo lo marcado como "sin comprobar".

## Resumen

- T-APP-1..T-APP-12 hechas, cada una con su comprobación ejecutada y en verde.
- T-APP-13 **parcial**: `README.md` hecho; `docs/operation.md` **bloqueado por la factory** ("El nodo implementation no permite escribir artifact:operation"). (Resuelto en la pasada del 2026-12-20: la guía va en README.md, DP-07.)md`). OPS-1 lo comprobé en una copia limpia con ese borrador.
- Estado final: `node scripts/factory-target.js verify` → exit 0 (206 pruebas, cobertura 98,2 %, `lint-imports` 4/4 contratos, ruff, mypy estricto, detect-secrets, evaluación F3 12/12) y `integration_check` → exit 0 contra el proceso real.
- `build` falla en `pip-audit` (ver Riesgos 1): no es parte de `verify`.

## Por tarea

| Tarea | Archivos principales | Comprobación y resultado |
|---|---|---|
| T-APP-1 | `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore` (+`var/`), `.secrets.baseline`, `src/bank_agent/__init__.py`, `tests/repo/test_gitignore.py` | `uv run pytest tests/repo` → 2 passed (REPO-1). |
| T-APP-2 | `src/bank_agent/domain/{models,text,scope,retrieval,limits,cost,messages}.py`, `application/ports.py`, `tests/unit/domain/` | `uv run pytest tests/unit/domain --cov=bank_agent.domain` → 45 passed, cobertura 100 % (umbral 95 %). |
| T-APP-3 | `data/kb/*.md` (12 documentos), `adapters/outbound/knowledge_base/markdown_source.py`, `tests/fixtures/kb/{a,b,c}.md`, `tests/fixtures/kb_allowed_names.txt`, `tests/integration/test_knowledge_base.py` | `pytest tests/integration/test_knowledge_base.py` → 15 passed (KB-1..6). |
| T-APP-4 | `application/index_knowledge_base.py`, `markdown_chunker.py`, `models/fake.py` (`HashingEmbedder`), `vectorstore/{sqlite_index,memory_index,scoring}.py`, `tests/integration/test_indexing.py` | `pytest tests/integration/test_indexing.py` → 11 passed (IDX-2..6, 8, 9 + equivalencia memoria/SQLite + base vacía). |
| T-APP-5 | `bootstrap/{settings,container,prices,entrypoint}.py`, `adapters/inbound/cli/main.py`, `application/errors.py`, `config/model_prices.toml`, `.env.example`, `tests/integration/test_cli_index.py`, `tests/unit/bootstrap/test_settings.py` | `pytest tests/integration/test_cli_index.py tests/unit/bootstrap` → 39 passed (IDX-1, IDX-7, CFG-3, 4, 7, 8). Además `uv run bank-agent index` real: `añadidos=12 ... fragmentos=37`, exit 0; con `BAP_RAG_TOP_K=0` exit 2 nombrando la variable. |
| T-APP-6 | `application/answer_question.py`, `models/fake.py` (`FakeAnswerGenerator`, 6 modos), `adapters/outbound/clock.py`, `tests/unit/application/{doubles,test_answer_question,test_index_knowledge_base}.py` | `pytest tests/unit/application --cov=bank_agent.application` → 25 passed, cobertura 99 % (umbral 90 %). RAG-1..4, 8, 9, 10, 12, SCP-1, 2, LIM-1..4. LIM-1 con tiempo real < 1,5 s. |
| T-APP-7 | `adapters/outbound/telemetry/otel.py`, `bootstrap/telemetry_setup.py`, `tests/integration/test_telemetry.py` | `pytest tests/integration/test_telemetry.py` → 6 passed con `InMemorySpanExporter` y sockets limitados a 127.0.0.1 (TRC-1, 3, 5 + base de TRC-2). |
| T-APP-8 | `models/openai_embedder.py`, `models/openai_generator.py` (`PydanticAIAnswerGenerator`), `models/prompts/{answer_system,answer_user}.md`, `tests/unit/adapters/test_openai_models.py` | `pytest tests/unit/adapters/test_openai_models.py` → 12 passed con `httpx.MockTransport` (LIM-5..8). La petición renderizada con 20 fragmentos vacíos mide 1 649 caracteres de cuerpo JSON (tope 2 000). LIM-8: tramos de Pydantic AI exportados y sin la pregunta ni la respuesta. |
| T-APP-9 | `evals/f3.py`, `evals/f3_cases.yaml`, `bootstrap/container.py` (cableado `openai` y `build_*`), `tests/integration/test_evals_f3.py` (no estaba en `Produce`, cubre EVAL-1..4) | `uv run python -m evals.f3 --provider fake` → exit 0: acierto en k 12/12, `s_pos`=0,455016, `s_neg`=0,190117, margen 0,264899, `umbral_calibrado`=0,32. Con `BAP_RAG_MIN_SCORE=0.33` → exit 1; `--provider openai` sin clave → exit 2 nombrando `OPENAI_API_KEY`; JSON idéntico byte a byte en 3 ejecuciones. |
| T-APP-10 | `tests/integration/test_rag_quality.py` | 19 passed con el umbral por defecto (0,32) (RAG-6, 7, 11 ×12 casos, SCP-3, 4, 5). |
| T-APP-11 | `adapters/inbound/http/{app,schemas}.py`, `bootstrap/server.py`, `tests/integration/test_http_api.py` | `pytest tests/integration/test_http_api.py` → 26 passed (API-1..11, TRC-2, TRC-4 con y sin captura, CFG-1, 2, 5, 6). Comprobé que sin el `request_attributes_mapper` que devuelve `None` el test TRC-4 falla (logfire exporta `fastapi.arguments.*` con la pregunta). |
| T-APP-12 | `scripts/factory-target.js` | `node scripts/factory-target.js foo` → exit 2 listando los tres targets (REPO-4). `verify` dos veces (la segunda con `UV_OFFLINE=1`) → exit 0 ambas y `var/evals/f3-fake.json` con el mismo sha256 (REPO-2, en la copia de trabajo, no en un clon limpio). `integration_check` → exit 0: indexa en tmp, arranca en 18000+slot, API-1, RAG-6, SCP-1, API-2, API-10 y CFG-1 contra el proceso real, lo detiene (puerto liberado) (REPO-3). |
| T-APP-13 | `README.md` (Estado + inicio rápido). `docs/operation.md`: **no escrito** (bloqueado). | OPS-1: en una copia limpia (sin `.venv`, `var`, `.git`) con el borrador de operation.md: `uv sync`, `uv run bank-agent index`, `serve` en 8123, `curl` → `answered`, «8,00», fuente `comisiones` › `Cuenta Sueldo`, traza en consola con los tramos. |

## Decisiones y desviaciones (para el Lead)

1. **Entry point en `bootstrap`**: `bank-agent = bank_agent.bootstrap.entrypoint:main`. La regla de capas prohíbe que `adapters.inbound.cli` importe `bootstrap`; la CLI (`adapters/inbound/cli/main.py`) recibe sus dependencias inyectadas.
2. **`operation.md` bloqueado** (ver arriba). El README ya remite a `docs/operation.md`.
3. **Dependencias**: se añadió `[tool.uv] constraint-dependencies = ["opentelemetry-api<1.44", "opentelemetry-sdk<1.44"]` porque `openai<2` (estándares) limita `pydantic-ai-slim` a 1.30.1, que importa `opentelemetry._events` (eliminado en api 1.44). Además `pytest-cov` en dev (ya prevista en el contrato). `pyyaml` llega con `pydantic-evals` (no se declara) y mypy lo ignora por override en vez de añadir `types-pyyaml`.
4. **Calibración de `fake`**: la primera versión de la base daba top-1 incorrecto en 3 preguntas (API-1, SCP-5, caso 1). Reescribí texto de `data/kb` (comisiones › Cuenta Sueldo y bloqueo-tarjeta › Pasos para bloquear) con más vocabulario de la sección; **no toqué preguntas ni casos**. Resultado final: 12/12 en top-1, margen 0,26; umbral por defecto de `fake` = 0,32 en `settings.py` y `.env.example`.
5. **Modelo de chat por defecto** `gpt-4o-mini` (DP-01 "mini vigente"): es una elección mía, no verificada contra OpenAI. Precios 0,15/0,60 y `text-embedding-3-small` 0,02 USD/M en `config/model_prices.toml` (fecha de revisión 2026-12-07; ficticios para `fake`). Luis debe confirmarlos antes de EVAL-5.
6. **Fragmentación**: `MarkdownDocumentSource` ya divide por `##`/`###`; el chunker usa solo `RecursiveCharacterTextSplitter` (1000/150), no `MarkdownHeaderTextSplitter` (redundante).
7. **IDX-3**: `chunk_id = sha256(documento|sección|ordinal)` es estable, así que una sección editada conserva su `chunk_id` y cambia el texto/vector; el test comprueba que el texto anterior ya no está.
8. **KB-5**: interpreté "primera palabra de la línea" quitando antes los marcadores `#`, `-`, `*`, `1.`. Lista blanca: Banco, Ejemplo, Sueldo, Ahorros, Oro, S.
9. **pytest-socket**: `addopts = --allow-hosts=127.0.0.1,::1` (bloquea todo destino externo, pero permite el bucle de asyncio de Windows y las pruebas por localhost) en vez de `--disable-socket`.
10. **detect-secrets en `verify`**: el script excluye de `git ls-files` `uv.lock`, `.secrets.baseline` y `.claude/` (hashes hexadecimales de sellado de agentes de la factory dan falsos positivos al estar versionados). Dos falsos positivos propios con `# pragma: allowlist secret` (ejemplo de `trace_id` en `schemas.py`; `api_key` de prueba).
11. **HTTP**: 400 de FastAPI (cuerpo con bytes no UTF-8) se mapea a 422 `validation_error` con campo `body`; otros `HTTPException` (p. ej. 405) usan el código `http_error`, fuera de los tres de los estándares. El tramo de servidor se instrumenta con `logfire.instrument_fastapi(... request_attributes_mapper → None)` para no exportar la pregunta ni `customer_id`.
12. **Archivos fuera de `Produce`** (necesarios): `application/errors.py`, `vectorstore/scoring.py`, `bootstrap/{prices,entrypoint,server}.py`, `tests/integration/test_evals_f3.py`, `tests/unit/application/doubles.py` (FakeClock, RecordingTelemetry, etc.), `tests/unit/application/test_index_knowledge_base.py`, `.gitignore` (solo `var/`), y la ampliación de `container.py` en T-APP-9 para el cableado de `openai`.
13. Logs de `bank_agent` se correlacionan con `logfire.LogfireLoggingHandler`; `WARNING` por respuesta degradada sin contenido ni `customer_id`.

## Riesgos y lo que no pude comprobar

1. **`build` falla** en `pip-audit` (5 vulnerabilidades): `opentelemetry-api` 1.43.0 (arreglos en ≥1.45.2) por mi tope, y `pydantic-ai-slim` 1.30.1 (arreglos en ≥1.107.6) por el tope `openai<2` de los estándares. Se resuelve con un `architecture-change` que permita `openai` 2.x (y quitar el tope de OTel); no lo hice por no tocar los estándares. `uv lock --check` y `uv build` sí pasan. `pip-audit` además no puede auditar el propio paquete (aviso informativo).
2. Sin comprobar (manuales de Luis): EVAL-5 y TRC-6. Nada contra OpenAI real: el comportamiento con `openai` está probado solo con transporte HTTP simulado (la forma real de la respuesta con tool-calling no se ha visto en producción).
3. REPO-2 se comprobó en la copia de trabajo (con `UV_OFFLINE=1`), no en un clon limpio; el nodo `verify` debe repetirlo. En un clon recién commiteado `git ls-files` incluirá todos los archivos nuevos: ya pasé el hook sobre tracked+untracked (107 archivos) con exit 0.
4. Mensaje de `bank-agent index` con fallo de proveedor y los logs `INFO` de la CLI no tienen prueba propia más allá de IDX-8 a nivel de caso de uso.
5. La suite tarda ~38 s en `verify` (mayor parte: arranque de logfire/pydantic-ai); sin impacto funcional.
6. Windows: `curl` desde Git Bash no envía UTF-8; el borrador de operation.md usa el ejemplo sin tildes y explica cómo enviar con tildes.
