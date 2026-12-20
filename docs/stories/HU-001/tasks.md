# Tareas — HU-001 Preguntas sobre productos y procedimientos con RAG, por REST

Contrato: `docs/stories/HU-001/contract.md` v0.4, pendiente de aprobación (rehecho porque ARQ-001 venció el contrato: dependencias de ADR-15 y guía de operación en `README.md`). Autor del plan: arquitecto (bank-agent-platform--architect).

Repos de la historia: app

Escenarios fuera de tareas: EVAL-5 → review: corrida manual de Luis contra OpenAI con su clave y a su coste; TRC-6 → review: comprobación manual de la traza en Logfire con el token de Luis

Prerrequisito de entorno, fuera del plan: el Lead instala `uv` antes de `implementation`.

## Repo app

| ID | Repo | Agente | Produce | Escenarios | Comprobación | Depende de | Estado |
|---|---|---|---|---|---|---|---|
| T-APP-1 | app | dev-app | pyproject.toml, uv.lock, .python-version, .gitignore, .secrets.baseline, src/bank_agent/__init__.py, tests/repo/test_gitignore.py | REPO-1 | `uv run pytest tests/repo` pasa | — | X |
| T-APP-2 | app | dev-app | src/bank_agent/domain/, src/bank_agent/application/ports.py, tests/unit/domain/ | RAG-5 | `uv run pytest tests/unit/domain` pasa con cobertura ≥ 95 % de `bank_agent.domain` | T-APP-1 | X |
| T-APP-3 | app | dev-app | data/kb/, src/bank_agent/adapters/outbound/knowledge_base/markdown_source.py, tests/fixtures/kb/, tests/fixtures/kb_allowed_names.txt, tests/integration/test_knowledge_base.py | KB-1, KB-2, KB-3, KB-4, KB-5, KB-6 | `uv run pytest tests/integration/test_knowledge_base.py` pasa | T-APP-2 | X |
| T-APP-4 | app | dev-app | src/bank_agent/application/index_knowledge_base.py, src/bank_agent/adapters/outbound/knowledge_base/markdown_chunker.py, src/bank_agent/adapters/outbound/models/fake.py, src/bank_agent/adapters/outbound/vectorstore/, tests/integration/test_indexing.py | IDX-2, IDX-3, IDX-4, IDX-5, IDX-6, IDX-8, IDX-9 | `uv run pytest tests/integration/test_indexing.py` pasa | T-APP-3 | X |
| T-APP-5 | app | dev-app | src/bank_agent/bootstrap/, src/bank_agent/adapters/inbound/cli/, config/model_prices.toml, .env.example, tests/integration/test_cli_index.py, tests/unit/bootstrap/ | IDX-1, IDX-7, CFG-3, CFG-4, CFG-7, CFG-8 | `uv run pytest tests/integration/test_cli_index.py tests/unit/bootstrap` pasa | T-APP-4 | X |
| T-APP-6 | app | dev-app | src/bank_agent/application/answer_question.py, src/bank_agent/adapters/outbound/models/fake.py, src/bank_agent/adapters/outbound/clock.py, tests/unit/application/ | RAG-1, RAG-2, RAG-3, RAG-4, RAG-8, RAG-9, RAG-10, RAG-12, SCP-1, SCP-2, LIM-1, LIM-2, LIM-3, LIM-4 | `uv run pytest tests/unit/application` pasa con cobertura ≥ 90 % de `bank_agent.application` | T-APP-5 | X |
| T-APP-7 | app | dev-app | src/bank_agent/adapters/outbound/telemetry/otel.py, src/bank_agent/bootstrap/telemetry_setup.py, tests/integration/test_telemetry.py | TRC-1, TRC-3, TRC-5 | `uv run pytest tests/integration/test_telemetry.py` pasa con `InMemorySpanExporter` y sockets bloqueados | T-APP-6 | X |
| T-APP-8 | app | dev-app | src/bank_agent/adapters/outbound/models/openai_generator.py, src/bank_agent/adapters/outbound/models/openai_embedder.py, src/bank_agent/adapters/outbound/models/prompts/, tests/unit/adapters/test_openai_models.py | LIM-5, LIM-6, LIM-7, LIM-8 | `uv run pytest tests/unit/adapters/test_openai_models.py` pasa sin red con transporte HTTP simulado | T-APP-6, T-APP-7 | X |
| T-APP-9 | app | dev-app | evals/f3.py, evals/f3_cases.yaml | EVAL-1, EVAL-2, EVAL-3, EVAL-4 | `uv run python -m evals.f3 --provider fake` termina con 0 | T-APP-7, T-APP-8 | X |
| T-APP-10 | app | dev-app | tests/integration/test_rag_quality.py | RAG-6, RAG-7, RAG-11, SCP-3, SCP-4, SCP-5 | `uv run pytest tests/integration/test_rag_quality.py` pasa con el umbral por defecto | T-APP-9 | X |
| T-APP-11 | app | dev-app | src/bank_agent/adapters/inbound/http/, tests/integration/test_http_api.py | API-1, API-2, API-3, API-4, API-5, API-6, API-7, API-8, API-9, API-10, API-11, TRC-2, TRC-4, CFG-1, CFG-2, CFG-5, CFG-6 | `uv run pytest tests/integration/test_http_api.py` pasa | T-APP-10 | X |
| T-APP-12 | app | dev-app | scripts/factory-target.js | REPO-2, REPO-3, REPO-4 | `node scripts/factory-target.js verify` termina con 0 sin red | T-APP-11 | X |
| T-APP-14 | app | dev-app | pyproject.toml, uv.lock, src/bank_agent/adapters/outbound/models/openai_generator.py, tests/repo/test_dependencies.py | REPO-5 | `uv run pytest tests/repo/test_dependencies.py` pasa, `node scripts/factory-target.js build` termina con 0 (`pip-audit` sin `--ignore-vuln`: «No known vulnerabilities found») y `node scripts/factory-target.js verify` termina con 0 sin red | T-APP-12 | X |
| T-APP-13 | app | dev-app | README.md | OPS-1 | Seguir `README.md` en una copia limpia con `fake` devuelve una respuesta `answered` con fuentes | T-APP-12, T-APP-14 | X |

Notas del plan:

- T-APP-1 deja configurados en `pyproject.toml` ruff (con reglas `S`), mypy estricto, los contratos de import-linter de la arquitectura y pytest con `pytest-socket`; `verify` los ejecuta desde T-APP-12.
- T-APP-4 crea `HashingEmbedder` en `models/fake.py` y T-APP-6 añade ahí `FakeAnswerGenerator` y sus modos: por eso van en serie.
- T-APP-8 incluye una prueba de que la petición renderizada del generador de OpenAI con 20 fragmentos de título, sección y texto vacíos y pregunta vacía (plantilla, separadores, `chunk_id` y esquema de salida) mide como mucho `PROMPT_OVERHEAD_CHARS`. LIM-8 exporta los tramos con la instrumentación de Pydantic AI de `bootstrap` activa.
- T-APP-7 prueba la telemetría del caso de uso. TRC-4 se cubre en T-APP-11 porque exige el tramo de servidor HTTP: una petición HTTP real a la app compuesta con `fake`, con todos los tramos exportados.
- T-APP-9 fija el umbral por defecto de `fake` en `bootstrap` y `.env.example` con `umbral_calibrado`. Si el margen queda por debajo de 0,02 o el acierto en k por debajo de 11/12, el agente se detiene y el run vuelve al contrato. No se reescriben las preguntas de los casos ni las de los escenarios para aprobar.
- T-APP-12 sustituye los targets provisionales por los de la arquitectura («Cómo se verifica»). REPO-2 y REPO-3 se comprueban en el nodo `verify` con dos ejecuciones de `verify` sin red y con `integration_check`.
- T-APP-14 añade `tests/repo/test_dependencies.py`, que lee `pyproject.toml` con `tomllib` y comprueba REPO-5 (rangos de la tabla Stack, suelos de OpenTelemetry sin tope). Actualiza dependencias según ADR-15: rangos de `pyproject.toml` de la tabla Stack de los estándares v0.2; en `[tool.uv] constraint-dependencies`, el tope `<1.44` de OpenTelemetry se sustituye por los suelos `>=1.45.2` con su comentario de motivo; regenera `uv.lock`; en el generador de OpenAI, `output_retries=0` pasa a `retries=0` (LIM-5 sigue probando que no hay reintentos); revisa el `filterwarnings` «Deprecated since version 1.39.0» de `pyproject.toml` y lo conserva solo si aún coincide con algún aviso, con su origen comentado. Antes de fijar el lock compara sus paquetes transitivos nuevos con la tabla del contrato: no lo fija hasta que Luis decida DP-06, y si aparece uno que no está en la tabla se detiene y el run vuelve al contrato. No añade `--ignore-vuln` ni toca `scripts/factory-target.js`.
- T-APP-13 lleva a `README.md` la guía de operación (indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, leer la traza), redactada según OPS-1. No escribe `docs/operation.md` (DP-07).
