# Arquitectura — Bank Agent Platform

Estado: aprobada por Luis el 2026-12-20 (versión 0.2, ARQ-001)

Versión: 0.2 · Fecha: 2026-12-20

Estándar del producto: vale para todas sus historias y no nombra historias ni sprints. Cada contrato concreta interfaces dentro de estas reglas y no las sustituye. Lo que solo sirve a una historia (inventarios, diagnósticos, decisiones locales) va en `docs/stories/<HU>/`.

Aquí va cómo está construido el sistema (estructura, datos, decisiones). Las reglas con las que se escribe el código (stack y versiones, convenciones, API, errores y logs, seguridad, pruebas, árbol de carpetas) están en [`docs/standards/app.md`](standards/app.md) y no se repiten aquí.

Convención de este documento: «decisión de Luis» marca lo que consta en el [PRD](prd.md) (DEC-01..04 o §5); todo lo demás es **elección técnica reversible** del arquitecto y se cambia por `architecture-change`.

## Contexto y drivers

- Problema y resultados de producto: [PRD](prd.md) §1–§4 (OBJ-02, OBJ-03, OBJ-04, OBJ-06) y DEC-02 (primer corte = C1, preguntas de productos y procedimientos con RAG por REST).
- Requisitos que condicionan la solución: REQ-RAG-001..006, REQ-PLT-001..005, NFR-001..003, RST-001 ([requisitos](requirements.md) v0.1).
- Restricciones técnicas, operativas o regulatorias:
  - Python 3.12, ports & adapters; el dominio no importa frameworks ni SDK de modelos (RST-001; PRD §5 «capa de modelos tras puertos», decisión de Luis).
  - Proveedor real: API de OpenAI con clave en el entorno (DEC-01, decisión de Luis); modelo falso determinista para toda la suite (OBJ-03, NFR-001).
  - Telemetría OpenTelemetry visualizada en Pydantic Logfire (DEC-03, decisión de Luis); evaluación con Pydantic Evals (DEC-04, decisión de Luis).
  - Repositorio público, solo datos ficticios, ningún secreto versionado (PRD §11, RN-05, NFR-002).
  - Sin despliegue productivo: se ejecuta en local y en CI (PRD §5 fuera de alcance).
- Supuestos y decisiones pendientes:
  - La autenticación la hace el canal; el agente recibe la identidad del cliente como dato de entrada y no la verifica (supuesto del PRD §8).
  - Idioma español en conversaciones y base documental (supuesto del PRD §8).
  - Decisiones de coste y datos abiertas para Luis: ver [Decisiones pendientes](#decisiones-pendientes).

## C4

### Nivel 1 — Contexto

```mermaid
C4Context
  title Bank Agent Platform — contexto
  Person(canal, "Equipo integrador / canal", "Web, móvil o backoffice; autentica al cliente y envía su identidad")
  Person(ops, "Operación", "Indexa, configura proveedor y límites, lee trazas")
  Person(eval, "Evaluador técnico", "Ejecuta el repo en local")
  System(bap, "Bank Agent Platform", "Agente de atención bancaria ficticio empaquetado como servicio")
  System_Ext(openai, "OpenAI API", "Generación y embeddings (DEC-01)")
  System_Ext(logfire, "Pydantic Logfire", "Destino de trazas OTel (DEC-03)")
  Rel(canal, bap, "Pregunta + identidad del cliente", "HTTPS/JSON REST")
  Rel(ops, bap, "Indexa y configura", "CLI + variables de entorno")
  Rel(eval, bap, "Ejecuta suite, evaluaciones y servicio", "uv")
  Rel(bap, openai, "Solo con proveedor openai", "HTTPS")
  Rel(bap, logfire, "Solo con token en el entorno", "OTLP/HTTPS")
```

Con el proveedor `fake` y sin token de Logfire el sistema no tiene ninguna dependencia externa en tiempo de ejecución.

### Nivel 2 — Contenedores

```mermaid
C4Container
  title Bank Agent Platform — contenedores
  Person(canal, "Canal integrador")
  Person(ops, "Operación")
  System_Boundary(bap, "Bank Agent Platform (repositorio app)") {
    Container(api, "Servicio de agente", "Python 3.12, FastAPI, uvicorn", "API REST v1; ejecuta el caso de uso de respuesta")
    Container(cli, "CLI bank-agent", "Python 3.12", "Comandos index y serve; mismo paquete que el servicio")
    ContainerDb(kb, "Base documental", "Markdown versionado en data/kb", "Documentos ficticios de productos y procedimientos")
    ContainerDb(idx, "Índice vectorial", "Archivo SQLite local en var/index", "Fragmentos, metadatos y embeddings; uno por modelo de embeddings")
    Container(evals, "Evaluaciones", "Pydantic Evals", "Casos de F3 y su informe")
  }
  System_Ext(openai, "OpenAI API")
  System_Ext(logfire, "Pydantic Logfire")
  Rel(canal, api, "POST /v1/questions", "HTTP/JSON")
  Rel(ops, cli, "bank-agent index / serve")
  Rel(cli, kb, "Lee")
  Rel(cli, idx, "Escribe (indexación)")
  Rel(api, idx, "Lee al arrancar")
  Rel(evals, idx, "Lee vía caso de uso")
  Rel(api, openai, "Generación y embeddings", "HTTPS")
  Rel(cli, openai, "Embeddings", "HTTPS")
  Rel(api, logfire, "Trazas", "OTLP")
```

Un solo paquete Python desplegable (`bank_agent`) con dos puntos de entrada (servicio y CLI). La base documental y el índice son archivos locales; no hay base de datos ni servicio vectorial que levantar.

### Nivel 3 — Componentes

```mermaid
C4Component
  title Servicio de agente — componentes
  Container_Boundary(app, "bank_agent") {
    Component(http, "adapters.inbound.http", "FastAPI", "Router v1, esquemas de petición/respuesta, manejo de errores")
    Component(cmd, "adapters.inbound.cli", "argparse", "index, serve")
    Component(uc_ans, "application.answer_question", "Python puro", "Caso de uso AnswerQuestion: ámbito, recuperación, presupuesto, generación, validación de citas")
    Component(uc_idx, "application.index_knowledge_base", "Python puro", "Caso de uso IndexKnowledgeBase: sincronización idempotente")
    Component(ports, "application.ports", "typing.Protocol", "Puertos de salida")
    Component(dom, "domain", "dataclasses", "Documento, fragmento, fuente, respuesta, políticas de ámbito, recuperación, límites y costo")
    Component(gen, "adapters.outbound.models", "Pydantic AI / openai SDK / fake", "AnswerGenerator y Embedder")
    Component(vs, "adapters.outbound.vectorstore", "sqlite3 + numpy", "VectorIndex")
    Component(src, "adapters.outbound.knowledge_base", "Markdown + langchain-text-splitters", "DocumentSource y Chunker")
    Component(tel, "adapters.outbound.telemetry", "OpenTelemetry API + Logfire", "Telemetry")
    Component(clk, "adapters.outbound.clock", "time.monotonic", "Clock")
    Component(cfg, "bootstrap", "pydantic-settings", "Settings y composición de dependencias")
  }
  Rel(http, uc_ans, "invoca")
  Rel(cmd, uc_idx, "invoca")
  Rel(uc_ans, ports, "usa")
  Rel(uc_idx, ports, "usa")
  Rel(uc_ans, dom, "usa")
  Rel(uc_idx, dom, "usa")
  Rel(gen, ports, "implementa")
  Rel(vs, ports, "implementa")
  Rel(src, ports, "implementa")
  Rel(tel, ports, "implementa")
  Rel(clk, ports, "implementa")
  Rel(cfg, gen, "elige adaptador por configuración")
```

## Límites y componentes

| Componente o sistema | Responsabilidad | Repositorio/equipo | Interfaces relevantes |
|---|---|---|---|
| `domain` | Modelo y reglas puras: `Document`, `Section`, `Chunk`, `Source`, `RetrievedChunk`, `Answer`, `AnswerStatus`, `TokenUsage`; `ScopePolicy` (fuera de ámbito de C1), `RetrievalPolicy` (k, umbral, orden), `RequestLimits` y `CostEstimator` | app | Funciones y objetos inmutables; sin E/S |
| `application.answer_question` | Orquesta una pregunta: ámbito → embedding de la pregunta → búsqueda top-k → umbral → presupuesto → generación → validación de citas → respuesta; aplica límites y degradación | app | `AnswerQuestion.execute(QuestionRequest) -> AnswerResult` |
| `application.index_knowledge_base` | Lee la base, fragmenta, compara hashes y sincroniza el índice sin duplicados | app | `IndexKnowledgeBase.execute() -> IndexReport` |
| `application.ports` | Contratos de salida (ver tabla de puertos) | app | `typing.Protocol` asíncronos |
| `adapters.inbound.http` | API REST v1, validación de entrada, mapeo de `AnswerResult` a JSON, OpenAPI | app | `POST /v1/questions`, `GET /health`, `GET /openapi.json` |
| `adapters.inbound.cli` | `bank-agent index` y `bank-agent serve` | app | Código de salida 0/≠0, resumen en stdout |
| `adapters.outbound.*` | Implementaciones de los puertos (fake, OpenAI, SQLite, Markdown, OTel) | app | Puertos |
| `bootstrap` | `Settings` (entorno), validación al arrancar, composición de adaptadores | app | Variables `BAP_*`, `OPENAI_API_KEY`, `LOGFIRE_TOKEN` |
| `evals` | Suite Pydantic Evals de F3 que llama al caso de uso | app (fuera de `src`) | Informe en `var/evals/` |
| OpenAI API | Generación y embeddings reales | externo | SDK oficial, sin reintentos en C1 |
| Pydantic Logfire | Visualización de trazas | externo | SDK `logfire` sobre OpenTelemetry |

### Puertos y adaptadores

| Puerto (`application.ports`) | Operación | Adaptador falso (suite, `fake`) | Adaptador real (`openai`) | Extensión prevista |
|---|---|---|---|---|
| `AnswerGenerator` | `generate(question, chunks, max_output_tokens) -> GeneratedAnswer(text, has_answer, cited_chunk_ids, usage, model_id)` | `FakeAnswerGenerator`: extractivo y determinista (resume el fragmento de mayor puntuación y lo cita); modos `normal`, `slow(segundos)` y `error` inyectables en pruebas | `PydanticAIAnswerGenerator`: `pydantic_ai.Agent` con salida estructurada, `max_tokens`, sin reintentos | Azure OpenAI y otros proveedores (C4: fallback); agente con herramientas (C2–C3) |
| `Embedder` | `embed(texts) -> EmbeddingBatch(vectors, usage, model_id)`; `model_id` y `dimensions` | `HashingEmbedder`: bolsa de palabras normalizada (minúsculas, sin tildes, sin stopwords) con unigramas y bigramas → hash `blake2b` con signo en 512 dimensiones, normalizado L2 | `OpenAIEmbedder`: `AsyncOpenAI.embeddings.create`, `max_retries=0`, timeout del presupuesto restante | Otros modelos de embeddings: nuevo índice, sin migración |
| `VectorIndex` | `upsert_document(doc_id, content_hash, chunks, vectors)`, `delete_document(doc_id)`, `document_hashes()`, `search(vector, k) -> list[RetrievedChunk]`, `count()`, `embedder_id()` | `InMemoryVectorIndex` para pruebas unitarias | `SqliteVectorIndex`: un archivo SQLite por embedder, búsqueda exacta por coseno con numpy | Qdrant/pgvector (C4–C5) tras el mismo puerto |
| `DocumentSource` | `list_documents() -> list[Document]` | Documentos en memoria | `MarkdownDocumentSource` sobre `data/kb/*.md` | Otras fuentes (PDF, CMS) |
| `Chunker` | `split(document) -> list[Chunk]` | — (se usa el real: es determinista y local) | `MarkdownSectionChunker` con `langchain-text-splitters` | Otras estrategias (semántica, ventanas) |
| `Telemetry` | `span(name, attributes)` como context manager, `set_attributes`, `record_error`, `current_trace_id()` | `RecordingTelemetry` en pruebas unitarias | `OpenTelemetryTelemetry` (API OTel; SDK y exportador configurados por `logfire`) | Otro destino OTLP por configuración |
| `Clock` | `monotonic() -> float` | `FakeClock` controlable | `SystemClock` | — |

La cuenta de llamadas al modelo, el presupuesto de costo y el corte por tiempo no son un puerto: son reglas de `domain` (`RequestLimits`, `CostEstimator`) aplicadas por el caso de uso alrededor de cada llamada a `Embedder` y `AnswerGenerator`.

## Capas y reglas de dependencia

Paquete raíz `bank_agent` en `src/`. Reglas comprobadas con `import-linter` en `verify` (contratos en `pyproject.toml`):

1. **Capas** (contrato `layers`): `bank_agent.bootstrap` → `bank_agent.adapters` → `bank_agent.application` → `bank_agent.domain`. Una capa solo importa capas inferiores.
2. **Dominio y aplicación sin frameworks** (contrato `forbidden`, RST-001): `bank_agent.domain` y `bank_agent.application` no importan `fastapi`, `starlette`, `pydantic`, `pydantic_ai`, `pydantic_evals`, `pydantic_settings`, `langchain*`, `langgraph`, `openai`, `logfire`, `opentelemetry`, `numpy`, `sqlite3`, `uvicorn`. Solo biblioteca estándar.
3. **Adaptadores independientes** (contrato `independence`): `adapters.inbound` y `adapters.outbound` no se importan entre sí; cada subpaquete de `adapters.outbound` es independiente de los demás.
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

### Respuesta a una pregunta (REQ-RAG-003..006, REQ-PLT-001, 003, 004)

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
  UC->>UC: ScopePolicy: ¿operación de cuentas, reclamo o dinero?
  alt fuera de ámbito de C1
    UC-->>API: status=out_of_scope, sin fuentes, sin llamadas al modelo
  else pregunta de productos o procedimientos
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
  Note over UC: timeout, límite de llamadas o costo, o ModelProviderError → status=degraded, mensaje fijo, sin fuentes
  API-->>Canal: 200 {answer, status, sources, trace_id}
```

- **Ámbito de C1** (REQ-RAG-006; elección técnica reversible): `ScopePolicy` es una regla determinista en `domain` que reconoce, en español normalizado, peticiones de operación sobre cuentas (saldo, movimientos, gastos), de abrir o crear un reclamo y de mover dinero (transferir, pagar). Las preguntas de procedimiento («¿cómo abro un reclamo?», «¿qué necesito para…?») no son operaciones y van a RAG, porque la base incluye el procedimiento de reclamos (REQ-RAG-001). Se evalúa antes de cualquier llamada al modelo, así que no consume coste ni accede a datos. En C1 no existe ningún puerto de datos de cuenta: «no se consulta ningún dato de cuenta» se cumple por construcción y se ve en la traza (no hay tramo de recuperación ni de generación).
- **Recuperación** (REQ-RAG-003): búsqueda exacta por similitud coseno sobre vectores normalizados; orden por puntuación descendente y, a igualdad, por `chunk_id` ascendente (determinista). Se toman los k primeros y después se descartan los de puntuación menor que el umbral. `k` y el umbral vienen de configuración; el umbral se fija por embedder porque las escalas de similitud del modelo falso y de OpenAI no son comparables.
- **Generación con fuentes** (REQ-RAG-004, REQ-RAG-005): el generador recibe solo los fragmentos que superan el umbral, cada uno con su `chunk_id`, y devuelve `has_answer` y los `chunk_id` citados. El caso de uso descarta citas que no estén entre los recuperados; si no queda ninguna cita válida o `has_answer` es falso, la respuesta es «sin información» sin fuentes (RN-04: ante la duda, no afirmar). Las fuentes devueltas son `(document_id, document_title, section)` únicas, en el orden de puntuación.
- **Límites y respuesta degradada** (REQ-PLT-003; elección técnica reversible en la forma, el requisito es de Luis):
  - Tiempo: el caso de uso completo corre dentro de `asyncio.timeout(BAP_LIMIT_MAX_DURATION_S)`; los adaptadores reales reciben además el tiempo restante como timeout de su cliente HTTP.
  - Llamadas al modelo: cada llamada a `Embedder` o `AnswerGenerator` dentro de una petición cuenta 1; antes de cada llamada se comprueba `llamadas + 1 ≤ BAP_LIMIT_MAX_MODEL_CALLS`. C1 necesita 2.
  - Costo: antes de generar se estima el peor caso (`costo acumulado + tokens de entrada estimados × precio de entrada + max_output_tokens × precio de salida`); si supera `BAP_LIMIT_MAX_COST_USD` no se llama al modelo. Los tokens de entrada se estiman de forma conservadora en el dominio (caracteres / 3) y la salida se acota con `max_output_tokens`, de modo que el costo real no puede superar el estimado.
  - Fallo del proveedor: los adaptadores traducen cualquier error del SDK a `ModelProviderError` (definido en `application.ports`). Sin reintentos, fallback ni circuit breaker en este nivel: el SDK de OpenAI se crea con `max_retries=0` para que el comportamiento sea el declarado.
  - En los cuatro casos el resultado es `status=degraded` con un mensaje fijo del dominio, sin fuentes, HTTP 200, y la traza registra el motivo (`timeout`, `max_model_calls`, `max_cost`, `provider_error`) y, si lo hubo, el error. Un error no previsto del propio servicio es HTTP 500 con la forma de error de los estándares, nunca una traza de pila.
- **Límite de confianza**: el canal es de confianza para la identidad (`customer_id` se acepta tal cual, con validación de formato). Todo lo que viene del modelo es no confiable: citas validadas contra lo recuperado y salida validada por esquema. La pregunta del cliente nunca se trata como instrucción de sistema; el prompt delimita contexto y pregunta.

### Observabilidad (REQ-PLT-004, OBJ-04, DEC-03)

- `bootstrap` llama a `logfire.configure(send_to_logfire="if-token-present")`: con `LOGFIRE_TOKEN` en el entorno exporta a Logfire; sin él, las trazas quedan en consola/local. Instrumenta FastAPI y Pydantic AI con la integración de `logfire`; la aplicación emite sus tramos a través del puerto `Telemetry`, implementado con la API estándar de OpenTelemetry, así que otro destino OTLP es configuración (DEC-03).
- Tramos por petición: `POST /v1/questions` (servidor HTTP) → `answer_question` → `rag.embed_query`, `rag.retrieve`, `llm.generate` (los dos últimos solo si se ejecutan).
- Atributos obligatorios del tramo `answer_question`: `bank_agent.outcome` (`answered` | `no_information` | `out_of_scope` | `degraded`), `bank_agent.degraded_reason` (si aplica), `bank_agent.latency_ms`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` (sumados de embeddings y generación; 0 si no hubo llamadas), `bank_agent.cost_usd`, `bank_agent.model_calls`, `gen_ai.provider.name`. Tramo `rag.retrieve`: `bank_agent.rag.k`, `bank_agent.rag.min_score`, `bank_agent.rag.candidates`, `bank_agent.rag.chunks_used`, `bank_agent.rag.scores` (lista de puntuaciones de los candidatos, en orden), `bank_agent.rag.chunk_ids`. Se usan las convenciones semánticas GenAI de OpenTelemetry donde existen.
- `trace_id` de la respuesta = identificador de la traza OTel activa (32 hex), presente aunque no haya exportador remoto.
- Contenido: por defecto no se registran ni la pregunta, ni la respuesta, ni el `customer_id` (`BAP_TELEMETRY_CAPTURE_CONTENT=false`; también en la instrumentación de Pydantic AI). Ver DP-03.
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
| `BAP_TELEMETRY_CAPTURE_CONTENT` | `false` | Registrar pregunta y respuesta en trazas (DP-03) |
| `LOGFIRE_TOKEN` | — (secreto, opcional) | Con valor, exporta a Logfire |
| `BAP_PORT` | `8000 + FACTORY_SLOT` | Puerto HTTP |

El servicio carga el índice en memoria al arrancar y falla al arrancar si no existe o si su `embedder_id` no coincide con el del proveedor configurado, con un mensaje que indica ejecutar `bank-agent index`. Tras reindexar se reinicia el servicio (en C1 no hay recarga en caliente).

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
    trace_id: str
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
    retrieval: RetrievalReport
    usage: TokenUsage
    cost_usd: Decimal
    model_calls: int
    degraded_reason: DegradedReason?
  }
  class Answer {
    text: str
    status: AnswerStatus
    sources: Source[]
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
  Answer --> Source
  RetrievalReport --> RetrievedChunk
  RetrievedChunk --> Chunk
  Document --> Chunk : se fragmenta en
```

| Externo | Interno (dominio) | Significado |
|---|---|---|
| `customer_id` | `QuestionRequest.customer_id` | Identidad del cliente que envía el canal; en C1 no se usa para acceder a datos |
| `question` | `QuestionRequest.question` | Pregunta en lenguaje natural |
| `answer` | `Answer.text` | Texto de respuesta o mensaje fijo de `no_information`, `out_of_scope` o `degraded` |
| `status` | `AnswerStatus` | `answered`, `no_information`, `out_of_scope`, `degraded`; extensible (C3 añadirá estados de confirmación) |
| `sources[]` | `Answer.sources` | Fuentes citadas y válidas; vacía salvo con `answered` |
| `trace_id` | — (contexto OTel) | Identificador de la traza para buscarla en Logfire |
| — | `AnswerResult.retrieval`, `usage`, `cost_usd`, `model_calls` | Solo para traza y evaluación; no se exponen en la API |

- Datos principales, propietario y ciclo de vida: la base documental (`data/kb/*.md`) es fuente versionada en git, ficticia, mantenida en el repo. El índice es derivado y reconstruible en cualquier momento con `bank-agent index`. Las preguntas y respuestas no se persisten (sin memoria de conversación en C1).
- Persistencia, migraciones y retención: un archivo SQLite por embedder con tablas `meta` (embedder_id, dimensiones, versión de esquema), `documents` (document_id, content_hash) y `chunks` (chunk_id, document_id, título, sección, ordinal, texto, vector como BLOB float32). Sin migraciones: si cambia la versión de esquema, el índice se borra y se reconstruye. `var/` no se versiona.
- Datos sensibles y controles aplicables: todos los datos son ficticios (RN-05). Secretos solo en entorno (NFR-002). Las trazas no registran contenido ni identidad por defecto.

## Ejecución local

- Un solo proceso por copia: `uv run bank-agent index` y después `uv run bank-agent serve` (uvicorn en `127.0.0.1:${BAP_PORT}`).
- `BAP_PORT` vale `8000 + FACTORY_SLOT` (0 en la copia principal, 1, 2… en cada worktree), así dos historias en paralelo no comparten puerto. `integration_check` usa `18000 + FACTORY_SLOT` para no chocar con un servicio de desarrollo abierto.
- No hay base de datos compartida: el índice vive en `var/index/` de cada copia de trabajo, así que no colisiona entre worktrees.
- Sin `OPENAI_API_KEY` ni `LOGFIRE_TOKEN` todo funciona con el proveedor `fake` y trazas en consola.

### Cómo se verifica (targets de `scripts/factory-target.js`)

Los tres targets son hoy provisionales (salen con código 2). Esta es la especificación que deben implementar; los cambia el agente dev en la historia, no este documento. Todos fuerzan `BAP_MODEL_PROVIDER=fake` y eliminan `OPENAI_API_KEY` y `LOGFIRE_TOKEN` del entorno del proceso hijo; fallan con el código del primer paso que falle.

| Target | Pasos (en orden) | Red | Qué detecta |
|---|---|---|---|
| `verify` | `uv sync --frozen` · `uv run ruff format --check .` · `uv run ruff check .` (incluye reglas `S` de seguridad) · `uv run mypy` (estricto) · `uv run lint-imports` (capas y RST-001) · `uv run detect-secrets-hook --baseline .secrets.baseline` sobre `git ls-files` (NFR-002) · `uv run pytest` con sockets bloqueados (`pytest-socket`) · `uv run python -m evals.f3 --provider fake` que escribe el informe en `var/evals/` y falla si no se genera o si el acierto en k queda bajo el mínimo que fije el contrato | No (NFR-001; requiere dependencias ya en la caché de uv) | Formato, estilo, tipos, dependencias prohibidas, secretos, regresiones funcionales, calidad de recuperación con el modelo falso |
| `integration_check` | Indexa con el CLI en un directorio temporal · arranca `bank-agent serve` como proceso real en `18000 + FACTORY_SLOT` · espera `GET /health` · comprueba `GET /openapi.json`, una pregunta respondida con fuentes y `trace_id` de 32 hex, una pregunta sin información, una fuera de ámbito y una petición inválida (422) · comprueba que el arranque con `BAP_MODEL_PROVIDER=openai` sin clave falla nombrando `OPENAI_API_KEY` · detiene el proceso | No (solo `127.0.0.1`) | Cableado real del proceso (CLI, `bootstrap`, uvicorn, índice en disco) que la suite en proceso no ejercita |
| `build` | `uv lock --check` · `uv build` (wheel y sdist) · `uv run pip-audit` (sin exclusiones) | Sí (auditoría de dependencias) | Lock desincronizado, paquete no construible, dependencias con vulnerabilidades conocidas |

Fuera de los targets, manuales y con coste de Luis: `uv run python -m evals.f3 --provider openai` (REQ-PLT-005) y la revisión de la traza en Logfire (REQ-PLT-004).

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
| Determinismo | La suite completa pasa sin red ni clave, dos veces seguidas con el mismo resultado (NFR-001) | Adaptadores falsos, `RetrievalPolicy` (desempate por `chunk_id`), `HashingEmbedder` (hash estable, no `hash()` de Python) | Dos ejecuciones de `verify` |
| Rendimiento / capacidad | Con `fake`, una petición respondida en menos de 500 ms en local (elección técnica: la búsqueda es exacta sobre cientos de fragmentos) | Servicio | Prueba de integración con `FakeClock` desactivado (SUPUESTO para el contrato) |
| Disponibilidad / recuperación | Con proveedor lento o fallido, la respuesta degradada llega dentro de `max_duration` + 1 s y con HTTP 200 (REQ-PLT-003) | `AnswerQuestion`, adaptadores de modelos | Pruebas con `FakeAnswerGenerator` en modos `slow` y `error` |
| Observabilidad | 100 % de las respuestas, degradadas incluidas, con traza que tiene latencia, tokens, costo y, si hubo recuperación, el tramo con puntuaciones (OBJ-04) | Telemetría | Prueba con `InMemorySpanExporter` del SDK OTel |
| Recuperabilidad del índice | Borrar `var/index/` y reindexar reproduce el mismo índice | Indexación | Prueba de idempotencia |

## Decisiones de arquitectura

| ID | Decisión | Alternativas consideradas | Motivo | Consecuencias |
|---|---|---|---|---|
| ADR-01 | Monolito modular: un paquete `bank_agent` con servicio REST y CLI en el mismo proceso de despliegue (elección técnica reversible) | Servicio de indexación separado; microservicios | Un portafolio de C1 no justifica más de un contenedor; los límites viven en capas y puertos | gRPC (C5) se añade como otro adaptador de entrada sobre los mismos casos de uso |
| ADR-02 | Ports & adapters con `domain` y `application` en biblioteca estándar; puertos como `typing.Protocol` (decisión de Luis: PRD §5 «capa de modelos tras puertos» y RST-001; la extensión a «sin Pydantic en el dominio» es elección técnica) | Dominio con modelos Pydantic | RST-001 y cambio de proveedor como configuración (OBJ-02); un dominio sin dependencias se prueba sin red | Mapeo explícito DTO ↔ dominio en los adaptadores |
| ADR-03 | Almacén vectorial: archivo SQLite (stdlib) con búsqueda exacta por coseno en numpy (elección técnica reversible) | Chroma; Qdrant en modo local; LanceDB; FAISS; `InMemoryVectorStore` de LangChain | Sin servicio externo ni dependencias nativas pesadas; exacto y por tanto determinista; transaccional, lo que hace trivial la sustitución por documento; inspeccionable con cualquier cliente SQLite | Escala a miles de fragmentos, no a millones; el salto a Qdrant o pgvector es otro adaptador de `VectorIndex` |
| ADR-04 | Embeddings: `HashingEmbedder` determinista (512 dimensiones) para `fake`; `text-embedding-3-small` para `openai` (elección técnica; el modelo concreto queda en DP-01 por coste) | Modelo local (sentence-transformers) para `fake`; embeddings aleatorios con semilla | El hashing léxico es determinista entre plataformas, no descarga pesos y aun así recupera por coincidencia de términos, lo que permite probar top-k y umbral con significado | El umbral y la calidad del modelo falso no representan los de OpenAI; por eso el umbral es por embedder y la evaluación se corre en ambos |
| ADR-05 | Fragmentación por encabezados Markdown con `langchain-text-splitters` y subdivisión por tamaño (elección técnica reversible) | Ventana fija de tokens; fragmentación semántica | La sección es la unidad de cita (REQ-RAG-004); la biblioteca es determinista y es el uso justificado de LangChain en C1 | La base documental debe escribirse con `#` título y `##` secciones |
| ADR-06 | Indexación idempotente por `content_hash` de documento y `chunk_id` estable; un índice por embedder (elección técnica reversible) | Reindexado completo cada vez; upsert por fragmento | Cumple REQ-RAG-002 sin llamadas innecesarias al embedder (coste con OpenAI) | Cambiar de modelo de embeddings exige reindexar |
| ADR-07 | En C1 el flujo es un caso de uso secuencial, sin LangGraph (elección técnica reversible) | Grafo LangGraph desde C1 | C1 no tiene herramientas, ramas con estado ni confirmación humana; LangGraph aporta valor en C2–C3 (enrutado a herramientas, `interrupt` para RN-02) | En C2 se introduce un puerto de orquestación del agente implementado con LangGraph en `adapters`; `AnswerQuestion` pasa a ser una rama del grafo |
| ADR-08 | Generación con Pydantic AI y salida estructurada (`has_answer`, `cited_chunk_ids`, texto); la aplicación valida las citas (elección técnica reversible sobre DEC-01) | Texto libre con citas parseadas; LangChain como capa de modelo | Salida tipada y validable; instrumentación OTel nativa compatible con Logfire (DEC-03) | Un modelo que no respete el esquema termina en `provider_error` → degradada |
| ADR-09 | Ámbito de C1 por regla determinista en el dominio (elección técnica reversible) | Clasificación con el modelo | Sin coste, sin red, comprobable con la suite; F1–F2 no existen todavía | Riesgo de falsos positivos/negativos en frases no previstas; C2 lo sustituye por el enrutado del grafo |
| ADR-10 | Límites de tiempo, llamadas y costo aplicados en la aplicación, con estimación de costo previa a la llamada y sin reintentos (`max_retries=0`) (elección técnica reversible sobre REQ-PLT-003) | Límites solo en el cliente HTTP; reintentos del SDK por defecto | El costo no puede superarse si se comprueba antes; los reintentos implícitos del SDK ocultarían el comportamiento de C4 | Reintentos, fallback y circuit breaker entran en C4 como decoradores de los puertos de modelo |
| ADR-11 | Telemetría con API OpenTelemetry tras el puerto `Telemetry`, SDK configurado por `logfire` con `send_to_logfire="if-token-present"`; contenido no capturado por defecto (destino: decisión de Luis, DEC-03; el resto, elección técnica) | Solo instrumentación automática de Logfire; logs estructurados sin trazas | Las puntuaciones de recuperación necesitan tramos propios; OTel estándar mantiene el destino como configuración | Otro destino es cambiar exportador; DP-03 decide si se captura contenido |
| ADR-12 | Proveedores `fake` y `openai` elegidos por una sola variable (proveedor OpenAI: decisión de Luis, DEC-01; la variable única, elección técnica) | Variables separadas para generación y embeddings | REQ-PLT-002 los trata juntos; menos combinaciones que probar | Azure OpenAI (aplazado en DEC-01) será otro valor de la variable |
| ADR-13 | Evaluación con Pydantic Evals en `evals/`, llamando al caso de uso, no a HTTP (herramienta: decisión de Luis, DEC-04; ubicación y forma, elección técnica) | Evaluar a través de la API | El caso de uso expone `RetrievalReport`, necesario para medir el acierto en k, que la API no publica | La API no se contamina con datos internos de recuperación |
| ADR-14 | API REST con versión en la ruta (`/v1`), identidad del cliente en el cuerpo, estados de negocio como HTTP 200 con `status` (elección técnica reversible) | Identidad en cabecera; degradada como 503 | Un mismo modelo de mensaje sirve para REST y para el futuro `.proto` (C5); la respuesta degradada es una respuesta definida, no un error del canal | Los integradores leen `status`; cambiar a cabecera sería versión `/v2` |
| ADR-15 | Dependencias sin vulnerabilidades conocidas: `pydantic-ai-slim[openai]` ≥ 1.107.7, < 2; `pydantic-evals` a la par; `openai` ≥ 2.29, < 3; `opentelemetry-api` y `opentelemetry-sdk` ≥ 1.45.2 sin tope, como suelo en `[tool.uv] constraint-dependencies`; `pip-audit` sin exclusiones (elección técnica reversible; motivo: la auditoría de `build` falló el 2026-12-20 con `pydantic-ai-slim` 1.30.1, `opentelemetry-api` 1.43.0 y `orjson` 3.13.0) | (a) Pydantic AI 2.x (≥ 2.53, sin vulnerabilidades conocidas): exige `openai` 3.x, que usa `httpx2` en lugar de `httpx`, y cambia la superficie de los adaptadores; (b) mantener `pydantic-ai-slim` 1.30 y `openai` < 2: sus vulnerabilidades tienen corrección publicada; (c) excluir de `pip-audit` con `--ignore-vuln` las vulnerabilidades sin corrección de dependencias transitivas (las 4 de `orjson`): innecesario, porque el lock actualizado ya no contiene `orjson` (`langsmith` ≥ 0.16.11 lo sustituye por `meteorjson`); (d) sustituir `langchain-text-splitters` (ADR-05) por un fragmentador propio para sacar `orjson`: reescribe código probado, cambia los `chunk_id` (reindexar) y elimina el uso justificado de LangChain en C1; (e) bloquear el `build` hasta que `orjson` publique corrección: sin fecha | Es la menor ruptura que deja corregidas las vulnerabilidades: la línea 1.x sigue recibiendo correcciones (1.107.12, publicada el 2026-12-09) y mantiene `openai` 2.x con `httpx`. El extra `openai` de `pydantic-ai-slim` 1.107.x exige `openai>=2.29.0` sin tope (metadatos de PyPI). Desde 1.107.7 Pydantic AI ya no importa `opentelemetry._events`, así que sobra el tope `opentelemetry-api<1.44` que se añadió a `pyproject.toml` durante la implementación (no figuraba en la versión 0.1 de estos documentos). Comprobado por el Lead el 2026-12-20 en una copia aparte (lock de prueba y `pip-audit`): `uv lock` con estos rangos resuelve `pydantic-ai-slim` y `pydantic-evals` 1.107.12, `openai` 2.54.0, `opentelemetry-api` 1.46.2 y `langsmith` 0.18.0, sin `orjson`; `pip-audit` sobre el export devuelve «No known vulnerabilities found» | Los adaptadores de OpenAI se adaptan a la API de Pydantic AI 1.107 (`retries` sustituye a `output_retries`); `pydantic-evals` sube a la misma versión que Pydantic AI; una vulnerabilidad sin corrección publicada se trata con un `architecture-change`; cuando la línea 1.x deje de recibir correcciones, el paso a 2.x y `openai` 3.x es otro `architecture-change` |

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
- Compatibilidad y estrategia de migración: la API se versiona en la ruta; añadir campos de respuesta o valores de `status` es compatible (los consumidores deben ignorar campos desconocidos), quitar o renombrar exige `/v2`. El índice no se migra: se reconstruye.
- Puntos de extensión hacia C2–C5 (no se construyen en C1):
  - C2 (movimientos y saldo, F1): puerto `AccountRepository` con adaptador de datos ficticios; puerto de orquestación con LangGraph; `ScopePolicy` sustituida por el enrutado del grafo; RN-01 aplicado en la aplicación con el `customer_id`.
  - C3 (reclamo, F2): estado de conversación persistente e `interrupt` de LangGraph para la confirmación (RN-02); clave de idempotencia por petición del canal.
  - C4 (resiliencia): decoradores de `AnswerGenerator` y `Embedder` para reintentos con backoff, circuit breaker, fallback entre modelos, rate limit y caché semántica (sobre `VectorIndex` o un puerto propio); streaming como operación nueva del puerto.
  - C5 (entrega): adaptador gRPC sobre los mismos casos de uso, SDK Python con semver y cliente C# generado desde el `.proto`; imagen de contenedor.
- Cambios futuros explícitamente fuera de alcance: búsqueda híbrida y reranking, memoria de conversación, recarga del índice en caliente, interfaz de usuario, despliegue productivo.

## Decisiones pendientes

Requieren a Luis porque afectan a su coste, a sus datos o a lo que se envía a un servicio externo con su cuenta. Mientras no decida, el contrato usa la recomendación y la marca como supuesto.

| ID | Pregunta | Alternativas e impacto | Recomendación |
|---|---|---|---|
| DP-01 | ¿Qué modelos de OpenAI se usan por defecto? | Generación: (a) el modelo de la gama «mini» vigente de OpenAI, céntimos por cientos de preguntas; (b) el modelo general vigente, de 5 a 15 veces más caro, mejor redacción. Embeddings: (a) `text-embedding-3-small`, coste de indexar la base inferior a un céntimo; (b) `text-embedding-3-large`, unas 6 veces más caro y mejor recuperación | (a) y (a): suficientes para una base de una docena de documentos y para el informe de evaluación; ambos son configuración |
| DP-02 | ¿Cuál es el costo máximo por petición con OpenAI? | (a) 0,01 USD: holgado para una pregunta con 4 fragmentos y 400 tokens de salida con modelo mini; (b) 0,002 USD: más ajustado, puede degradar con modelos mayores; (c) sin límite por defecto: incumple el espíritu de REQ-PLT-003 | (a) 0,01 USD por petición |
| DP-03 | ¿Se envía el texto de preguntas y respuestas a Logfire? | (a) No por defecto, activable con `BAP_TELEMETRY_CAPTURE_CONTENT=true`; (b) sí siempre: más útil para depurar, pero envía contenido a un servicio externo con la cuenta de Luis y fija un mal ejemplo para un componente bancario | (a): los datos son ficticios, pero el patrón correcto en banca es no capturar contenido por defecto |
| DP-04 | ¿Nombre del banco ficticio y moneda de la base documental? | (a) Un nombre claramente inventado (p. ej. «Banco Ejemplo») y moneda genérica de un país ficticio; (b) un nombre inventado con la moneda de un país real (p. ej. soles o pesos), más realista para la entrevista | (b) con un nombre comprobado como inexistente; afecta a REQ-RAG-001 («ninguna entidad real») |

## Trazabilidad e historial

- Requisitos cubiertos: REQ-RAG-001 (base en `data/kb`, formato Markdown), REQ-RAG-002 (indexación idempotente), REQ-RAG-003 (top-k y umbral), REQ-RAG-004 (citas validadas), REQ-RAG-005 (sin información), REQ-RAG-006 (`ScopePolicy`), REQ-PLT-001 (API REST v1), REQ-PLT-002 (proveedor por configuración), REQ-PLT-003 (límites y degradada), REQ-PLT-004 (trazas), REQ-PLT-005 (evaluación), NFR-001 (adaptadores falsos y `verify` sin red), NFR-002 (`detect-secrets`, `.env.example`), NFR-003 (insumos para `docs/operation.md`: comandos y variables), RST-001 (`import-linter`).
- Contratos relacionados: `docs/stories/HU-001/contract.md` (motivo de la versión 0.2: su `build` falló en `pip-audit`; debe revisarse para actualizar dependencias, el lock, la `constraint-dependencies` de OpenTelemetry y el adaptador generador de OpenAI según ADR-15).

| Versión | Fecha | Cambio | Responsable/revisor |
|---|---|---|---|
| 0.1 | 2026-12-07 | Borrador inicial para el primer corte (RAG) con puntos de extensión hacia C2–C5 | Arquitecto / pendiente de revisión y aprobación de Luis |
| 0.2 | 2026-12-20 | ARQ-001: ADR-15 (`pydantic-ai-slim` ≥ 1.107.7, < 2; `openai` ≥ 2.29, < 3; OpenTelemetry ≥ 1.45.2 sin tope; `pip-audit` sin exclusiones; vulnerabilidad sin corrección → `architecture-change`) y riesgos de dependencias. Motivo: fallo de `pip-audit` en el `build` de HU-001 | Arquitecto / aprobada por Luis el 2026-12-20 (revisión PASS r3) |
