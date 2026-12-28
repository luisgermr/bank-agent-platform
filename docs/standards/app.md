# Estándares técnicos — app

Estado: propuesta pendiente de aprobación de Luis (versión 0.3, HU-002); vigente hasta su aprobación la 0.2 (aprobada por Luis el 2026-12-20, ARQ-001) · Versión: 0.3 · Fecha: 2026-12-20

<!-- Dominio: servicio Python del repositorio app (dominio, aplicación, adaptadores, CLI y evaluaciones). La estructura, los puertos, los flujos y las decisiones están en docs/architecture.md; aquí solo las reglas para escribir el código. Se cambian con la arquitectura (architecture-change), con revisión y aprobación de Luis. -->

## Stack y versiones

Rangos en `pyproject.toml`; versiones exactas fijadas en `uv.lock` (versionado). Se usa la última estable dentro del rango al crear el lock.

| Pieza | Versión fijada | Dónde se fija |
|---|---|---|
| Python | 3.12.x (`requires-python = ">=3.12,<3.13"`) | `.python-version`, `pyproject.toml` |
| uv | ≥ 0.5 | `README.md` / `docs/operation.md` (requisito de entorno) |
| FastAPI + uvicorn | FastAPI ≥ 0.115, uvicorn ≥ 0.30 | `pyproject.toml`, `uv.lock` |
| Pydantic / pydantic-settings | ≥ 2.8 / ≥ 2.4 | `pyproject.toml`, `uv.lock` |
| Pydantic AI | `pydantic-ai-slim[openai]` ≥ 1.107.7, < 2 (primera 1.x sin vulnerabilidades conocidas; ADR-15) | `pyproject.toml`, `uv.lock` |
| Pydantic Evals | `pydantic-evals` ≥ 1.107.7, < 2, la misma versión exacta que Pydantic AI (cada versión fija `pydantic-ai-slim==` la suya) | `pyproject.toml` (grupo `dev`), `uv.lock` |
| OpenAI SDK | `openai` ≥ 2.29, < 3 (mínimo que exige el extra `openai` de Pydantic AI 1.107.x; 3.x cambia `httpx` por `httpx2`; declarado explícito porque `OpenAIEmbedder` lo importa) | `pyproject.toml`, `uv.lock` |
| LangChain | `langchain-text-splitters` ≥ 0.3 (solo esta pieza en C1 y C2) | `pyproject.toml`, `uv.lock` |
| Datos de cuentas | `csv`, `sqlite3`, `decimal`, `datetime` de la biblioteca estándar; ninguna dependencia nueva en C2 | — |
| numpy | ≥ 2.0 | `pyproject.toml`, `uv.lock` |
| Logfire / OpenTelemetry | `logfire[fastapi]` ≥ 3.0; `opentelemetry-api` y `opentelemetry-sdk` ≥ 1.45.2 y sin tope, como suelo de seguridad en `[tool.uv] constraint-dependencies` (el resto, según resuelva logfire) | `pyproject.toml`, `uv.lock` |
| Herramientas de desarrollo | ruff, mypy, pytest, pytest-asyncio, pytest-socket, httpx, import-linter, detect-secrets, pip-audit | `pyproject.toml` (grupo `dev`), `uv.lock` |

Añadir una dependencia de ejecución exige decirlo en el contrato de la historia; LangGraph y gRPC no entran hasta que una historia los necesite. Los topes y suelos de esta tabla solo cambian o se retiran con `architecture-change`. Un tope o suelo que no está en la tabla (p. ej. en `[tool.uv] constraint-dependencies`) lleva su motivo en un comentario junto a él.

## Convenciones de código

- Nombres: módulos y funciones en `snake_case`, clases en `PascalCase`, constantes en `MAYÚSCULAS`; código e identificadores en inglés; textos para el cliente, mensajes de error, documentación y base documental en español. Puertos con nombre de capacidad (`AnswerGenerator`), adaptadores con prefijo de tecnología (`SqliteVectorIndex`, `FakeAnswerGenerator`). Porque: se lee igual en todo el repo y el adaptador dice qué tecnología encapsula.
- Tipado: `mypy --strict` sin `# type: ignore` salvo con código de error y motivo en el mismo comentario; sin `Any` en `domain` ni `application`. Porque: el contrato entre capas son los tipos.
- Dominio y aplicación: solo biblioteca estándar; objetos de dominio como `@dataclass(frozen=True, slots=True)`; sin E/S, sin lectura de entorno, sin `print`. Porque: RST-001 y pruebas sin red.
- Puertos: `typing.Protocol` en `bank_agent/application/ports.py`; métodos de E/S `async`. Los adaptadores traducen sus excepciones a las del puerto (`ModelProviderError`, `IndexNotFoundError`, …); ninguna excepción de SDK cruza a `application`. Porque: la aplicación decide la degradación sin conocer el proveedor.
- Prohibido: leer `os.environ` fuera de `bootstrap`; instanciar adaptadores fuera de `bootstrap`; lógica de negocio en routers o comandos CLI (solo validan, llaman al caso de uso y mapean); `hash()` de Python para algo persistido o comparado (usar `hashlib`); aleatoriedad o reloj de pared en `domain`/`application` (usar el puerto `Clock`); reintentos implícitos de SDK (`max_retries=0`). Porque: determinismo (NFR-001) y comportamiento declarado (REQ-PLT-003).
- Prompts: en archivos de texto versionados junto al adaptador que los usa (`adapters/outbound/models/prompts/*.md`), en español, delimitando contexto y pregunta. Porque: se revisan en el diff como cualquier otro contrato.
- Mensajes fijos al cliente (`no_information`, `out_of_scope`, `needs_clarification`, `not_permitted`, `degraded`, «sin cuentas», «sin movimientos en el período», frase de período por defecto): constantes o plantillas sin importes en `bank_agent/domain/messages.py`. Porque: las pruebas y el contrato los comparan literalmente.
- Dinero y fechas: importes siempre `Decimal` (nunca `float`) dentro de `Money` con su `Currency`; en SQLite, enteros en unidades mínimas; en la API, cadena decimal con dos decimales junto a `currency`; en el texto, solo con el formateador del dominio. Fechas como `datetime.date`; la fecha de referencia llega de configuración o del repositorio, nunca de `date.today()`. Porque: cifras exactas (REQ-ACC-006) y determinismo (NFR-001).
- Identidad en el acceso a datos: todo método de `AccountRepository` recibe `customer_id` como primer parámetro y toda consulta SQL lo usa en su `WHERE` con parámetro enlazado (`?`), nunca interpolado; la aplicación lo toma solo de `QuestionRequest`. Ningún puerto de modelos recibe `customer_id` y ningún tipo devuelto por un modelo tiene campo de cliente. Porque: RN-01 y REQ-ACC-004 por construcción.
- Estructura de carpetas del repositorio (dónde va cada cosa nueva):

```text
pyproject.toml, uv.lock, .python-version, .env.example, .secrets.baseline
config/model_prices.toml          tabla de precios (USD por millón de tokens, con fecha de revisión)
data/kb/<document_id>.md          base documental ficticia: "# Título", "## Sección"
data/accounts/                    accounts.csv, movements.csv: datos ficticios de cuentas (UTF-8, con cabecera)
src/bank_agent/
  domain/                         modelos y reglas puras (scope, retrieval, limits, cost, messages)
    accounts.py                   Money, Account, Movement, AccountQuery, PeriodSpec, DateRange, selección, resumen
    amounts.py                    formato de importes y extracción/validación de importes del texto
  application/
    ports.py                      puertos y excepciones de puerto
    answer_question.py            caso de uso de respuesta (ruta, presupuesto, rama RAG)
    account_query.py              rama de cuentas (interpretar, consultar, redactar, validar)
    index_knowledge_base.py       caso de uso de indexación
    load_accounts.py              caso de uso de carga de cuentas
  adapters/
    inbound/http/                 app FastAPI, router v1, esquemas DTO, manejadores de error
    inbound/cli/                  comandos index, load-accounts y serve (entry point "bank-agent")
    outbound/models/              fake.py, fake_accounts.py, openai_generator.py, openai_embedder.py,
                                  openai_accounts.py, prompts/
    outbound/vectorstore/         sqlite_index.py, memory_index.py
    outbound/knowledge_base/      markdown_source.py, markdown_chunker.py
    outbound/accounts/            csv_source.py, sqlite_repository.py, memory_repository.py
    outbound/telemetry/           otel.py
    outbound/clock.py
  bootstrap/                      settings.py, container.py (composición), telemetry_setup.py
evals/                            f3.py, f3_cases.yaml, f1.py, f1_cases.yaml (Pydantic Evals)
tests/unit/                       domain y application con dobles de los puertos
tests/integration/                adaptadores reales locales (SQLite, Markdown, CSV, OTel en memoria, FastAPI con httpx)
tests/fixtures/kb/                base documental mínima para pruebas
tests/fixtures/accounts/          datos de cuentas mínimos para pruebas y variantes inválidas para las pruebas de carga
scripts/factory-target.js         targets verify, integration_check, build
var/                              índices, base de cuentas e informes generados (no versionado; en .gitignore)
```

## API y contratos entre repositorios

- Estilo, formato y versionado: REST sobre JSON UTF-8, versión mayor en la ruta (`/v1/...`). Campos en `snake_case`. Cambios compatibles: añadir campos opcionales de entrada, campos de salida o valores de enumeración; cualquier otro cambio exige `/v2` y convivir con `/v1`.
- Autenticación y autorización: no hay en este componente; el canal autentica y envía `customer_id` en el cuerpo. El servicio escucha en `127.0.0.1` por defecto.
- Esquema vigente: el OpenAPI que genera FastAPI en `GET /openapi.json`, a partir de los modelos Pydantic de `adapters/inbound/http/schemas.py`; cada modelo y campo lleva `description` y ejemplo. Los modelos de entrada usan `extra="forbid"` y límites explícitos (`min_length`, `max_length`, `pattern`). Cada contrato concreta sus interfaces sobre este esquema.
- Dinero y fechas en la API: importe como cadena decimal con punto y exactamente dos decimales, con signo si es negativo (`"-45.90"`), siempre acompañado de `currency` ISO 4217 en el mismo objeto; fechas `AAAA-MM-DD`. Ningún importe como número JSON. Los números de cuenta solo enmascarados (`****1234`) mientras DP-09 no diga otra cosa.
- Campos condicionados por `status`: `sources` solo con `answered` de la ruta RAG; `account_data` es `null` salvo con `answered` de la ruta de cuentas; nunca los dos llenos a la vez. El OpenAPI lo documenta en la `description` de cada campo.
- Compatibilidad: no hay consumidores en otros repositorios en C1; el SDK y el `.proto` de C5 se generarán de estos mismos esquemas.

## Errores y logs

- Errores: los estados de negocio (`answered`, `no_information`, `out_of_scope`, `needs_clarification`, `not_permitted`, `degraded`) son HTTP 200 con su `status`. Los errores HTTP usan siempre esta forma:

```json
{"error": {"code": "validation_error", "message": "texto en español", "details": [{"field": "question", "message": "..."}], "trace_id": "32 hex"}}
```

  Códigos: `validation_error` (422, con un detalle por campo inválido), `not_found` (404), `internal_error` (500, mensaje genérico, sin pila ni nombres internos). Se sustituye el manejador por defecto de FastAPI para que 422 tenga esta forma. Sin reintentos en el servidor en este nivel.
- Logs: solo a través de `logging` estándar y `logfire` (que los correlaciona con la traza); formato estructurado con `trace_id`; niveles `INFO` para inicio/fin de comandos y arranque, `WARNING` para respuestas degradadas, `ERROR` para errores no previstos. Nunca: secretos, cabeceras de autorización, valores de `Settings` marcados como secretos (`SecretStr`), el texto de la pregunta o de la respuesta, ni `customer_id`, salvo con `BAP_TELEMETRY_CAPTURE_CONTENT=true`. Nunca, con ninguna configuración: importes, saldos, números o identificadores de cuenta, ni descripciones de movimientos, en logs ni en atributos de tramos propios (el alcance de la captura de contenido en la ruta de cuentas lo fija DP-11 de la arquitectura).

## Seguridad

- Validación de entradas: en el borde HTTP con los modelos Pydantic (tipos, longitudes, patrón, campos extra prohibidos) y en la CLI con `argparse`; el dominio recibe valores ya válidos y vuelve a comprobar invariantes baratas en sus constructores. La salida del modelo se valida con su esquema de salida y las citas contra lo recuperado.
- Secretos y configuración: solo variables de entorno leídas por `bootstrap.Settings`; secretos tipados como `SecretStr`; `.env` ignorado por git y `.env.example` con todas las variables y sin valores secretos. Un error de configuración nombra la variable y nunca imprime su valor.
- Datos sensibles: todo dato es ficticio (RN-05); aun así, el código trata `customer_id`, el texto conversacional, los saldos, los movimientos y los números de cuenta como datos personales (no se registran por defecto; los de cuentas, nunca). Ningún nombre de entidad o persona real en `data/kb`, `data/accounts` ni en fixtures.
- Acceso a datos de cuentas: el servicio abre la base de cuentas en solo lectura (URI SQLite `mode=ro`); solo `LoadAccounts` escribe. SQL siempre con parámetros enlazados.
- Salida del modelo en la rama de cuentas: `AccountQuery` se valida con su esquema y el selector de cuenta solo se resuelve contra las cuentas del propio cliente; los importes del texto se validan contra `account_data` (ADR-19) antes de devolver la respuesta.
- Auditoría de dependencias: una vulnerabilidad conocida sin versión corregida publicada no se excluye de la auditoría: se trata con un `architecture-change` (ADR-15).
- Paquetes transitivos nuevos: la historia que cambia `uv.lock` lista, en su contrato o en la evidencia de `build`, cada paquete transitivo que entra nuevo en el lock con su atestación de PyPI (sí/no y publicador) y el número de versiones publicadas. Un paquete sin atestación de PyPI va a decisión de Luis antes de fijar el lock.

## Pruebas

| Capa | Tipo | Herramienta | Mocks permitidos | Cobertura mínima |
|---|---|---|---|---|
| `domain` | unitaria | pytest | Ninguno (código puro) | 95 % de líneas |
| `application` | unitaria | pytest, pytest-asyncio | Dobles de los puertos (`FakeAnswerGenerator`, `HashingEmbedder`, `InMemoryVectorIndex`, `FakeAccountQueryInterpreter`, `FakeAccountAnswerComposer`, `InMemoryAccountRepository` —que registra los argumentos de cada llamada—, `RecordingTelemetry`, `FakeClock`); nunca parches sobre módulos internos | 90 % de líneas |
| `adapters.outbound` locales (SQLite, Markdown, CSV, chunker, telemetría) | integración | pytest con `tmp_path`; `InMemorySpanExporter` del SDK OTel | Ninguno: se prueban contra el recurso local real | 85 % de líneas |
| `adapters.outbound` de OpenAI | unitaria de mapeo | pytest con respuestas grabadas a mano / `TestModel` de Pydantic AI | Cliente HTTP falso; nunca red | Mapeo de éxito, error y esquema inválido |
| `adapters.inbound.http` | integración / contrato | pytest + `httpx.AsyncClient` sobre la app FastAPI compuesta con proveedor `fake` | Solo los adaptadores falsos ya listados | Cada escenario del contrato con interfaz HTTP |
| Proceso completo | e2e local | `integration_check` (ver arquitectura) | Ninguno; proveedor `fake` | — |
| Calidad F3 | evaluación | Pydantic Evals (`evals/f3.py`) | Proveedor `fake` en CI; `openai` manual | Mínimo de acierto en k fijado por el contrato |
| Calidad F1 | evaluación | Pydantic Evals (`evals/f1.py`) | Proveedor `fake` en CI; `openai` manual; datos de `data/accounts` en memoria y fecha de referencia fija | Mínimos de acierto de consulta y de cifras fijados por el contrato |

- Reglas: toda prueba corre sin red (`pytest-socket` bloquea sockets salvo `127.0.0.1` en integración); ninguna prueba depende del orden ni del reloj de pared; cada escenario del contrato se nombra en la prueba que lo cubre (ID en el nombre o en el docstring). Cobertura medida con `pytest --cov` y umbral global con `--cov-fail-under=90`.
- Análisis de seguridad: en `verify`, `ruff` con las reglas `S` (bandit) y `detect-secrets-hook --baseline .secrets.baseline` sobre los archivos versionados; la auditoría de dependencias va en el target `build` (especificado en la arquitectura) porque necesita red y `verify` debe correr sin ella (NFR-001).

## Historial

| Versión | Fecha | Cambio | Responsable/revisor |
|---|---|---|---|
| 0.1 | 2026-12-07 | Borrador inicial | Arquitecto / pendiente de revisión y aprobación de Luis |
| 0.2 | 2026-12-20 | ARQ-001 (ADR-15): `pydantic-ai-slim` y `pydantic-evals` ≥ 1.107.7, < 2; `openai` ≥ 2.29, < 3; OpenTelemetry ≥ 1.45.2 sin tope; regla de topes y suelos; vulnerabilidad sin corrección → `architecture-change`; regla de paquetes transitivos nuevos (atestación de PyPI) | Arquitecto / aprobada por Luis el 2026-12-20 (revisión PASS r3) |
| 0.3 | 2026-12-20 | HU-002: datos de cuentas con biblioteca estándar (sin dependencias nuevas); reglas de dinero y fechas, identidad en el acceso a datos, base de cuentas de solo lectura, validación de la salida del modelo en la rama de cuentas; estados `needs_clarification` y `not_permitted`; importes y números de cuenta nunca en logs ni tramos; carpetas nuevas (`data/accounts`, `domain/accounts.py`, `domain/amounts.py`, `application/account_query.py`, `application/load_accounts.py`, `adapters/outbound/accounts`, `evals/f1*`); pruebas de F1 y dobles nuevos. Motivo: HU-002 | Arquitecto / pendiente de revisión y aprobación de Luis |
