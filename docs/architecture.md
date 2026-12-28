# Arquitectura — Bank Agent Platform

Estado: propuesta pendiente de aprobación de Luis (versión 0.3, HU-002). La versión vigente hasta su aprobación es la 0.2 (aprobada por Luis el 2026-12-20, ARQ-001).

Versión: 0.3 · Fecha: 2026-12-20

Estándar del producto: vale para todas sus historias y no nombra historias ni sprints. Cada contrato concreta interfaces dentro de estas reglas y no las sustituye. Lo que solo sirve a una historia (inventarios, diagnósticos, decisiones locales) va en `docs/stories/<HU>/`.

Aquí va cómo está construido el sistema (estructura, datos, decisiones). Las reglas con las que se escribe el código (stack y versiones, convenciones, API, errores y logs, seguridad, pruebas, árbol de carpetas) están en [`docs/standards/app.md`](standards/app.md) y no se repiten aquí.

Convención de este documento: «decisión de Luis» marca lo que consta en el [PRD](prd.md) (DEC-01..04 o §5); todo lo demás es **elección técnica reversible** del arquitecto y se cambia por `architecture-change`.

## Contexto y drivers

- Problema y resultados de producto: [PRD](prd.md) §1–§4 (OBJ-02, OBJ-03, OBJ-04, OBJ-06) y DEC-02 (C1 = preguntas de productos y procedimientos con RAG por REST; C2 = consulta de movimientos y saldo, F1).
- Requisitos que condicionan la solución: REQ-RAG-001..006, REQ-PLT-001..005, REQ-ACC-001..007, NFR-001..003, RST-001 ([requisitos](requirements.md) v0.2).
- Reglas de negocio que la solución hace cumplir por construcción: RN-01 (solo datos del cliente que envía el canal), RN-03 (no mueve dinero), RN-04 (no inventa datos de cuentas ni de productos), RN-05 (datos ficticios).
- Restricciones técnicas, operativas o regulatorias:
  - Python 3.12, ports & adapters; el dominio no importa frameworks ni SDK de modelos (RST-001; PRD §5 «capa de modelos tras puertos», decisión de Luis).
  - Proveedor real: API de OpenAI con clave en el entorno (DEC-01, decisión de Luis); modelo falso determinista para toda la suite (OBJ-03, NFR-001).
  - Telemetría OpenTelemetry visualizada en Pydantic Logfire (DEC-03, decisión de Luis); evaluación con Pydantic Evals (DEC-04, decisión de Luis).
  - Repositorio público, solo datos ficticios, ningún secreto versionado (PRD §11, RN-05, NFR-002).
  - Sin despliegue productivo: se ejecuta en local y en CI (PRD §5 fuera de alcance).
- Supuestos y decisiones pendientes:
  - La autenticación la hace el canal; el agente recibe la identidad del cliente como dato de entrada y no la verifica (supuesto del PRD §8). Desde C2 esa identidad es la única llave de acceso a datos de cuenta (REQ-ACC-004).
  - Idioma español en conversaciones y base documental (supuesto del PRD §8).
  - Decisiones de coste y datos abiertas para Luis: ver [Decisiones pendientes](#decisiones-pendientes).

## C4

### Nivel 1 — Contexto

```mermaid
C4Context
  title Bank Agent Platform — contexto
  Person(canal, "Equipo integrador / canal", "Web, móvil o backoffice; autentica al cliente y envía su identidad")
  Person(ops, "Operación", "Indexa, carga los datos de cuentas, configura proveedor y límites, lee trazas")
  Person(eval, "Evaluador técnico", "Ejecuta el repo en local")
  System(bap, "Bank Agent Platform", "Agente de atención bancaria ficticio empaquetado como servicio")
  System_Ext(openai, "OpenAI API", "Generación, interpretación de consultas de cuentas y embeddings (DEC-01)")
  System_Ext(logfire, "Pydantic Logfire", "Destino de trazas OTel (DEC-03)")
  Rel(canal, bap, "Pregunta + identidad del cliente", "HTTPS/JSON REST")
  Rel(ops, bap, "Indexa, carga cuentas y configura", "CLI + variables de entorno")
  Rel(eval, bap, "Ejecuta suite, evaluaciones y servicio", "uv")
  Rel(bap, openai, "Solo con proveedor openai", "HTTPS")
  Rel(bap, logfire, "Solo con token en el entorno", "OTLP/HTTPS")
```

Con el proveedor `fake` y sin token de Logfire el sistema no tiene ninguna dependencia externa en tiempo de ejecución. Con `openai`, una pregunta de cuentas envía a OpenAI el texto de la pregunta y, para redactar, los datos de cuenta de la respuesta (sin `customer_id` ni número completo de cuenta; ver DP-08 y DP-09).

### Nivel 2 — Contenedores

```mermaid
C4Container
  title Bank Agent Platform — contenedores
  Person(canal, "Canal integrador")
  Person(ops, "Operación")
  System_Boundary(bap, "Bank Agent Platform (repositorio app)") {
    Container(api, "Servicio de agente", "Python 3.12, FastAPI, uvicorn", "API REST v1; ejecuta el caso de uso de respuesta")
    Container(cli, "CLI bank-agent", "Python 3.12", "Comandos index, load-accounts y serve; mismo paquete que el servicio")
    ContainerDb(kb, "Base documental", "Markdown versionado en data/kb", "Documentos ficticios de productos y procedimientos")
    ContainerDb(idx, "Índice vectorial", "Archivo SQLite local en var/index", "Fragmentos, metadatos y embeddings; uno por modelo de embeddings")
    ContainerDb(accsrc, "Datos ficticios de cuentas", "CSV versionado en data/accounts", "Cuentas y movimientos ficticios")
    ContainerDb(accdb, "Base de cuentas", "Archivo SQLite local en var/accounts", "Cuentas y movimientos cargados; derivada y reconstruible")
    Container(evals, "Evaluaciones", "Pydantic Evals", "Casos de F3 y de F1 y sus informes")
  }
  System_Ext(openai, "OpenAI API")
  System_Ext(logfire, "Pydantic Logfire")
  Rel(canal, api, "POST /v1/questions", "HTTP/JSON")
  Rel(ops, cli, "bank-agent index / load-accounts / serve")
  Rel(cli, kb, "Lee")
  Rel(cli, idx, "Escribe (indexación)")
  Rel(cli, accsrc, "Lee")
  Rel(cli, accdb, "Escribe (carga)")
  Rel(api, idx, "Lee al arrancar")
  Rel(api, accdb, "Lee (solo lectura)")
  Rel(evals, idx, "Lee vía caso de uso")
  Rel(evals, accsrc, "Carga en memoria vía caso de uso")
  Rel(api, openai, "Generación, interpretación y embeddings", "HTTPS")
  Rel(cli, openai, "Embeddings", "HTTPS")
  Rel(api, logfire, "Trazas", "OTLP")
```

Un solo paquete Python desplegable (`bank_agent`) con dos puntos de entrada (servicio y CLI). La base documental, el índice, los datos de cuentas y su base son archivos locales; no hay servidor de base de datos ni servicio vectorial que levantar.

### Nivel 3 — Componentes

```mermaid
C4Component
  title Servicio de agente — componentes
  Container_Boundary(app, "bank_agent") {
    Component(http, "adapters.inbound.http", "FastAPI", "Router v1, esquemas de petición/respuesta, manejo de errores")
    Component(cmd, "adapters.inbound.cli", "argparse", "index, load-accounts, serve")
    Component(uc_ans, "application.answer_question", "Python puro", "Caso de uso AnswerQuestion: enrutado, presupuesto, rama RAG (recuperación, generación, citas) y rama de cuentas")
    Component(uc_acc, "application.account_query", "Python puro", "Rama de cuentas: interpretación, consulta filtrada por identidad, redacción y validación de importes")
    Component(uc_idx, "application.index_knowledge_base", "Python puro", "Caso de uso IndexKnowledgeBase: sincronización idempotente")
    Component(uc_load, "application.load_accounts", "Python puro", "Caso de uso LoadAccounts: carga idempotente de los datos ficticios")
    Component(ports, "application.ports", "typing.Protocol", "Puertos de salida")
    Component(dom, "domain", "dataclasses", "Documento, fragmento, fuente, respuesta, políticas de ruta, recuperación, límites y costo; cuentas, movimientos, períodos, selección de cuenta, resumen e importes")
    Component(gen, "adapters.outbound.models", "Pydantic AI / openai SDK / fake", "AnswerGenerator, Embedder, AccountQueryInterpreter y AccountAnswerComposer")
    Component(vs, "adapters.outbound.vectorstore", "sqlite3 + numpy", "VectorIndex")
    Component(acc, "adapters.outbound.accounts", "csv + sqlite3", "AccountDatasetSource, AccountStore y AccountRepository")
    Component(src, "adapters.outbound.knowledge_base", "Markdown + langchain-text-splitters", "DocumentSource y Chunker")
    Component(tel, "adapters.outbound.telemetry", "OpenTelemetry API + Logfire", "Telemetry")
    Component(clk, "adapters.outbound.clock", "time.monotonic", "Clock")
    Component(cfg, "bootstrap", "pydantic-settings", "Settings y composición de dependencias")
  }
  Rel(http, uc_ans, "invoca")
  Rel(cmd, uc_idx, "invoca")
  Rel(cmd, uc_load, "invoca")
  Rel(uc_ans, uc_acc, "delega preguntas de cuentas")
  Rel(uc_ans, ports, "usa")
  Rel(uc_acc, ports, "usa")
  Rel(uc_idx, ports, "usa")
  Rel(uc_load, ports, "usa")
  Rel(uc_ans, dom, "usa")
  Rel(uc_acc, dom, "usa")
  Rel(uc_idx, dom, "usa")
  Rel(uc_load, dom, "usa")
  Rel(gen, ports, "implementa")
  Rel(vs, ports, "implementa")
  Rel(acc, ports, "implementa")
  Rel(src, ports, "implementa")
  Rel(tel, ports, "implementa")
  Rel(clk, ports, "implementa")
  Rel(cfg, gen, "elige adaptador por configuración")
```

## Límites y componentes

| Componente o sistema | Responsabilidad | Repositorio/equipo | Interfaces relevantes |
|---|---|---|---|
| `domain` | Modelo y reglas puras: `Document`, `Section`, `Chunk`, `Source`, `RetrievedChunk`, `Answer`, `AnswerStatus`, `TokenUsage`; `ScopePolicy` (ruta de la pregunta), `RetrievalPolicy` (k, umbral, orden), `RequestLimits` y `CostEstimator`. Desde C2, en `domain.accounts`: `Money`, `Currency`, `Account`, `AccountType`, `Movement`, `MovementCategory`, `AccountQuery`, `PeriodSpec` y su resolución a `DateRange`, selección de cuenta, filtro y resumen de movimientos, `AccountData`, formato y extracción de importes | app | Funciones y objetos inmutables; sin E/S |
| `application.answer_question` | Orquesta una pregunta: ruta (`ScopePolicy`) → rama RAG (sin cambios desde C1: embedding → top-k → umbral → presupuesto → generación → citas) o rama de cuentas o mensaje fijo; aplica límites y degradación a ambas ramas | app | `AnswerQuestion.execute(QuestionRequest) -> AnswerResult` |
| `application.account_query` | Rama de cuentas: interpreta la pregunta, consulta el repositorio con la identidad del `QuestionRequest`, resume, redacta y valida importes | app | `AccountQueryBranch.run(request, budget) -> Answer` (interno de la aplicación) |
| `application.index_knowledge_base` | Lee la base, fragmenta, compara hashes y sincroniza el índice sin duplicados | app | `IndexKnowledgeBase.execute() -> IndexReport` |
| `application.load_accounts` | Lee y valida los datos ficticios de cuentas y los carga de forma idempotente | app | `LoadAccounts.execute() -> AccountsLoadReport` |
| `application.ports` | Contratos de salida (ver tabla de puertos) | app | `typing.Protocol` asíncronos |
| `adapters.inbound.http` | API REST v1, validación de entrada, mapeo de `AnswerResult` a JSON (incluidos los datos de cuenta), OpenAPI | app | `POST /v1/questions`, `GET /health`, `GET /openapi.json` |
| `adapters.inbound.cli` | `bank-agent index`, `bank-agent load-accounts` y `bank-agent serve` | app | Código de salida 0/≠0, resumen en stdout |
| `adapters.outbound.*` | Implementaciones de los puertos (fake, OpenAI, SQLite, Markdown, CSV, OTel) | app | Puertos |
| `bootstrap` | `Settings` (entorno), validación al arrancar, composición de adaptadores | app | Variables `BAP_*`, `OPENAI_API_KEY`, `LOGFIRE_TOKEN` |
| `evals` | Suites Pydantic Evals de F3 y de F1 que llaman al caso de uso | app (fuera de `src`) | Informes en `var/evals/` |
| OpenAI API | Generación, interpretación de consultas de cuentas, redacción y embeddings reales | externo | SDK oficial, sin reintentos (hasta C4) |
| Pydantic Logfire | Visualización de trazas | externo | SDK `logfire` sobre OpenTelemetry |

### Puertos y adaptadores

| Puerto (`application.ports`) | Operación | Adaptador falso (suite, `fake`) | Adaptador real (`openai`) | Extensión prevista |
|---|---|---|---|---|
| `AnswerGenerator` | `generate(question, chunks, max_output_tokens) -> GeneratedAnswer(text, has_answer, cited_chunk_ids, usage, model_id)` | `FakeAnswerGenerator`: extractivo y determinista (resume el fragmento de mayor puntuación y lo cita); modos `normal`, `slow(segundos)` y `error` inyectables en pruebas | `PydanticAIAnswerGenerator`: `pydantic_ai.Agent` con salida estructurada, `max_tokens`, sin reintentos | Azure OpenAI y otros proveedores (C4: fallback); agente con herramientas y LangGraph (C3, ver ADR-17) |
| `AccountQueryInterpreter` | `interpret(question, reference_date, max_output_tokens) -> InterpretedQuery(query: AccountQuery, usage, model_id)`; `provider_name`, `model_id` | `FakeAccountQueryInterpreter`: analizador determinista por reglas del español normalizado (operación, cuenta, período, categoría, comercio, tercero); modos `normal`, `slow`, `error` | `PydanticAIAccountQueryInterpreter`: `pydantic_ai.Agent` con `output_type` estructurado (esquema de `AccountQuery` sin identidad), `temperature=0`, sin reintentos | Otros proveedores (C4) |
| `AccountAnswerComposer` | `compose(question, data: AccountData, max_output_tokens) -> ComposedAnswer(text, usage, model_id)`; `provider_name`, `model_id` | `FakeAccountAnswerComposer`: plantilla determinista que copia los importes ya formateados de `AccountData`; modos `normal`, `slow`, `error` y `wrong_amount` (altera el primer importe, para REQ-ACC-006) | `PydanticAIAccountAnswerComposer`: `pydantic_ai.Agent` con salida de texto, `temperature=0`, sin reintentos | Otros proveedores (C4); streaming (C4) |
| `AccountRepository` | `list_accounts(customer_id) -> tuple[Account, ...]`; `list_movements(customer_id, account_ids, period: DateRange) -> tuple[Movement, ...]` (orden: fecha descendente, `movement_id` ascendente); `reference_date() -> date` | `InMemoryAccountRepository` (pruebas unitarias y evaluación) | `SqliteAccountRepository`: archivo SQLite abierto en solo lectura; cada consulta lleva `WHERE customer_id = ?` | Core bancario real tras el mismo puerto (fuera del PRD) |
| `AccountStore` | `dataset_hash() -> str \| None`; `replace_all(dataset: AccountDataset) -> None` (una transacción) | `InMemoryAccountRepository` (implementa ambos) | `SqliteAccountRepository` en modo escritura | — |
| `AccountDatasetSource` | `read() -> AccountDataset(accounts, movements, content_hash)`; errores como `AccountDataFormatError(archivo, línea, defecto)` | Conjunto en memoria | `CsvAccountDatasetSource` sobre `data/accounts/*.csv` | Otras fuentes (JSON, API de pruebas) |
| `Embedder` | `embed(texts) -> EmbeddingBatch(vectors, usage, model_id)`; `model_id` y `dimensions` | `HashingEmbedder`: bolsa de palabras normalizada (minúsculas, sin tildes, sin stopwords) con unigramas y bigramas → hash `blake2b` con signo en 512 dimensiones, normalizado L2 | `OpenAIEmbedder`: `AsyncOpenAI.embeddings.create`, `max_retries=0`, timeout del presupuesto restante | Otros modelos de embeddings: nuevo índice, sin migración |
| `VectorIndex` | `upsert_document(doc_id, content_hash, chunks, vectors)`, `delete_document(doc_id)`, `document_hashes()`, `search(vector, k) -> list[RetrievedChunk]`, `count()`, `embedder_id()` | `InMemoryVectorIndex` para pruebas unitarias | `SqliteVectorIndex`: un archivo SQLite por embedder, búsqueda exacta por coseno con numpy | Qdrant/pgvector (C4–C5) tras el mismo puerto |
| `DocumentSource` | `list_documents() -> list[Document]` | Documentos en memoria | `MarkdownDocumentSource` sobre `data/kb/*.md` | Otras fuentes (PDF, CMS) |
| `Chunker` | `split(document) -> list[Chunk]` | — (se usa el real: es determinista y local) | `MarkdownSectionChunker` con `langchain-text-splitters` | Otras estrategias (semántica, ventanas) |
| `Telemetry` | `span(name, attributes)` como context manager, `set_attributes`, `record_error`, `current_trace_id()` | `RecordingTelemetry` en pruebas unitarias | `OpenTelemetryTelemetry` (API OTel; SDK y exportador configurados por `logfire`) | Otro destino OTLP por configuración |
| `Clock` | `monotonic() -> float` | `FakeClock` controlable | `SystemClock` | — |

La cuenta de llamadas al modelo, el presupuesto de costo y el corte por tiempo no son un puerto: son reglas de `domain` (`RequestLimits`, `CostEstimator`) aplicadas por el caso de uso alrededor de cada llamada a `Embedder`, `AnswerGenerator`, `AccountQueryInterpreter` y `AccountAnswerComposer`.

Regla de identidad de los puertos (REQ-ACC-004, RN-01): solo los métodos de `AccountRepository` reciben `customer_id`, y siempre como primer parámetro y tomado del `QuestionRequest` que construye el adaptador de entrada. Ningún puerto de modelos recibe `customer_id`, y `AccountQuery` (lo que devuelve el intérprete) no tiene ningún campo de identidad de cliente: el modelo no puede elegir de quién se leen los datos.

## Capas y reglas de dependencia

Paquete raíz `bank_agent` en `src/`. Reglas comprobadas con `import-linter` en `verify` (contratos en `pyproject.toml`):

1. **Capas** (contrato `layers`): `bank_agent.bootstrap` → `bank_agent.adapters` → `bank_agent.application` → `bank_agent.domain`. Una capa solo importa capas inferiores.
2. **Dominio y aplicación sin frameworks** (contrato `forbidden`, RST-001): `bank_agent.domain` y `bank_agent.application` no importan `fastapi`, `starlette`, `pydantic`, `pydantic_ai`, `pydantic_evals`, `pydantic_settings`, `langchain*`, `langgraph`, `openai`, `logfire`, `opentelemetry`, `numpy`, `sqlite3`, `uvicorn`. Solo biblioteca estándar.
3. **Adaptadores independientes** (contrato `independence`): `adapters.inbound` y `adapters.outbound` no se importan entre sí; cada subpaquete de `adapters.outbound` es independiente de los demás (desde C2 la lista incluye `adapters.outbound.accounts`).
4. **Composición única**: solo `bank_agent.bootstrap` instancia adaptadores y lee `Settings`.
5. Excepciones: `tests/` y `evals/` pueden importar cualquier capa; `evals/` construye el caso de uso a través de `bootstrap`.

## Flujos e integración

### Indexación (REQ-RAG-002)

```mermaid
sequenceDiagram
  actor Op as Operación
  participant CLI as bank-agent index
  participant UC as IndexKnowledgeBase
  participant Src as DocumentSource (Markdown)
  participant Ch as Chunker
  participant Emb as Embedder
  participant Idx as VectorIndex (SQLite)
  Op->>CLI: bank-agent index
  CLI->>UC: execute()
  UC->>Src: list_documents()
  UC->>Idx: document_hashes()
  loop por documento
    alt hash igual al indexado
      UC-->>UC: sin cambios (no llama al embedder)
    else nuevo o modificado
      UC->>Ch: split(document)
      UC->>Emb: embed(textos de fragmentos)
      UC->>Idx: upsert_document(doc_id, hash, chunks, vectors) [una transacción]
    end
  end
  UC->>Idx: delete_document(doc_id) para documentos que ya no existen
  UC-->>CLI: IndexReport(añadidos, actualizados, sin cambios, eliminados, total fragmentos)
```

- **Fragmentación** (elección técnica reversible): cada documento es un Markdown con un `# Título` y secciones `## Sección` (opcional `###`). `MarkdownHeaderTextSplitter` divide por encabezados; si una sección supera 1 000 caracteres, `RecursiveCharacterTextSplitter` la subdivide (1 000 caracteres, solape 150). Cada fragmento conserva `document_id` (nombre del archivo sin extensión), `document_title`, `section` (ruta de encabezados `Sección > Subsección`) y `ordinal`. El texto que se embebe lleva delante `Título > Sección` para que la sección sea recuperable aunque el cuerpo no la nombre. Motivo: la sección es la unidad de cita de REQ-RAG-004; con la base de C1 (decenas de secciones cortas) casi todas las secciones son un fragmento.
- **Identidad e idempotencia**: `chunk_id = sha256(document_id | section | ordinal)` (16 hex); `content_hash = sha256(bytes del archivo normalizado a LF)`. Un documento con el mismo hash no se toca; uno modificado se sustituye entero en una transacción (borra sus fragmentos e inserta los nuevos); uno eliminado se borra. Reindexar sin cambios deja el mismo número de fragmentos y los mismos `chunk_id` y vectores (REQ-RAG-002).
- **Un índice por embedder**: el archivo es `<BAP_INDEX_DIR>/<embedder_id>.sqlite` (p. ej. `fake-hashing-512-v1.sqlite`, `openai-text-embedding-3-small.sqlite`) y guarda su `embedder_id` y dimensiones en una tabla de metadatos. Mezclar vectores de modelos distintos es imposible por construcción; cambiar de modelo es reindexar.

### Carga de datos de cuentas (REQ-ACC-001)

```mermaid
sequenceDiagram
  actor Op as Operación
  participant CLI as bank-agent load-accounts
  participant UC as LoadAccounts
  participant Src as AccountDatasetSource (CSV)
  participant St as AccountStore (SQLite)
  Op->>CLI: bank-agent load-accounts
  CLI->>UC: execute()
  UC->>Src: read() [valida formato e invariantes del dominio]
  UC->>St: dataset_hash()
  alt hash igual al cargado
    UC-->>UC: sin cambios
  else nuevo o distinto
    UC->>St: replace_all(dataset) [una transacción]
  end
  UC-->>CLI: AccountsLoadReport(clientes, cuentas, movimientos, changed)
```

- **Formato** (elección técnica reversible): dos CSV UTF-8 versionados en `data/accounts/` con cabecera: `accounts.csv` (`account_id`, `customer_id`, `number`, `account_type`, `currency`, `available_balance`, `balance_as_of`) y `movements.csv` (`movement_id`, `account_id`, `booked_on`, `amount`, `currency`, `description`, `category`). Importes como texto decimal con punto y como máximo 2 decimales (`-45.90`); fechas ISO 8601; `currency` ISO 4217 (`PEN`, `USD`); `account_type` y `category` de los conjuntos cerrados del dominio (el contrato fija sus valores). No hay tabla de clientes: un cliente es un `customer_id` con cuentas, y una identidad sin cuentas es válida (REQ-ACC-004). Ningún nombre de persona ni entidad real (RN-05); los comercios y conceptos son inventados.
- **Validación**: el adaptador CSV traduce cada fila a objetos del dominio, cuyos constructores comprueban las invariantes (identificadores únicos, moneda del movimiento = moneda de su cuenta, cuenta existente, decimales, categoría conocida). Cualquier defecto aborta la carga sin tocar la base, con `AccountDataFormatError` que nombra archivo, línea y defecto (código de salida 2).
- **Idempotencia**: `content_hash = sha256` de los dos archivos normalizados a LF, en orden fijo. Con el mismo hash no se escribe nada; si cambia, la base se sustituye entera en una transacción. Cargar dos veces da los mismos saldos y número de movimientos (REQ-ACC-001).
- **Fecha de referencia del conjunto**: al cargar se guarda en metadatos la mayor `balance_as_of`; es la fecha de referencia por defecto (ver «Fecha de referencia»).

### Respuesta a una pregunta (REQ-RAG-003..006, REQ-ACC-002..006, REQ-PLT-001, 003, 004)

```mermaid
sequenceDiagram
  actor Canal
  participant API as POST /v1/questions
  participant UC as AnswerQuestion
  participant Emb as Embedder
  participant Idx as VectorIndex
  participant Gen as AnswerGenerator
  participant Tel as Telemetry
  Canal->>API: {customer_id, question}
  API->>API: valida esquema (422 si falla)
  API->>UC: execute(QuestionRequest)
  UC->>Tel: span answer_question
  Note over UC: todo dentro de asyncio.timeout(max_duration)
  UC->>UC: ScopePolicy: ruta (rag | accounts | unavailable | mixed)
  alt unavailable (reclamo o mover dinero)
    UC-->>API: status=out_of_scope, sin fuentes, sin llamadas al modelo ni a datos
  else mixed (cuentas y productos en la misma pregunta)
    UC-->>API: status=needs_clarification, mensaje fijo «pregunta por separado», sin llamadas
  else accounts
    UC->>UC: rama de cuentas (ver «Consulta de cuentas»)
  else rag: pregunta de productos o procedimientos
    UC->>UC: presupuesto: llamada 1 permitida
    UC->>Emb: embed([question])
    UC->>Idx: search(vector, k)
    UC->>UC: RetrievalPolicy: descarta score < umbral
    UC->>Tel: span rag.retrieve (k, umbral, puntuaciones)
    alt ningún fragmento supera el umbral
      UC-->>API: status=no_information, sin fuentes
    else hay contexto
      UC->>UC: presupuesto: llamada 2 y costo máximo estimado permitidos
      UC->>Gen: generate(question, chunks, max_output_tokens)
      UC->>UC: valida citas ⊆ fragmentos recuperados
      alt has_answer y al menos una cita válida
        UC-->>API: status=answered, fuentes = fragmentos citados (únicos por documento+sección)
      else
        UC-->>API: status=no_information, sin fuentes
      end
    end
  end
  Note over UC: timeout, límite de llamadas o costo, ModelProviderError o importe no verificable → status=degraded, mensaje fijo, sin fuentes ni datos de cuenta
  API-->>Canal: 200 {answer, status, sources, account_data, trace_id}
```

- **Ruta de la pregunta** (REQ-RAG-006, REQ-ACC-002..005; elección técnica reversible, ADR-16): `ScopePolicy` sigue siendo una regla determinista en `domain` sobre el español normalizado, evaluada antes de cualquier llamada al modelo; su decisión pasa de dos valores a cuatro: `rag`, `accounts`, `unavailable` y `mixed`. Orden de reglas: (1) datos propios de cuenta (vocabulario de saldo, movimientos, gastos y «mi/mis cuenta(s)», «cuánto tengo») → `accounts`, o `mixed` si además aparece un término exclusivo de producto o procedimiento (comisión, tasa, requisitos, «cuánto cuesta»…); (2) procedimiento o producto → `rag`; (3) operación (abrir o crear un reclamo, transferir, pagar, mover dinero) → `unavailable`; (4) por defecto → `rag`. El contrato fija las listas de términos y sus escenarios. Con esto las preguntas de C1 siguen la misma ruta y el mismo número de llamadas que en C1; solo cambia el texto fijo de `out_of_scope` (ahora menciona saldo y movimientos como disponibles). Las rutas `unavailable` y `mixed` no llaman al modelo ni al repositorio, así que «sin crear ni cambiar ningún dato» (REQ-RAG-006) se cumple por construcción: además, ningún puerto del sistema escribe datos de cuenta fuera de `LoadAccounts`.
- **Recuperación** (REQ-RAG-003): búsqueda exacta por similitud coseno sobre vectores normalizados; orden por puntuación descendente y, a igualdad, por `chunk_id` ascendente (determinista). Se toman los k primeros y después se descartan los de puntuación menor que el umbral. `k` y el umbral vienen de configuración; el umbral se fija por embedder porque las escalas de similitud del modelo falso y de OpenAI no son comparables.
- **Generación con fuentes** (REQ-RAG-004, REQ-RAG-005): el generador recibe solo los fragmentos que superan el umbral, cada uno con su `chunk_id`, y devuelve `has_answer` y los `chunk_id` citados. El caso de uso descarta citas que no estén entre los recuperados; si no queda ninguna cita válida o `has_answer` es falso, la respuesta es «sin información» sin fuentes (RN-04: ante la duda, no afirmar). Las fuentes devueltas son `(document_id, document_title, section)` únicas, en el orden de puntuación.
- **Límites y respuesta degradada** (REQ-PLT-003; elección técnica reversible en la forma, el requisito es de Luis):
  - Tiempo: el caso de uso completo corre dentro de `asyncio.timeout(BAP_LIMIT_MAX_DURATION_S)`; los adaptadores reales reciben además el tiempo restante como timeout de su cliente HTTP.
  - Llamadas al modelo: cada llamada a `Embedder`, `AnswerGenerator`, `AccountQueryInterpreter` o `AccountAnswerComposer` dentro de una petición cuenta 1; antes de cada llamada se comprueba `llamadas + 1 ≤ BAP_LIMIT_MAX_MODEL_CALLS`. La rama RAG necesita 2 (embedding y generación) y la de cuentas como máximo 2 (interpretación y redacción).
  - Costo: antes de generar, interpretar o redactar se estima el peor caso (`costo acumulado + tokens de entrada estimados × precio de entrada + max_output_tokens × precio de salida`); si supera `BAP_LIMIT_MAX_COST_USD` no se llama al modelo. Los tokens de entrada se estiman de forma conservadora en el dominio (caracteres / 3) y la salida se acota con `max_output_tokens`, de modo que el costo real no puede superar el estimado. En la rama de cuentas los caracteres estimados son los de la pregunta (interpretación) o los de la pregunta más la representación de `AccountData` (redacción), más el mismo margen fijo de prompt; los calcula el dominio.
  - Fallo del proveedor: los adaptadores traducen cualquier error del SDK a `ModelProviderError` (definido en `application.ports`). Sin reintentos, fallback ni circuit breaker en este nivel: el SDK de OpenAI se crea con `max_retries=0` para que el comportamiento sea el declarado.
  - En los cuatro casos, y en el de importe no verificable de la rama de cuentas (REQ-ACC-006), el resultado es `status=degraded` con un mensaje fijo del dominio, sin fuentes ni datos de cuenta, HTTP 200, y la traza registra el motivo (`timeout`, `max_model_calls`, `max_cost`, `provider_error`, `unverified_amount`) y, si lo hubo, el error. Un error no previsto del propio servicio (incluido un fallo de lectura de la base de cuentas) es HTTP 500 con la forma de error de los estándares, nunca una traza de pila.
- **Límite de confianza**: el canal es de confianza para la identidad (`customer_id` se acepta tal cual, con validación de formato). Todo lo que viene del modelo es no confiable: citas validadas contra lo recuperado, consultas de cuentas validadas contra las cuentas del propio cliente, importes del texto validados contra los datos y salida validada por esquema. La pregunta del cliente nunca se trata como instrucción de sistema; el prompt delimita contexto, datos y pregunta.

### Consulta de cuentas (REQ-ACC-002..006, RN-01, RN-04)

```mermaid
sequenceDiagram
  participant UC as AnswerQuestion
  participant Br as AccountQueryBranch
  participant Int as AccountQueryInterpreter
  participant Repo as AccountRepository
  participant Cmp as AccountAnswerComposer
  participant Tel as Telemetry
  UC->>Br: run(request, presupuesto)
  Br->>Br: presupuesto: llamada 1 y costo estimado permitidos
  Br->>Int: interpret(question, reference_date, max_output_tokens) [tramo llm.interpret]
  Int-->>Br: AccountQuery (operación, selector de cuenta, período, categoría, comercio, tercero) — sin identidad
  alt operación de dinero o reclamo, o pregunta no entendida
    Br-->>UC: out_of_scope o needs_clarification (mensaje fijo), sin datos
  else se refiere a un tercero
    Br-->>UC: not_permitted (mensaje fijo), sin consultar el repositorio
  else consulta de saldo o movimientos
    Br->>Repo: list_accounts(request.customer_id) [tramo accounts.query]
    Br->>Br: dominio: sin cuentas → no_information, selector → cuentas del cliente (número ajeno → not_permitted, tipo o moneda sin cuenta → no_information, varias y cambia la respuesta → needs_clarification)
    opt movimientos o gasto
      Br->>Br: dominio: PeriodSpec + reference_date → DateRange (no interpretable → needs_clarification, ausente → últimos 30 días)
      Br->>Repo: list_movements(request.customer_id, account_ids, DateRange) [tramo accounts.query]
      Br->>Br: dominio: filtra categoría, comercio y cargos (gasto), resume: 20 listados, total, suma por moneda
      Br->>Br: sin movimientos → no_information (mensaje con el período), sin datos
    end
    Br->>Br: presupuesto: llamada 2 y costo estimado permitidos
    Br->>Cmp: compose(question, AccountData, max_output_tokens) [tramo llm.compose]
    Br->>Br: dominio: importes del texto ⊆ importes de AccountData
    alt algún importe no está en los datos
      Br-->>UC: degraded (unverified_amount)
    else
      Br-->>UC: answered, texto + AccountData (+ frase fija del período si fue por defecto)
    end
  end
```

- **Interpretar, consultar, redactar** (ADR-17; elección técnica reversible): la rama de cuentas es una secuencia fija de, como máximo, dos llamadas al modelo con el repositorio en medio, orquestada por la aplicación. El modelo no ejecuta herramientas: devuelve una `AccountQuery` estructurada y la aplicación decide qué consulta hacer y con qué identidad. Así cada llamada pasa por el presupuesto de la petición como en C1, el comportamiento con `fake` es determinista y la identidad nunca está en manos del modelo.
- **Identidad** (REQ-ACC-004, RN-01): la aplicación pasa `request.customer_id` como primer argumento de cada método de `AccountRepository`; el adaptador SQL lo usa en el `WHERE` de toda consulta. `AccountQuery` no tiene campo de cliente, y el selector de cuenta (moneda, tipo, últimos dígitos o número que el cliente escribió) solo se compara con las cuentas ya leídas de ese cliente. Si el selector nombra un número o unos dígitos que no son de ninguna cuenta del cliente, o el intérprete marca que la pregunta es sobre otra persona («de mi hermano», «del cliente…»), la respuesta es `not_permitted` con un mensaje fijo idéntico en todos los casos: como nunca se consulta fuera de las cuentas del cliente, la respuesta no puede revelar si la cuenta o el cliente ajenos existen. Si el selector solo da tipo o moneda y el cliente no tiene ninguna cuenta así («mi cuenta en dólares» sin cuenta en dólares), la respuesta es `no_information` con un mensaje fijo que lo dice. Una identidad sin cuentas recibe `no_information` con el mensaje fijo «no tienes cuentas registradas».
- **Selección de cuenta y ambigüedad** (REQ-ACC-002, REQ-ACC-005): sin selector se usan todas las cuentas del cliente (saldo de cada una; movimientos de todas, sumas por moneda). Con selector, si coincide más de una cuenta se pide precisión (`needs_clarification`) con un mensaje que nombra las candidatas por tipo, moneda y número enmascarado, sin saldos. No hay conversión entre monedas (fuera de alcance).
- **Período** (REQ-ACC-003, REQ-ACC-005): el intérprete devuelve una `PeriodSpec` (`none`, `this_month`, `last_month`, `this_week`, `last_week`, `last_n_days(n)`, `month(año?, mes)`, `range(inicio, fin)`, `unparseable`); las fechas las calcula siempre el dominio con la fecha de referencia, nunca el modelo. Intervalos cerrados por ambos extremos; «este mes» = del día 1 a la fecha de referencia; semanas ISO de lunes a domingo; `last_n_days(n)` = de referencia − (n − 1) a referencia; un mes sin año es el más reciente que no empieza después de la referencia; `none` = últimos 30 días y la respuesta lo indica con una frase fija del dominio añadida al texto; `unparseable` → `needs_clarification`. El contrato fija los límites de `n` y los casos borde.
- **Filtros y resumen** (REQ-ACC-003): el repositorio devuelve los movimientos del cliente, de las cuentas elegidas y del intervalo; el dominio aplica la categoría (igualdad sobre el conjunto cerrado), el comercio o concepto (inclusión sobre texto normalizado sin tildes ni mayúsculas) y, para la operación de gasto, solo cargos (importe negativo). El resumen lista como máximo 20 movimientos en el orden del repositorio, informa el total y suma todos los que cumplen, por moneda, en `Decimal`.
- **Redacción y validación de importes** (REQ-ACC-006, RN-04; ADR-19): el redactor recibe la pregunta y `AccountData` con los importes ya formateados por el dominio (`S/ 1,234.50`, `US$ 80.00`), números de cuenta enmascarados y sin `customer_id`. El dominio extrae del texto devuelto todo importe (número con marca de moneda —`S/`, `US$`, `$`, `PEN`, `USD`, «soles», «dólares»— o con exactamente dos decimales; acepta coma o punto como separador decimal) y comprueba que cada uno, en valor absoluto, esté entre los importes de `AccountData` (saldos, importes listados y sumas) y, si lleva marca de moneda, que el par importe–moneda también esté. Si alguno no está, la respuesta es `degraded` con motivo `unverified_amount` y no se devuelven ni el texto ni los datos. Los números sin marca de moneda ni dos decimales (días, conteos, fechas) no son importes. `AccountData` se devuelve tal como salió del repositorio y del resumen, nunca reconstruido desde el texto.
- **Respuestas sin redacción**: `not_permitted`, `needs_clarification`, `no_information` y `out_of_scope` de la rama de cuentas usan mensajes del dominio (`domain/messages.py`), sin llamada de redacción y con `account_data` nulo.

### Fecha de referencia (REQ-ACC-003)

- `BAP_ACCOUNTS_REFERENCE_DATE` (fecha ISO) fija la fecha de referencia de los períodos relativos. Sin valor, se usa la de los datos cargados (`AccountRepository.reference_date()`, la mayor `balance_as_of`). Nunca se usa el reloj de pared: con datos ficticios de tres meses, «este mes» según el calendario real dejaría de tener movimientos, y las pruebas dejarían de ser deterministas (NFR-001). `bootstrap` pasa al caso de uso la fecha configurada (o ninguna); si no la hay, la rama de cuentas la pide al repositorio. La aplicación no lee el entorno.

### Observabilidad (REQ-PLT-004, OBJ-04, DEC-03)

- `bootstrap` llama a `logfire.configure(send_to_logfire="if-token-present")`: con `LOGFIRE_TOKEN` en el entorno exporta a Logfire; sin él, las trazas quedan en consola/local. Instrumenta FastAPI y Pydantic AI con la integración de `logfire`; la aplicación emite sus tramos a través del puerto `Telemetry`, implementado con la API estándar de OpenTelemetry, así que otro destino OTLP es configuración (DEC-03).
- Tramos por petición: `POST /v1/questions` (servidor HTTP) → `answer_question` → rama RAG: `rag.embed_query`, `rag.retrieve`, `llm.generate`; rama de cuentas: `llm.interpret`, `accounts.query` (uno por cada llamada al repositorio), `llm.compose`. Cada tramo aparece solo si su paso se ejecuta.
- Atributos obligatorios del tramo `answer_question`: `bank_agent.route` (`rag` | `accounts` | `unavailable` | `mixed`), `bank_agent.outcome` (`answered` | `no_information` | `out_of_scope` | `needs_clarification` | `not_permitted` | `degraded`), `bank_agent.degraded_reason` (si aplica), `bank_agent.latency_ms`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` (sumados de embeddings y generación; 0 si no hubo llamadas), `bank_agent.cost_usd`, `bank_agent.model_calls`, `gen_ai.provider.name`. Tramo `rag.retrieve`: `bank_agent.rag.k`, `bank_agent.rag.min_score`, `bank_agent.rag.candidates`, `bank_agent.rag.chunks_used`, `bank_agent.rag.scores` (lista de puntuaciones de los candidatos, en orden), `bank_agent.rag.chunk_ids`. Tramo `accounts.query` (REQ-PLT-004): `bank_agent.accounts.operation` (`list_accounts` | `list_movements`) y `bank_agent.accounts.records` (número de registros devueltos por el repositorio) y nada más: ni importes, ni números o identificadores de cuenta, ni `customer_id`, ni fechas del período, ni filtros de comercio. Tramo `llm.interpret`: `bank_agent.accounts.query_operation` (`balance` | `movements` | `spending` | `unavailable` | `not_understood`) y `bank_agent.accounts.period_kind` (el tipo de `PeriodSpec`, sin fechas). Se usan las convenciones semánticas GenAI de OpenTelemetry donde existen.
- `trace_id` de la respuesta = identificador de la traza OTel activa (32 hex), presente aunque no haya exportador remoto.
- Contenido: por defecto no se registran ni la pregunta, ni la respuesta, ni el `customer_id` (`BAP_TELEMETRY_CAPTURE_CONTENT=false`; también en la instrumentación de Pydantic AI). Ver DP-03. Qué pasa con las respuestas de cuentas (que llevan importes) cuando esa variable vale `true` es DP-11; hasta su decisión, el contrato usa la recomendación: los agentes de cuentas de Pydantic AI se crean con instrumentación sin contenido y `bank_agent.answer` no se registra en la ruta `accounts`.
- Costo: `CostEstimator` multiplica tokens por la tabla de precios versionada `config/model_prices.toml` (USD por millón de tokens, entrada y salida, por `model_id`). Los modelos falsos tienen precios ficticios distintos de cero, documentados como tales, para que el límite de costo sea comprobable sin red.

### Configuración por entorno

`bootstrap.Settings` (pydantic-settings) lee variables de entorno y, en local, un `.env` no versionado; `.env.example` versionado lista todas sin valores secretos. Al arrancar (servicio o CLI) se valida todo; si falta algo, el proceso termina con código ≠ 0 y un mensaje que nombra la variable y nunca imprime valores (REQ-PLT-002).

| Variable | Valor por defecto | Significado |
|---|---|---|
| `BAP_MODEL_PROVIDER` | `fake` | `fake` u `openai`; elige generador y embedder a la vez (REQ-PLT-002) |
| `OPENAI_API_KEY` | — (secreto) | Obligatoria solo con `openai` |
| `BAP_OPENAI_CHAT_MODEL` | ver DP-01 | Modelo de generación de OpenAI |
| `BAP_OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` (ver DP-01) | Modelo de embeddings de OpenAI |
| `BAP_RAG_TOP_K` | `4` | k de REQ-RAG-003; entero 1..20 |
| `BAP_RAG_MIN_SCORE` | por embedder; el contrato fija el valor calibrado con la evaluación | Umbral de similitud, -1..1 |
| `BAP_LIMIT_MAX_DURATION_S` | `20` (`openai`), `5` (`fake`) | Tiempo máximo por petición |
| `BAP_LIMIT_MAX_MODEL_CALLS` | `4` | Llamadas a modelo por petición |
| `BAP_LIMIT_MAX_COST_USD` | ver DP-02 | Costo máximo por petición |
| `BAP_MAX_OUTPUT_TOKENS` | `400` | Tope de tokens de salida de la generación |
| `BAP_KB_DIR` | `data/kb` | Base documental |
| `BAP_INDEX_DIR` | `var/index` | Directorio de índices (no versionado) |
| `BAP_PRICES_FILE` | `config/model_prices.toml` | Tabla de precios |
| `BAP_ACCOUNTS_DATA_DIR` | `data/accounts` | Datos ficticios de cuentas (CSV) que lee `load-accounts` |
| `BAP_ACCOUNTS_DB` | `var/accounts/accounts.sqlite` | Base de cuentas cargada (no versionada) |
| `BAP_ACCOUNTS_REFERENCE_DATE` | vacía → la de los datos cargados | Fecha de referencia de los períodos relativos (ISO 8601, `AAAA-MM-DD`) |
| `BAP_TELEMETRY_CAPTURE_CONTENT` | `false` | Registrar pregunta y respuesta en trazas (DP-03) |
| `LOGFIRE_TOKEN` | — (secreto, opcional) | Con valor, exporta a Logfire |
| `BAP_PORT` | `8000 + FACTORY_SLOT` | Puerto HTTP |

El servicio carga el índice en memoria al arrancar y falla al arrancar si no existe o si su `embedder_id` no coincide con el del proveedor configurado, con un mensaje que indica ejecutar `bank-agent index`. Tras reindexar se reinicia el servicio (en C1 no hay recarga en caliente). Del mismo modo, desde C2 el servicio abre la base de cuentas en solo lectura al arrancar y falla al arrancar si no existe, con un mensaje que indica ejecutar `bank-agent load-accounts`; tras recargar datos distintos se reinicia el servicio. El tope de 20 movimientos listados y los 30 días por defecto son reglas de REQ-ACC-003 y viven como constantes del dominio, no como configuración.

## Modelo de datos

```mermaid
classDiagram
  class QuestionRequestDTO {
    customer_id: str
    question: str
  }
  class AnswerResponseDTO {
    answer: str
    status: str
    sources: SourceDTO[]
    account_data: AccountDataDTO?
    trace_id: str
  }
  class AccountDataDTO {
    kind: str
    reference_date: date
    balances: BalanceDTO[]
    period: PeriodDTO?
    filters: FiltersDTO
    movements: MovementDTO[]
    movements_total: int
    totals: MoneyDTO[]
  }
  class SourceDTO {
    document_id: str
    document_title: str
    section: str
  }
  class QuestionRequest {
    customer_id: CustomerId
    question: str
  }
  class AnswerResult {
    answer: Answer
    route: Route
    retrieval: RetrievalReport?
    account_report: AccountReport?
    usage: TokenUsage
    cost_usd: Decimal
    model_calls: int
    degraded_reason: DegradedReason?
  }
  class Answer {
    text: str
    status: AnswerStatus
    sources: Source[]
    account_data: AccountData?
  }
  class AccountReport {
    query: AccountQuery
    period: DateRange?
    account_ids: str[]
    repository_calls: str[]
  }
  class AccountQuery {
    operation: QueryOperation
    selector: AccountSelector
    period: PeriodSpec
    category: MovementCategory?
    merchant: str?
    third_party: bool
  }
  class AccountData {
    kind: QueryOperation
    reference_date: date
    balances: AccountBalance[]
    period: DateRange?
    movements: Movement[]
    movements_total: int
    totals: Money[]
  }
  class Account {
    account_id: str
    customer_id: str
    number: str
    account_type: AccountType
    currency: Currency
    available_balance: Money
    balance_as_of: date
  }
  class Movement {
    movement_id: str
    account_id: str
    booked_on: date
    amount: Money
    description: str
    category: MovementCategory
  }
  class Money {
    amount: Decimal
    currency: Currency
  }
  class Source {
    document_id: str
    document_title: str
    section: str
  }
  class RetrievalReport {
    k: int
    min_score: float
    candidates: RetrievedChunk[]
    used: RetrievedChunk[]
  }
  class RetrievedChunk {
    chunk: Chunk
    score: float
  }
  class Chunk {
    chunk_id: str
    document_id: str
    document_title: str
    section: str
    ordinal: int
    text: str
  }
  class Document {
    document_id: str
    title: str
    sections: Section[]
    content_hash: str
  }
  QuestionRequestDTO ..> QuestionRequest : mapea
  AnswerResult ..> AnswerResponseDTO : mapea answer + trace_id
  AnswerResult --> Answer
  AnswerResult --> RetrievalReport
  AnswerResult --> AccountReport
  AccountReport --> AccountQuery
  Answer --> Source
  Answer --> AccountData
  AccountData ..> AccountDataDTO : mapea
  AccountData --> Movement
  Account --> Money
  Movement --> Money
  Account "1" --> "*" Movement : account_id
  RetrievalReport --> RetrievedChunk
  RetrievedChunk --> Chunk
  Document --> Chunk : se fragmenta en
```

| Externo | Interno (dominio) | Significado |
|---|---|---|
| `customer_id` | `QuestionRequest.customer_id` | Identidad del cliente que envía el canal; desde C2 es el único filtro de acceso a datos de cuenta (primer argumento de `AccountRepository`) |
| `question` | `QuestionRequest.question` | Pregunta en lenguaje natural |
| `answer` | `Answer.text` | Texto de respuesta o mensaje fijo de `no_information`, `out_of_scope`, `needs_clarification`, `not_permitted` o `degraded` |
| `status` | `AnswerStatus` | `answered`, `no_information`, `out_of_scope`, `needs_clarification`, `not_permitted`, `degraded`; extensible (C3 añadirá estados de confirmación) |
| `sources[]` | `Answer.sources` | Fuentes citadas y válidas; vacía salvo con `answered` de la ruta `rag` |
| `account_data` | `Answer.account_data` | Datos de cuenta usados, tal como los dio el repositorio y los resumió el dominio; `null` salvo con `answered` de la ruta `accounts` (REQ-PLT-001, REQ-ACC-006). `sources` y `account_data` nunca van llenos a la vez |
| `account_data.kind` | `AccountData.kind` | `balance`, `movements` o `spending` |
| `account_data.reference_date` | `AccountData.reference_date` | Fecha de referencia usada |
| `account_data.balances[]` | `AccountData.balances` | Por cuenta: `account` (número enmascarado, ver DP-09), `account_type`, `currency`, `available_balance` y `as_of` (fecha del dato, REQ-ACC-002) |
| `account_data.period` | `AccountData.period` | `{start, end, defaulted}` del intervalo usado; `null` en saldo |
| `account_data.filters` | `AccountQuery.category`, `merchant` | `{category, merchant}`, cada uno posiblemente `null` |
| `account_data.movements[]` | `AccountData.movements` | Hasta 20: `booked_on`, `description`, `category`, `amount` (con signo), `currency`, `account` (enmascarado) |
| `account_data.movements_total` | `AccountData.movements_total` | Número total de movimientos que cumplen, aunque se listen 20 |
| `account_data.totals[]` | `AccountData.totals` | Suma de todos los movimientos que cumplen, una entrada por moneda (`{currency, amount}`) |
| `trace_id` | — (contexto OTel) | Identificador de la traza para buscarla en Logfire |
| — | `AnswerResult.route`, `retrieval`, `account_report`, `usage`, `cost_usd`, `model_calls` | Solo para traza y evaluación; no se exponen en la API. `account_report` es lo que mide la evaluación F1 («consulta correcta con los filtros esperados», REQ-ACC-007) |

Los importes de la API son cadenas decimales con punto y exactamente dos decimales (`"-45.90"`), siempre junto a su `currency` ISO 4217; las fechas son ISO 8601 (`AAAA-MM-DD`). El formato con símbolo (`S/ 1,234.50`) solo se usa en el texto.

- Datos principales, propietario y ciclo de vida: la base documental (`data/kb/*.md`) y los datos ficticios de cuentas (`data/accounts/*.csv`) son fuentes versionadas en git, ficticias, mantenidas en el repo. El índice y la base de cuentas son derivados y reconstruibles en cualquier momento con `bank-agent index` y `bank-agent load-accounts`. Las preguntas y respuestas no se persisten (sin memoria de conversación).
- Persistencia, migraciones y retención: un archivo SQLite por embedder con tablas `meta` (embedder_id, dimensiones, versión de esquema), `documents` (document_id, content_hash) y `chunks` (chunk_id, document_id, título, sección, ordinal, texto, vector como BLOB float32). La base de cuentas es otro archivo SQLite (`BAP_ACCOUNTS_DB`) con tablas `meta` (versión de esquema, `content_hash`, fecha de referencia del conjunto), `accounts` (columnas del CSV; saldo en unidades mínimas como entero) y `movements` (columnas del CSV; importe en unidades mínimas como entero con signo; índice por `account_id, booked_on`); el adaptador los convierte a `Decimal` exactos y las sumas las hace el dominio. Sin migraciones: si cambia la versión de esquema, el archivo se borra y se recarga. `var/` no se versiona.
- Datos sensibles y controles aplicables: todos los datos son ficticios (RN-05). Secretos solo en entorno (NFR-002). Las trazas no registran contenido ni identidad por defecto, y los tramos de cuentas nunca registran importes, números de cuenta ni `customer_id`. Aunque sean ficticios, los saldos, movimientos y números de cuenta se tratan como datos personales: el servicio abre la base de cuentas en solo lectura y los números completos no salen del repositorio ni del dominio (DP-09).

## Ejecución local

- Un solo proceso por copia: `uv run bank-agent index`, `uv run bank-agent load-accounts` y después `uv run bank-agent serve` (uvicorn en `127.0.0.1:${BAP_PORT}`).
- `BAP_PORT` vale `8000 + FACTORY_SLOT` (0 en la copia principal, 1, 2… en cada worktree), así dos historias en paralelo no comparten puerto. `integration_check` usa `18000 + FACTORY_SLOT` para no chocar con un servicio de desarrollo abierto.
- No hay base de datos compartida: el índice vive en `var/index/` y la base de cuentas en `var/accounts/` de cada copia de trabajo, así que no colisionan entre worktrees.
- Sin `OPENAI_API_KEY` ni `LOGFIRE_TOKEN` todo funciona con el proveedor `fake` y trazas en consola.

### Cómo se verifica (targets de `scripts/factory-target.js`)

Los tres targets existen desde HU-001. Esta es la especificación que deben implementar; los cambia el agente dev en la historia, no este documento. Lo añadido para C2 está marcado «(C2)». Todos fuerzan `BAP_MODEL_PROVIDER=fake` y eliminan `OPENAI_API_KEY` y `LOGFIRE_TOKEN` del entorno del proceso hijo; fallan con el código del primer paso que falle.

| Target | Pasos (en orden) | Red | Qué detecta |
|---|---|---|---|
| `verify` | `uv sync --frozen` · `uv run ruff format --check .` · `uv run ruff check .` (incluye reglas `S` de seguridad) · `uv run mypy` (estricto) · `uv run lint-imports` (capas y RST-001) · `uv run detect-secrets-hook --baseline .secrets.baseline` sobre `git ls-files` (NFR-002) · `uv run pytest` con sockets bloqueados (`pytest-socket`) · `uv run python -m evals.f3 --provider fake` que escribe el informe en `var/evals/` y falla si no se genera o si el acierto en k queda bajo el mínimo que fije el contrato · (C2) `uv run python -m evals.f1 --provider fake`, igual, con el mínimo de acierto de consulta y de cifras que fije el contrato | No (NFR-001; requiere dependencias ya en la caché de uv) | Formato, estilo, tipos, dependencias prohibidas, secretos, regresiones funcionales, calidad de recuperación y de consultas de cuentas con el modelo falso |
| `integration_check` | Indexa con el CLI en un directorio temporal · (C2) carga los datos de cuentas con `bank-agent load-accounts` en ese directorio · arranca `bank-agent serve` como proceso real en `18000 + FACTORY_SLOT` · espera `GET /health` · comprueba `GET /openapi.json`, una pregunta respondida con fuentes y `trace_id` de 32 hex, una pregunta sin información, una fuera de ámbito y una petición inválida (422) · (C2) una pregunta de saldo con `account_data` cuyos importes coinciden con los CSV y una pregunta sobre una cuenta ajena con `not_permitted` · comprueba que el arranque con `BAP_MODEL_PROVIDER=openai` sin clave falla nombrando `OPENAI_API_KEY` · (C2) comprueba que el arranque sin base de cuentas falla nombrando `bank-agent load-accounts` · detiene el proceso | No (solo `127.0.0.1`) | Cableado real del proceso (CLI, `bootstrap`, uvicorn, índice y base de cuentas en disco) que la suite en proceso no ejercita |
| `build` | `uv lock --check` · `uv build` (wheel y sdist) · `uv run pip-audit` (sin exclusiones) | Sí (auditoría de dependencias) | Lock desincronizado, paquete no construible, dependencias con vulnerabilidades conocidas |

Fuera de los targets, manuales y con coste de Luis: `uv run python -m evals.f3 --provider openai` (REQ-PLT-005), `uv run python -m evals.f1 --provider openai` (REQ-ACC-007) y la revisión de la traza en Logfire (REQ-PLT-004).

### Evaluación F1 (REQ-ACC-007, DEC-04)

- `evals/f1.py` y `evals/f1_cases.yaml`, con la misma forma que F3 (ADR-13): llaman a `AnswerQuestion` construido por `bootstrap`, con los datos de `data/accounts` cargados por `LoadAccounts` en un `InMemoryAccountRepository` y la fecha de referencia fijada en el archivo de casos, así que no dependen de `var/`.
- Cada caso da `customer_id`, pregunta y lo esperado: estado, consulta (`operation`, cuentas elegidas, `DateRange` resuelto, categoría, comercio, o «ninguna llamada al repositorio» para ajena, ambigua y no interpretable) y cifras (saldos, `movements_total`, sumas por moneda).
- Evaluadores: «consulta correcta» compara `AnswerResult.account_report` con lo esperado; «cifras correctas» compara `account_data` con lo esperado (igualdad exacta de `Decimal`) y comprueba que los importes del texto estén en `account_data`; «estado correcto». Informe en `var/evals/f1-<proveedor>.json` con puntuación por caso y los dos aciertos agregados.
- Al menos 10 casos que cubran saldo, gasto por categoría y período, sin datos, ambigua y cuenta ajena (REQ-ACC-007); el contrato fija los casos y los mínimos para `fake`. Con `openai` no hay mínimos: el informe es para Luis.

## Estándares técnicos

Un archivo por dominio en la carpeta de estándares. Cada agente dev lee el de su dominio.

| Dominio | Archivo | Repositorios | Agentes |
|---|---|---|---|
| app (servicio Python: dominio, aplicación, adaptadores, CLI, evaluaciones) | [`docs/standards/app.md`](standards/app.md) | app | dev-app |

## Atributos de calidad

| Atributo | Escenario o umbral verificable | Componentes afectados | Evidencia |
|---|---|---|---|
| Seguridad / privacidad | Ningún secreto versionado; claves solo en entorno; arranque sin clave falla nombrando la variable sin valores; trazas sin contenido ni identidad por defecto | `bootstrap`, telemetría, repo | `detect-secrets` en `verify`; prueba de arranque en `integration_check` |
| Seguridad / privacidad | Dominio y aplicación sin frameworks ni SDK de modelos (RST-001) | `domain`, `application` | `lint-imports` en `verify` |
| Seguridad / privacidad | Toda llamada a `AccountRepository` lleva el `customer_id` del `QuestionRequest`; una pregunta sobre una cuenta o cliente ajeno recibe el mismo mensaje exista o no, sin datos de otro cliente (REQ-ACC-004, RN-01) | `application.account_query`, `adapters.outbound.accounts` | Prueba unitaria con repositorio doble que registra los argumentos; prueba de integración del adaptador SQLite con dos clientes; escenario de `integration_check` |
| Seguridad / privacidad | Ningún tramo `accounts.query` lleva importes, números ni identificadores de cuenta ni `customer_id` (REQ-PLT-004) | Telemetría, rama de cuentas | Prueba con `InMemorySpanExporter` que recorre los atributos de toda la traza de una pregunta de saldo |
| Corrección | Ningún importe del texto que no esté en `account_data`; si lo hay, respuesta degradada (REQ-ACC-006, RN-04) | Dominio (extracción de importes), rama de cuentas | Pruebas con `FakeAccountAnswerComposer` en modo `wrong_amount`; evaluador de cifras de F1 |
| Determinismo | Períodos relativos calculados sobre una fecha de referencia fija, nunca sobre el reloj de pared | Dominio (períodos), `bootstrap` | Pruebas de dominio de períodos; evaluación F1 con fecha fija |
| Determinismo | La suite completa pasa sin red ni clave, dos veces seguidas con el mismo resultado (NFR-001) | Adaptadores falsos, `RetrievalPolicy` (desempate por `chunk_id`), `HashingEmbedder` (hash estable, no `hash()` de Python) | Dos ejecuciones de `verify` |
| Rendimiento / capacidad | Con `fake`, una petición respondida en menos de 500 ms en local (elección técnica: la búsqueda es exacta sobre cientos de fragmentos) | Servicio | Prueba de integración con `FakeClock` desactivado (SUPUESTO para el contrato) |
| Disponibilidad / recuperación | Con proveedor lento o fallido, la respuesta degradada llega dentro de `max_duration` + 1 s y con HTTP 200 (REQ-PLT-003) | `AnswerQuestion`, adaptadores de modelos | Pruebas con `FakeAnswerGenerator` en modos `slow` y `error` |
| Observabilidad | 100 % de las respuestas, degradadas incluidas, con traza que tiene latencia, tokens, costo y, si hubo recuperación, el tramo con puntuaciones (OBJ-04) | Telemetría | Prueba con `InMemorySpanExporter` del SDK OTel |
| Recuperabilidad del índice | Borrar `var/index/` y reindexar reproduce el mismo índice | Indexación | Prueba de idempotencia |
| Recuperabilidad de la base de cuentas | Cargar dos veces, o borrar `var/accounts/` y recargar, da los mismos saldos y número de movimientos (REQ-ACC-001) | Carga de cuentas | Prueba de idempotencia de `LoadAccounts` con el adaptador SQLite |

## Decisiones de arquitectura

| ID | Decisión | Alternativas consideradas | Motivo | Consecuencias |
|---|---|---|---|---|
| ADR-01 | Monolito modular: un paquete `bank_agent` con servicio REST y CLI en el mismo proceso de despliegue (elección técnica reversible) | Servicio de indexación separado; microservicios | Un portafolio de C1 no justifica más de un contenedor; los límites viven en capas y puertos | gRPC (C5) se añade como otro adaptador de entrada sobre los mismos casos de uso |
| ADR-02 | Ports & adapters con `domain` y `application` en biblioteca estándar; puertos como `typing.Protocol` (decisión de Luis: PRD §5 «capa de modelos tras puertos» y RST-001; la extensión a «sin Pydantic en el dominio» es elección técnica) | Dominio con modelos Pydantic | RST-001 y cambio de proveedor como configuración (OBJ-02); un dominio sin dependencias se prueba sin red | Mapeo explícito DTO ↔ dominio en los adaptadores |
| ADR-03 | Almacén vectorial: archivo SQLite (stdlib) con búsqueda exacta por coseno en numpy (elección técnica reversible) | Chroma; Qdrant en modo local; LanceDB; FAISS; `InMemoryVectorStore` de LangChain | Sin servicio externo ni dependencias nativas pesadas; exacto y por tanto determinista; transaccional, lo que hace trivial la sustitución por documento; inspeccionable con cualquier cliente SQLite | Escala a miles de fragmentos, no a millones; el salto a Qdrant o pgvector es otro adaptador de `VectorIndex` |
| ADR-04 | Embeddings: `HashingEmbedder` determinista (512 dimensiones) para `fake`; `text-embedding-3-small` para `openai` (elección técnica; el modelo concreto queda en DP-01 por coste) | Modelo local (sentence-transformers) para `fake`; embeddings aleatorios con semilla | El hashing léxico es determinista entre plataformas, no descarga pesos y aun así recupera por coincidencia de términos, lo que permite probar top-k y umbral con significado | El umbral y la calidad del modelo falso no representan los de OpenAI; por eso el umbral es por embedder y la evaluación se corre en ambos |
| ADR-05 | Fragmentación por encabezados Markdown con `langchain-text-splitters` y subdivisión por tamaño (elección técnica reversible) | Ventana fija de tokens; fragmentación semántica | La sección es la unidad de cita (REQ-RAG-004); la biblioteca es determinista y es el uso justificado de LangChain en C1 | La base documental debe escribirse con `#` título y `##` secciones |
| ADR-06 | Indexación idempotente por `content_hash` de documento y `chunk_id` estable; un índice por embedder (elección técnica reversible) | Reindexado completo cada vez; upsert por fragmento | Cumple REQ-RAG-002 sin llamadas innecesarias al embedder (coste con OpenAI) | Cambiar de modelo de embeddings exige reindexar |
| ADR-07 | En C1 el flujo es un caso de uso secuencial, sin LangGraph (elección técnica reversible) | Grafo LangGraph desde C1 | C1 no tiene herramientas, ramas con estado ni confirmación humana; LangGraph aporta valor en C2–C3 (enrutado a herramientas, `interrupt` para RN-02) | En C2 se introduce un puerto de orquestación del agente implementado con LangGraph en `adapters`; `AnswerQuestion` pasa a ser una rama del grafo. **Consecuencia sustituida por ADR-17 (v0.3)**: C2 sigue sin LangGraph; entra en C3 |
| ADR-08 | Generación con Pydantic AI y salida estructurada (`has_answer`, `cited_chunk_ids`, texto); la aplicación valida las citas (elección técnica reversible sobre DEC-01) | Texto libre con citas parseadas; LangChain como capa de modelo | Salida tipada y validable; instrumentación OTel nativa compatible con Logfire (DEC-03) | Un modelo que no respete el esquema termina en `provider_error` → degradada |
| ADR-09 | Ámbito de C1 por regla determinista en el dominio (elección técnica reversible) | Clasificación con el modelo | Sin coste, sin red, comprobable con la suite; F1–F2 no existen todavía | Riesgo de falsos positivos/negativos en frases no previstas; C2 lo sustituye por el enrutado del grafo. **Consecuencia sustituida por ADR-16 (v0.3)**: la regla se amplía a cuatro rutas y sigue siendo determinista |
| ADR-10 | Límites de tiempo, llamadas y costo aplicados en la aplicación, con estimación de costo previa a la llamada y sin reintentos (`max_retries=0`) (elección técnica reversible sobre REQ-PLT-003) | Límites solo en el cliente HTTP; reintentos del SDK por defecto | El costo no puede superarse si se comprueba antes; los reintentos implícitos del SDK ocultarían el comportamiento de C4 | Reintentos, fallback y circuit breaker entran en C4 como decoradores de los puertos de modelo |
| ADR-11 | Telemetría con API OpenTelemetry tras el puerto `Telemetry`, SDK configurado por `logfire` con `send_to_logfire="if-token-present"`; contenido no capturado por defecto (destino: decisión de Luis, DEC-03; el resto, elección técnica) | Solo instrumentación automática de Logfire; logs estructurados sin trazas | Las puntuaciones de recuperación necesitan tramos propios; OTel estándar mantiene el destino como configuración | Otro destino es cambiar exportador; DP-03 decide si se captura contenido |
| ADR-12 | Proveedores `fake` y `openai` elegidos por una sola variable (proveedor OpenAI: decisión de Luis, DEC-01; la variable única, elección técnica) | Variables separadas para generación y embeddings | REQ-PLT-002 los trata juntos; menos combinaciones que probar | Azure OpenAI (aplazado en DEC-01) será otro valor de la variable |
| ADR-13 | Evaluación con Pydantic Evals en `evals/`, llamando al caso de uso, no a HTTP (herramienta: decisión de Luis, DEC-04; ubicación y forma, elección técnica) | Evaluar a través de la API | El caso de uso expone `RetrievalReport`, necesario para medir el acierto en k, que la API no publica | La API no se contamina con datos internos de recuperación |
| ADR-14 | API REST con versión en la ruta (`/v1`), identidad del cliente en el cuerpo, estados de negocio como HTTP 200 con `status` (elección técnica reversible) | Identidad en cabecera; degradada como 503 | Un mismo modelo de mensaje sirve para REST y para el futuro `.proto` (C5); la respuesta degradada es una respuesta definida, no un error del canal | Los integradores leen `status`; cambiar a cabecera sería versión `/v2` |
| ADR-15 | Dependencias sin vulnerabilidades conocidas: `pydantic-ai-slim[openai]` ≥ 1.107.7, < 2; `pydantic-evals` a la par; `openai` ≥ 2.29, < 3; `opentelemetry-api` y `opentelemetry-sdk` ≥ 1.45.2 sin tope, como suelo en `[tool.uv] constraint-dependencies`; `pip-audit` sin exclusiones (elección técnica reversible; motivo: la auditoría de `build` falló el 2026-12-20 con `pydantic-ai-slim` 1.30.1, `opentelemetry-api` 1.43.0 y `orjson` 3.13.0) | (a) Pydantic AI 2.x (≥ 2.53, sin vulnerabilidades conocidas): exige `openai` 3.x, que usa `httpx2` en lugar de `httpx`, y cambia la superficie de los adaptadores; (b) mantener `pydantic-ai-slim` 1.30 y `openai` < 2: sus vulnerabilidades tienen corrección publicada; (c) excluir de `pip-audit` con `--ignore-vuln` las vulnerabilidades sin corrección de dependencias transitivas (las 4 de `orjson`): innecesario, porque el lock actualizado ya no contiene `orjson` (`langsmith` ≥ 0.16.11 lo sustituye por `meteorjson`); (d) sustituir `langchain-text-splitters` (ADR-05) por un fragmentador propio para sacar `orjson`: reescribe código probado, cambia los `chunk_id` (reindexar) y elimina el uso justificado de LangChain en C1; (e) bloquear el `build` hasta que `orjson` publique corrección: sin fecha | Es la menor ruptura que deja corregidas las vulnerabilidades: la línea 1.x sigue recibiendo correcciones (1.107.12, publicada el 2026-12-09) y mantiene `openai` 2.x con `httpx`. El extra `openai` de `pydantic-ai-slim` 1.107.x exige `openai>=2.29.0` sin tope (metadatos de PyPI). Desde 1.107.7 Pydantic AI ya no importa `opentelemetry._events`, así que sobra el tope `opentelemetry-api<1.44` que se añadió a `pyproject.toml` durante la implementación (no figuraba en la versión 0.1 de estos documentos). Comprobado por el Lead el 2026-12-20 en una copia aparte (lock de prueba y `pip-audit`): `uv lock` con estos rangos resuelve `pydantic-ai-slim` y `pydantic-evals` 1.107.12, `openai` 2.54.0, `opentelemetry-api` 1.46.2 y `langsmith` 0.18.0, sin `orjson`; `pip-audit` sobre el export devuelve «No known vulnerabilities found» | Los adaptadores de OpenAI se adaptan a la API de Pydantic AI 1.107 (`retries` sustituye a `output_retries`); `pydantic-evals` sube a la misma versión que Pydantic AI; una vulnerabilidad sin corrección publicada se trata con un `architecture-change`; cuando la línea 1.x deje de recibir correcciones, el paso a 2.x y `openai` 3.x es otro `architecture-change` |
| ADR-16 | Ruta de la pregunta por la misma regla determinista del dominio (`ScopePolicy`), ampliada a cuatro rutas: `rag`, `accounts`, `unavailable`, `mixed` (elección técnica reversible; sustituye la consecuencia de ADR-09) | (a) Clasificación con el modelo antes de cada pregunta; (b) grafo LangGraph con un nodo enrutador; (c) un único agente que decide entre RAG y cuentas | Las preguntas de C1 conservan su ruta, sus 2 llamadas y su costo (no se añade una llamada de clasificación a cada pregunta); sin red ni coste en la suite; comprobable con escenarios literales. El intérprete de cuentas actúa como segunda barrera: si una pregunta enrutada a cuentas resulta ser una operación o no se entiende, devuelve `unavailable` o `not_understood` | Frases no previstas pueden ir a la ruta equivocada (riesgo heredado de ADR-09); las preguntas mixtas se detectan solo por vocabulario. Cambiar a clasificación con modelo es cambiar la implementación de la regla, no los puertos |
| ADR-17 | Rama de cuentas como secuencia fija «interpretar → consultar → redactar», orquestada por la aplicación, con dos puertos de modelo (`AccountQueryInterpreter`, `AccountAnswerComposer`) sobre Pydantic AI con salida estructurada; sin LangGraph ni bucle de herramientas en C2 (elección técnica reversible; sustituye la consecuencia de ADR-07; ver DP-10) | (a) Agente de Pydantic AI con herramientas `consultar_saldo` / `consultar_movimientos` y la identidad en `deps`: el modelo decide cuántas llamadas hace, el presupuesto por llamada (ADR-10) no puede comprobarse antes de cada una y la herramienta tendría que ejecutar el repositorio desde un adaptador de modelos (rompe la independencia de adaptadores) o llamar de vuelta a la aplicación; (b) grafo LangGraph con nodos interpretar/consultar/redactar: añade una dependencia y su árbol transitivo sin cambiar el comportamiento, porque C2 no tiene estado entre turnos ni confirmación humana; (c) respuesta por plantilla sin modelo de redacción: más barata y sin riesgo de importes inventados, pero deja sin objeto el caso que REQ-ACC-006 protege | Cada llamada pasa por el presupuesto, el tiempo y el costo de la petición como en C1; la identidad la pone la aplicación, no el modelo; el `fake` es determinista y cubre todos los caminos; ninguna dependencia nueva (Pydantic AI ya está en el lock). La salida estructurada de Pydantic AI usa por debajo la llamada a herramientas del proveedor, así que el patrón de «function calling» queda ejercitado | Una pregunta de cuentas cuesta como máximo 2 llamadas; no hay repreguntas del modelo al repositorio (si falta un dato, se pide precisión). LangGraph y el agente con herramientas entran en C3, donde `interrupt` y el estado de conversación sí aportan (RN-02) |
| ADR-18 | Datos ficticios de cuentas en CSV versionados, cargados por `bank-agent load-accounts` a un archivo SQLite propio, abierto en solo lectura por el servicio (elección técnica reversible) | (a) Leer los CSV en memoria al arrancar, sin base: no cumple «se carga por un comando del operador» (REQ-ACC-001) y no ejercita un repositorio con consultas filtradas; (b) JSON o YAML: menos legible para 60+ filas, YAML no es dependencia de ejecución declarada; (c) tablas de cuentas dentro del archivo del índice vectorial: ese archivo es uno por embedder y se borra al cambiar de esquema o de modelo; (d) PostgreSQL u otro servidor: rompe «sin servidor que levantar» (ADR-01) | `csv` y `sqlite3` son biblioteca estándar: ninguna dependencia nueva; mismo patrón operativo que el índice (comando idempotente, archivo derivado en `var/`, reconstruible); el `WHERE customer_id = ?` hace visible y comprobable RN-01 en el adaptador; importes en enteros de unidades mínimas evitan errores de coma flotante | El servicio no arranca sin base de cuentas (mensaje que nombra el comando); README e `integration_check` añaden el paso de carga; un core real sería otro adaptador del mismo puerto |
| ADR-19 | Importes del texto validados contra los datos en el dominio, con extracción por patrón y comparación exacta en `Decimal`; si alguno no coincide, respuesta degradada `unverified_amount` (elección técnica reversible sobre REQ-ACC-006) | (a) Pedir al modelo marcadores (`{{A1}}`) que la aplicación sustituye: el texto no puede llevar importes inventados, pero la validación sigue haciendo falta para números escritos sin marcador y el prompt es más frágil; (b) validar con otra llamada al modelo: coste y no determinismo; (c) no validar y confiar en el prompt: incumple REQ-ACC-006 | Determinista y sin coste; la misma regla vale para `fake` y `openai`; el redactor recibe los importes ya formateados por el dominio, así que copiarlos es lo natural | Un importe escrito sin marca de moneda ni dos decimales («gastaste 245») no se detecta; el contrato fija los formatos que cuentan como importe y sus escenarios. Falsos positivos (un número legítimo con dos decimales que no es importe) degradan la respuesta: preferible a afirmar una cifra no respaldada (RN-04) |
| ADR-20 | Períodos relativos resueltos en el dominio sobre una fecha de referencia configurable o, por defecto, la de los datos cargados; el modelo solo clasifica el período (`PeriodSpec`), nunca calcula fechas (elección técnica reversible sobre REQ-ACC-003) | (a) Fecha del sistema: los datos ficticios caducan y la suite deja de ser determinista; (b) que el modelo devuelva las fechas: errores de calendario no detectables, distinto entre proveedores | Determinismo (NFR-001), mismas fechas con `fake` y `openai`, casos borde (semanas ISO, meses sin año) comprobables en pruebas de dominio | El contrato fija las reglas de borde; un período que el modelo no sabe clasificar pide precisión (REQ-ACC-005) |
| ADR-21 | API: `account_data` opcional en la respuesta de `POST /v1/questions`, estados nuevos `needs_clarification` y `not_permitted`, importes como cadena decimal con su moneda (elección técnica reversible sobre REQ-PLT-001) | (a) Endpoint aparte para cuentas (`/v1/accounts/...`): el canal tendría que decidir la ruta, que es justo lo que hace el agente; (b) reutilizar `out_of_scope` para ajena y ambigua: el canal no podría distinguir «no permitido» de «pide precisión»; (c) importes como número JSON: pérdida de precisión en clientes que usan coma flotante | Cambio compatible según los estándares (campo y valores de enumeración nuevos en `/v1`); un mismo mensaje sirve a REST y al `.proto` de C5; `sources` y `account_data` son excluyentes y su presencia depende de `status` | Los consumidores deben ignorar valores de `status` desconocidos (ya exigido); el cliente C# de C5 mapea importes a `decimal` |

## Riesgos y evolución

- Riesgos y mitigaciones:
  - Calidad del modelo falso: el embedder léxico puede no recuperar la sección esperada para preguntas parafraseadas, o superar el umbral con términos genéricos («seguro»). Mitigación: el contrato fija preguntas y umbral calibrados con la evaluación; la base documental se escribe con vocabulario explícito por sección.
  - `ScopePolicy` por reglas puede confundir «¿cómo abro un reclamo?» (procedimiento) con «quiero abrir un reclamo» (operación). Mitigación: el contrato debe incluir ambos como escenarios.
  - El modelo real puede citar fragmentos no recuperados o ignorar el esquema. Mitigación: validación de citas y salida estructurada; ante la duda, «sin información» o degradada.
  - Los precios de OpenAI cambian; la tabla versionada puede quedar desactualizada y el límite de costo ser impreciso. Mitigación: tabla con fecha de revisión en `config/model_prices.toml`; actualizarla es operación, no código.
  - La base documental la redacta un agente: riesgo de nombres de entidades o personas reales (REQ-RAG-001). Mitigación: nombre ficticio del banco decidido por Luis (DP-04) y revisión de nombres en el contrato.
  - `uv` no está instalado en esta máquina (comprobado el 2026-12-07): ningún target puede ejecutarse hasta instalarlo.
  - Vulnerabilidades publicadas después de fijar el lock: `build` vuelve a fallar sin cambio de código (ADR-15). Mitigación: actualizar dentro de los rangos de los estándares; si la corrección queda fuera de ellos, `architecture-change`.
  - `langsmith` (arrastrado por `langchain-text-splitters` → `langchain-core`) depende de `meteorjson` desde 0.16.11: un paquete nuevo (3.13.0, única versión, publicada el 2026-12-09) sin historial en las bases de vulnerabilidades que consulta `pip-audit`. Mitigación observada el 2026-12-20: la versión 3.13.0 tiene atestación de PyPI (publicador de confianza GitHub `trailofbits/meteorjson`, workflow `artifact.yaml`); ningún módulo de `bank_agent` lo importa directamente. Se aplica la regla de paquetes transitivos nuevos de los estándares («Seguridad»).
  - Fin de mantenimiento de Pydantic AI 1.x: si una vulnerabilidad solo se corrige en 2.x, ADR-15 exige migrar a 2.x y `openai` 3.x (cambio de `httpx` a `httpx2` en los adaptadores).
  - Ruta equivocada en C2: «¿cómo veo mis movimientos?» (procedimiento) frente a «¿cuáles son mis movimientos?» (datos), o «¿cuál es el saldo mínimo de la cuenta de ahorros?» (producto, caso 12 de F3) frente a «¿cuál es mi saldo?». Mitigación: la regla de datos propios exige posesivo o primera persona; el contrato incluye estos pares como escenarios y los casos de F3 deben seguir pasando sin cambios.
  - El intérprete real puede devolver un selector o un período distinto del pretendido (p. ej. «el mes pasado» con la referencia en día 1). Mitigación: el dominio calcula las fechas; F1 mide «consulta correcta» con OpenAI; ante duda, `needs_clarification`.
  - Validación de importes: falsos negativos con formatos no previstos y falsos positivos con números de dos decimales que no son importes (ADR-19). Mitigación: el redactor recibe importes ya formateados y el prompt pide copiarlos tal cual; el contrato fija formatos y escenarios.
  - Cambio visible en C1: el texto fijo de `out_of_scope` cambia (ahora ofrece saldo y movimientos) y el servicio exige la base de cuentas para arrancar. Las pruebas y escenarios de HU-001 que comparan ese texto o el arranque deben actualizarse en el contrato de HU-002.
  - Envío de datos de cuenta a OpenAI y captura de contenido en trazas: dependen de DP-08 y DP-11; con `fake` no sale nada del proceso.
  - Calidad del `fake`: el analizador por reglas solo entiende el vocabulario que el contrato fija; no representa la comprensión del modelo real. Mitigación: F1 se corre en ambos proveedores, como F3 (ADR-04).
- Compatibilidad y estrategia de migración: la API se versiona en la ruta; añadir campos de respuesta o valores de `status` es compatible (los consumidores deben ignorar campos desconocidos), quitar o renombrar exige `/v2`. El índice no se migra: se reconstruye.
- Puntos de extensión hacia C3–C5 (no se construyen en C2):
  - C2 (movimientos y saldo, F1): diseñado en la versión 0.3 con `AccountRepository` y sus adaptadores, la ruta ampliada de `ScopePolicy` (ADR-16) y la rama de cuentas (ADR-17); RN-01 aplicado en la aplicación con el `customer_id`.
  - C3 (reclamo, F2): estado de conversación persistente e `interrupt` de LangGraph para la confirmación (RN-02); clave de idempotencia por petición del canal. Es el corte donde entran LangGraph y, si aporta, el agente con herramientas (ADR-17); el reclamo sobre un movimiento reutiliza `AccountRepository` para comprobar que el movimiento es del cliente, y añade un puerto de escritura propio (el repositorio de cuentas sigue siendo de solo lectura).
  - C4 (resiliencia): decoradores de `AnswerGenerator` y `Embedder` para reintentos con backoff, circuit breaker, fallback entre modelos, rate limit y caché semántica (sobre `VectorIndex` o un puerto propio); streaming como operación nueva del puerto.
  - C5 (entrega): adaptador gRPC sobre los mismos casos de uso, SDK Python con semver y cliente C# generado desde el `.proto`; imagen de contenedor.
- Cambios futuros explícitamente fuera de alcance: búsqueda híbrida y reranking, memoria de conversación, recarga del índice o de la base de cuentas en caliente, interfaz de usuario, despliegue productivo. De HU-002: preguntas que mezclan cuentas y productos (se pide hacerlas por separado), conversión entre monedas, extractos descargables, autenticación real y operaciones que mueven dinero.

## Decisiones pendientes

Requieren a Luis porque afectan a su coste, a sus datos o a lo que se envía a un servicio externo con su cuenta. Mientras no decida, el contrato usa la recomendación y la marca como supuesto.

| ID | Pregunta | Alternativas e impacto | Recomendación |
|---|---|---|---|
| DP-01 | ¿Qué modelos de OpenAI se usan por defecto? | Generación: (a) el modelo de la gama «mini» vigente de OpenAI, céntimos por cientos de preguntas; (b) el modelo general vigente, de 5 a 15 veces más caro, mejor redacción. Embeddings: (a) `text-embedding-3-small`, coste de indexar la base inferior a un céntimo; (b) `text-embedding-3-large`, unas 6 veces más caro y mejor recuperación | (a) y (a): suficientes para una base de una docena de documentos y para el informe de evaluación; ambos son configuración |
| DP-02 | ¿Cuál es el costo máximo por petición con OpenAI? | (a) 0,01 USD: holgado para una pregunta con 4 fragmentos y 400 tokens de salida con modelo mini; (b) 0,002 USD: más ajustado, puede degradar con modelos mayores; (c) sin límite por defecto: incumple el espíritu de REQ-PLT-003 | (a) 0,01 USD por petición |
| DP-03 | ¿Se envía el texto de preguntas y respuestas a Logfire? | (a) No por defecto, activable con `BAP_TELEMETRY_CAPTURE_CONTENT=true`; (b) sí siempre: más útil para depurar, pero envía contenido a un servicio externo con la cuenta de Luis y fija un mal ejemplo para un componente bancario | (a): los datos son ficticios, pero el patrón correcto en banca es no capturar contenido por defecto |
| DP-04 | ¿Nombre del banco ficticio y moneda de la base documental? | (a) Un nombre claramente inventado (p. ej. «Banco Ejemplo») y moneda genérica de un país ficticio; (b) un nombre inventado con la moneda de un país real (p. ej. soles o pesos), más realista para la entrevista | (b) con un nombre comprobado como inexistente; afecta a REQ-RAG-001 («ninguna entidad real») |
| DP-08 | Con `openai`, ¿se envían a OpenAI los datos de cuenta de la respuesta (saldos, importes, comercios, fechas, número enmascarado) para que el modelo redacte el texto? (Nunca `customer_id` ni número completo.) | (a) Sí, solo los datos de esa respuesta, con la validación de importes de ADR-19: redacción natural, es lo que presupone REQ-ACC-006; datos ficticios en la cuenta de Luis. (b) No: el modelo solo interpreta la pregunta y el texto sale de una plantilla del dominio; ningún dato de cuenta sale del proceso y una llamada menos por pregunta, pero redacción rígida y REQ-ACC-006 queda sin el riesgo real que cubre. (c) Marcadores en lugar de importes (`{{A1}}`) que la aplicación sustituye: no se envían importes pero sí comercios y fechas; prompt más frágil | (a): los datos son ficticios y es el patrón que el producto quiere demostrar (validar al modelo, no evitarlo); (b) queda como cambio de implementación del redactor si Luis prefiere no enviar datos |
| DP-09 | ¿Qué número de cuenta se expone en la API, en el texto y al modelo? | (a) Solo enmascarado (`****1234`) en todas partes; el cliente se refiere a sus cuentas por tipo, moneda o últimos dígitos. (b) Número completo en `account_data` y enmascarado en texto y modelo: útil al canal, pero expone el identificador completo en cada respuesta. (c) Completo en todas partes | (a): es la práctica habitual en canales bancarios; el canal que necesite el número completo lo tiene por su propio sistema. Afecta al esquema de `account_data` |
| DP-10 | ¿Se acepta que C2 no use LangGraph ni un agente con herramientas, y que ambos entren en C3 (ADR-17)? La versión 0.2 anunciaba LangGraph en C2 (ADR-07) | (a) Secuencia fija interpretar → consultar → redactar, sin dependencias nuevas; LangGraph en C3 con `interrupt`. (b) LangGraph ya en C2 para el enrutado y la rama de cuentas: el portafolio lo muestra antes, añade `langgraph` y su árbol transitivo al lock (habría que regenerarlo en una copia aparte y pasar `pip-audit` antes de proponerlo) sin cambiar el comportamiento. (c) Agente de Pydantic AI con herramientas: más «agéntico», pero el número de llamadas lo decide el modelo y el presupuesto por llamada deja de comprobarse antes de cada una | (a): menor cambio, mismas garantías de límites que C1 y ninguna dependencia nueva; afecta a lo que el portafolio enseña en este corte, por eso es de Luis |
| DP-11 | Con `BAP_TELEMETRY_CAPTURE_CONTENT=true`, ¿se registran en las trazas (y se envían a Logfire si hay token) el texto de las respuestas de cuentas y el contenido de los prompts de cuentas, que llevan importes? | (a) No: en la ruta `accounts` nunca se registra la respuesta ni el contenido de los prompts de Pydantic AI, aunque la variable valga `true`; la pregunta sí. (b) Igual que en C1: todo el contenido se registra con la variable en `true`, útil para depurar, pero la traza lleva importes y REQ-PLT-004 pide trazas de cuentas sin importes | (a): mantiene «sin importes» en toda la traza con cualquier configuración; depurar una respuesta de cuentas se hace con `account_data` de la propia respuesta |

## Trazabilidad e historial

- Requisitos cubiertos: REQ-RAG-001 (base en `data/kb`, formato Markdown), REQ-RAG-002 (indexación idempotente), REQ-RAG-003 (top-k y umbral), REQ-RAG-004 (citas validadas), REQ-RAG-005 (sin información), REQ-RAG-006 (`ScopePolicy`), REQ-PLT-001 (API REST v1; `account_data`, ADR-21), REQ-PLT-002 (proveedor por configuración), REQ-PLT-003 (límites y degradada, también en la rama de cuentas), REQ-PLT-004 (trazas; tramo `accounts.query` sin importes ni cuentas), REQ-PLT-005 (evaluación F3), REQ-ACC-001 (CSV en `data/accounts`, `load-accounts` idempotente, ADR-18), REQ-ACC-002 (saldo por cuenta con fecha del dato), REQ-ACC-003 (períodos sobre fecha de referencia, filtros, 20 listados, total y suma por moneda, ADR-20), REQ-ACC-004 (identidad solo del `QuestionRequest`, `not_permitted` sin revelar existencia), REQ-ACC-005 (sin movimientos, ambigüedad de cuenta o período → `no_information` o `needs_clarification`), REQ-ACC-006 (`account_data` y validación de importes, ADR-19), REQ-ACC-007 (evaluación F1), NFR-001 (adaptadores falsos y `verify` sin red), NFR-002 (`detect-secrets`, `.env.example`), NFR-003 (insumos para `README.md`: comandos `index`, `load-accounts`, `serve` y variables), RST-001 (`import-linter`; el repositorio de cuentas detrás de puertos).
- Contratos relacionados: `docs/stories/HU-001/contract.md` (motivo de la versión 0.2: su `build` falló en `pip-audit`; debe revisarse para actualizar dependencias, el lock, la `constraint-dependencies` de OpenTelemetry y el adaptador generador de OpenAI según ADR-15). `docs/stories/HU-002/contract.md` (motivo de la versión 0.3; aún no existe: se escribe sobre esta versión cuando Luis la apruebe).

| Versión | Fecha | Cambio | Responsable/revisor |
|---|---|---|---|
| 0.1 | 2026-12-07 | Borrador inicial para el primer corte (RAG) con puntos de extensión hacia C2–C5 | Arquitecto / pendiente de revisión y aprobación de Luis |
| 0.2 | 2026-12-20 | ARQ-001: ADR-15 (`pydantic-ai-slim` ≥ 1.107.7, < 2; `openai` ≥ 2.29, < 3; OpenTelemetry ≥ 1.45.2 sin tope; `pip-audit` sin exclusiones; vulnerabilidad sin corrección → `architecture-change`) y riesgos de dependencias. Motivo: fallo de `pip-audit` en el `build` de HU-001 | Arquitecto / aprobada por Luis el 2026-12-20 (revisión PASS r3) |
| 0.3 | 2026-12-20 | HU-002 (C2, consulta de saldo y movimientos): ruta de cuatro valores en `ScopePolicy` (ADR-16); rama de cuentas interpretar → consultar → redactar con puertos `AccountQueryInterpreter`, `AccountAnswerComposer`, `AccountRepository`, `AccountStore` y `AccountDatasetSource` (ADR-17); CSV + `load-accounts` + SQLite de solo lectura (ADR-18); validación de importes y motivo `unverified_amount` (ADR-19); fecha de referencia (ADR-20); `account_data` y estados `needs_clarification` y `not_permitted` (ADR-21); tramos `llm.interpret`, `accounts.query`, `llm.compose`; variables `BAP_ACCOUNTS_*`; evaluación F1; C4, modelo de datos, targets y atributos de calidad; DP-08..11. Sin dependencias nuevas. Motivo: HU-002 | Arquitecto / pendiente de revisión y aprobación de Luis |
