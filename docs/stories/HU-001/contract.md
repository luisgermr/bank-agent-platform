# Contrato — HU-001 Preguntas sobre productos y procedimientos con RAG, por REST

Estado: borrador · Versión: 0.4 · Fecha: 2026-12-20

## Propósito y límites

- Por qué: el cliente del banco ficticio resuelve dudas de productos y procedimientos con una respuesta que cita su fuente, y el integrador lo consume por una API REST documentada, con modelo intercambiable, límites y traza.
- Requisitos cubiertos: REQ-RAG-001..006, REQ-PLT-001..005, NFR-001..003, RST-001 · Corte: usuario, vertical por API REST (C1, DEC-02) · Repos: app
- Fuera de alcance: lo que excluye la HU-001 en [requisitos](../../requirements.md) (movimientos, saldo, reclamos, resiliencia de C4, gRPC/SDK/C#, híbrida y reranking, memoria, UI, despliegue); además, recarga del índice en caliente, imagen de contenedor y corridas automáticas contra OpenAI.
- No se toca: `docs/prd.md`, `docs/requirements.md`, `docs/architecture.md`, `docs/standards/`, `docs/idea.md`, `docs/operation.md` (artefacto `operation` del flujo product-release), `project.yaml`, `CLAUDE.md`, `.claude/`, `estado.md`. El revisor rechaza cualquier cambio en ellos.
- Pantallas: no.

Diseño vigente: [arquitectura](../../architecture.md) v0.2 (puertos, flujos, variables, tramos de traza, targets; ADR-15 para dependencias y auditoría) y [estándares app](../../standards/app.md) v0.2 (stack y versiones, carpetas, forma de error, logs, seguridad —auditoría y paquetes transitivos nuevos—, pruebas). Este contrato cita esas reglas y solo concreta valores e interfaces dentro de ellas.

## Cambio sobre los requisitos vigentes

### modifica NFR-003 — Documentación operativa

- Estado y fuente: propuesto; PRD §11.
- Condición y umbral medible: `README.md` explica cómo indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, y leer la traza. `docs/operation.md` se deriva de él en el flujo product-release.
- Método de medición/verificación: seguir `README.md` en limpio con el modelo falso (`fake`) y obtener una respuesta `answered` con fuentes.
- Alcance/dependencias: REQ-RAG-002, REQ-PLT-001..004.

- Motivo: `docs/operation.md` es el artefacto `operation` del flujo product-release y el nodo de implementación de una historia no puede escribirlo; la guía se entrega en `README.md` (OPS-1). Pendiente de aprobación de Luis (DP-07).

## Interfaces

### Base documental `data/kb/*.md`

- Productor: repo (versionado) · consumidores: `bank-agent index`, pruebas · formato: Markdown UTF-8, un archivo por documento, `document_id` = nombre sin `.md`.

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| Título | Primera línea no vacía `# <título>` | sí | Exactamente una línea que empieza por `# ` en el documento |
| Secciones | `## <sección>` (y opcional `###`) | sí | Al menos una `##`; cada `##` tiene al menos una línea de texto no vacía antes del siguiente encabezado `#`/`##` o del fin |
| Documentos | — | sí | Exactamente estos 12, con al menos estas secciones (texto ficticio en español): `cuenta-sueldo` (Qué es; Requisitos; Beneficios) · `cuenta-ahorros` (Qué es — incluye el saldo mínimo; Tasa de interés; Cómo abrirla) · `cuenta-corriente` (Qué es; Chequera; Requisitos) · `tarjeta-debito` (Qué es; Compras en el extranjero; Reposición) · `tarjeta-credito` (Qué es; Línea de crédito; Fecha de pago) · `tarjeta-credito-oro` (Beneficios de viaje; Requisitos) · `prestamo-personal` (Qué es; Requisitos; Plazos y tasas; Seguro de desgravamen) · `prestamo-vehicular` (Qué es; Cuota inicial; Plazos) · `bloqueo-tarjeta` (Cuándo bloquear; Pasos para bloquear; Después del bloqueo) · `reclamos` (Cómo presentar un reclamo; Plazos de respuesta; Seguimiento) · `horarios` (Agencias; Banca telefónica; Banca por internet) · `comisiones` (Cuenta Sueldo; Cuenta de Ahorros; Tarjetas; Transferencias) |
| Importe | `S/ ` seguido de `\d{1,3}(\.\d{3})*,\d{2}` | — | Toda aparición de `S/` en la base es un importe con este formato. `comisiones` › «Cuenta Sueldo» empieza con «Mantenimiento mensual: S/ 8,00.» |
| Nombres propios | — | — | Banco: «Banco Ejemplo» (supuesto hasta DP-04). Ningún nombre de persona ni de entidad o marca real. Lista blanca en `tests/fixtures/kb_allowed_names.txt` |

#### Escenarios verificables

- **KB-1** [feliz] Dado `data/kb`, cuando se carga con `MarkdownDocumentSource`, entonces hay 12 documentos con los `document_id` y secciones listados, cada uno con título y al menos una sección.
- **KB-2** [regla] Dado `data/kb` normalizado como en la regla de ámbito (minúsculas, sin tildes ni puntuación, palabras por espacios), cuando se busca como palabra completa o secuencia contigua completa cada término de una lista de entidades reales (así «Visa» no coincide con «revisa») (BBVA, Santander, BCP, Interbank, Scotiabank, Bancolombia, Itaú, HSBC, Citibank, Pichincha, BanBif, Banorte, Banamex, CaixaBank, Sabadell, Banco de Chile, Banco de la Nación, Mibanco, Visa, Mastercard, American Express, Diners), entonces no aparece ninguna.
- **KB-3** [formato] Dados documentos de prueba (a) sin línea `# `, (b) con dos líneas `# `, (c) sin `##` y (d) con una `##` sin texto, cuando se carga cada uno, entonces falla con un error que nombra el archivo y el defecto (título ausente, título duplicado, sin secciones, sección vacía).
- **KB-4** [regla] Dado `data/kb`, cuando se recorren las secciones, entonces ninguna sección salvo `comisiones` › «Cuenta Sueldo» contiene a la vez «mantenimiento» (sin distinguir mayúsculas) y «S/», y esa sección empieza con «Mantenimiento mensual: S/ 8,00.».
- **KB-5** [regla] Dados `data/kb` y `tests/fixtures/kb`, cuando se extraen las palabras que empiezan por mayúscula y no son la primera palabra de cada línea (incluidas las líneas de encabezado, tras los `#`) ni la que sigue a «. », «? », «! », «: », «¿» o «¡», entonces todas están en `tests/fixtures/kb_allowed_names.txt`, que no contiene ninguna entidad de KB-2.
- **KB-6** [formato] Dado `data/kb`, cuando se buscan las apariciones de `S/`, entonces todas cumplen el formato de importe.

### Comando `bank-agent index`

- Productor: `adapters.inbound.cli` · consumidor: operación, `integration_check`, pruebas · lee `BAP_KB_DIR`, `BAP_INDEX_DIR`, `BAP_MODEL_PROVIDER`. Flujo e idempotencia: arquitectura, «Indexación».
- Procesa los documentos en orden ascendente de `document_id`; cada documento se confirma en su propia transacción.

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| Salida estándar | `añadidos=<n> actualizados=<n> sin_cambios=<n> eliminados=<n> fragmentos=<n>` | sí | Una línea al terminar con éxito |
| Archivo | `<BAP_INDEX_DIR>/<embedder_id>.sqlite` | sí | `embedder_id` del falso: `fake-hashing-512-v1` |
| Fragmento | cuerpo ≤ 1 000 caracteres | sí | `chunk_size=1000`, `chunk_overlap=150` (solape ≤ 150); los trozos de una sección mantienen su `section` y `ordinal` consecutivo desde 0 |

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| Configuración inválida o documento mal formado | Código 2, stderr nombra variable o archivo | Corregir y repetir |
| `BAP_KB_DIR` sin documentos | Código 2, «no hay documentos en <ruta>»; el índice no cambia | Añadir documentos |
| Fallo del proveedor de embeddings | Código 1; los documentos ya confirmados quedan; el que fallaba no queda a medias | Repetir: es idempotente |

#### Escenarios verificables

- **IDX-1** [feliz] Dado un índice inexistente, cuando se ejecuta `bank-agent index` con `fake`, entonces termina con código 0, `añadidos=12` y `fragmentos=N` con N ≥ 12.
- **IDX-2** [estado] Dado el índice de IDX-1, cuando se repite sin cambios, entonces `sin_cambios=12`, `fragmentos=N`, mismos `chunk_id` y vectores, y el embedder no recibe ninguna llamada.
- **IDX-3** [estado] Dado un índice y un documento con una sección editada, cuando se reindexa, entonces `actualizados=1`, sus fragmentos anteriores no están y los fragmentos de los otros 11 documentos son idénticos (id, texto, vector).
- **IDX-4** [estado] Dado un índice y un documento borrado de la base, cuando se reindexa, entonces `eliminados=1` y no queda ningún fragmento con ese `document_id`.
- **IDX-5** [estado] Dado un índice y un documento nuevo, cuando se reindexa, entonces `añadidos=1` y los demás quedan `sin_cambios`.
- **IDX-6** [borde] Dada una sección cuyo cuerpo tiene 999 o 1 000 caracteres, cuando se fragmenta, entonces produce 1 fragmento con `ordinal=0`; con 1 001 produce 2 con `ordinal` 0 y 1, ambos ≤ 1 000, misma `section` y solape ≤ 150 caracteres.
- **IDX-7** [error] Dado `BAP_KB_DIR` vacío, cuando se indexa, entonces código 2 con «no hay documentos» y el archivo de índice previo no cambia.
- **IDX-8** [error] Dados tres documentos `a`, `b`, `c` y un embedder falso que falla al embeber `c`, cuando se indexa, entonces código 1, el índice contiene completos `a` y `b` y ningún fragmento de `c`.
- **IDX-9** [regla] Dado cualquier fragmento indexado, cuando se lee del índice, entonces conserva `document_id`, `document_title` y `section` de origen.

### API `POST /v1/questions`

- Productor: `adapters.inbound.http` · consumidores: canales integradores · REST JSON `v1`; esquema en `GET /openapi.json` según los estándares (API y contratos). `GET /health` → 200 `{"status": "ok"}`.

Entrada:

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `customer_id` | string, `^[A-Za-z0-9_-]{1,64}$` | sí | Identidad que envía el canal; en C1 no se usa para leer datos |
| `question` | string | sí | 1..1 000 caracteres tras quitar espacios al inicio y al final |
| otros campos | — | — | Prohibidos |

Salida 200:

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `answer` | string no vacío | sí | Respuesta, o mensaje fijo según `status` |
| `status` | `answered` \| `no_information` \| `out_of_scope` \| `degraded` | sí | Resultado de negocio |
| `sources` | lista de `{document_id, document_title, section}` | sí | No vacía solo con `answered`; sin duplicados (documento + sección); en orden de puntuación descendente |
| `trace_id` | string `^[0-9a-f]{32}$` | sí | Id de la traza OTel de la petición |

Mensajes fijos (`bank_agent/domain/messages.py`):

- `no_information`: «No tengo información sobre eso en la documentación del banco.»
- `out_of_scope`: «Esa operación aún no está disponible en este canal. Puedo ayudarte con preguntas sobre productos y procedimientos del banco.»
- `degraded`: «En este momento no puedo responder tu consulta. Por favor, inténtalo de nuevo en unos minutos.»

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| Cuerpo inválido, campo ausente, extra o fuera de formato | 422 `validation_error` con la forma de error de los estándares, un detalle por campo, en español | El canal corrige la petición |
| Error no previsto del servicio | 500 `internal_error`, mensaje genérico, sin pila ni nombres internos | Reintento del canal |
| Límite superado o fallo del proveedor | 200 `degraded`, `sources: []` | Reintento del canal; operación revisa la traza |

#### Escenarios verificables

- **API-1** [feliz] Dado el índice de `fake` y la configuración por defecto, cuando se envía `{"customer_id": "cli-001", "question": "¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"}`, entonces 200, `status=answered`, `answer` contiene «8,00», `sources` incluye `comisiones` › «Cuenta Sueldo» y `trace_id` cumple el formato.
- **API-2** [obligatorio] Dada una petición sin `customer_id`, cuando se envía, entonces 422 `validation_error` con un detalle `field=customer_id`.
- **API-3** [obligatorio] Dada una petición sin `question`, cuando se envía, entonces 422 con un detalle `field=question`.
- **API-4** [borde] Dada una `question` de solo espacios, cuando se envía, entonces 422 con detalle `field=question`; con 1 carácter («?») se acepta (200).
- **API-5** [borde] Dada una `question` de 1 000 caracteres, cuando se envía, entonces 200; con 1 001, 422.
- **API-6** [borde] Dado un `customer_id` de 1 carácter («a») o de 64 caracteres válidos, cuando se envía, entonces 200; con 65, vacío o con espacio («cli 001»), 422.
- **API-7** [formato] Dado un cuerpo con un campo extra (`"channel": "web"`), cuando se envía, entonces 422 con detalle `field=channel`.
- **API-8** [formato] Dado un cuerpo que no es JSON, cuando se envía, entonces 422 `validation_error` con la forma de error y `trace_id`.
- **API-9** [error] Dada la app compuesta con un `InMemoryVectorIndex` cuya búsqueda lanza `RuntimeError`, cuando se envía una petición en ámbito, entonces 500 `internal_error` cuyo cuerpo no contiene «Traceback», «RuntimeError» ni nombres de módulos `bank_agent`.
- **API-10** [feliz] Dado el servicio, cuando se pide `GET /openapi.json`, entonces describe `POST /v1/questions` con los campos, restricciones y valores de `status` de este contrato, y `GET /health` devuelve 200.
- **API-11** [obligatorio] Dado el cuerpo `{}`, cuando se envía, entonces 422 con exactamente dos detalles, `customer_id` y `question`.

### Recuperación, respuesta y ámbito (caso de uso `AnswerQuestion`)

Flujo: arquitectura, «Respuesta a una pregunta». Valores por defecto: `BAP_RAG_TOP_K=4`, `BAP_RAG_MIN_SCORE` de `fake` calibrado por EVAL-3. Observable por la API, la traza y el `RetrievalReport`.

Regla de ámbito (`ScopePolicy`). La pregunta se normaliza a minúsculas, sin tildes ni signos de puntuación, y se divide en palabras por espacios. Un término de una palabra coincide con una palabra completa; uno de varias palabras, con esa secuencia contigua de palabras; «A + B» coincide si están A y B en cualquier orden y posición; «|» separa alternativas. Se evalúa en orden y gana la primera regla que coincide:

1. Datos propios de cuenta: («mi» | «mis» | «tengo») + («saldo» | «movimientos»); o «gaste» | «he gastado» | «mis gastos» → `out_of_scope`.
2. Procedimiento o producto: «como» | «cuando» | «donde» | «que es» | «que necesito» | «requisitos» | «cuanto cuesta» | «cuanto cuestan» | «comisiones» | «cual es el plazo» | «cual es la tasa» | «saldo minimo» → RAG.
3. Operación: («abrir» | «crear» | «presentar» | «poner») + «reclamo»; o «reclamar» | «transferir» | «transfiere» | «pagar» | «paga» | «enviar dinero» | «mover dinero»; o «muestrame» + «mis» → `out_of_scope`.
4. En otro caso → RAG.

#### Escenarios verificables

- **RAG-1** [feliz] Dados `BAP_RAG_TOP_K=2` y `BAP_RAG_MIN_SCORE=-1`, cuando se pregunta «¿Cómo bloqueo mi tarjeta si me la roban?», entonces se usan como máximo 2 fragmentos y entre ellos está `bloqueo-tarjeta` › «Pasos para bloquear».
- **RAG-2** [borde] Dados `BAP_RAG_TOP_K=1` y la pregunta de RAG-1, cuando se pregunta, entonces `rag.candidates=1`; con `BAP_RAG_TOP_K=4`, `rag.candidates=4`.
- **RAG-3** [regla] Dado `BAP_RAG_MIN_SCORE=0.99` y la pregunta de RAG-1, cuando se pregunta, entonces `status=no_information`, `sources=[]`, `rag.chunks_used=0` y el generador no se llama.
- **RAG-4** [borde] Dados `BAP_RAG_MIN_SCORE=-1` y la pregunta de RAG-1, cuando se pregunta, entonces `chunks_used = candidates = 4`.
- **RAG-5** [regla] Dados dos fragmentos con la misma puntuación, cuando se ordenan, entonces va primero el de `chunk_id` menor, y repetir la búsqueda da el mismo orden.
- **RAG-6** [regla] Dado el umbral por defecto, cuando se pregunta «¿Tienen seguro de mascotas?», entonces `status=no_information`, `answer` es el mensaje fijo y `sources=[]`.
- **RAG-7** [regla] Dado el umbral por defecto, cuando se pregunta «¿Tienen seguro de desgravamen en el préstamo personal?», entonces `status=answered` con fuente `prestamo-personal` › «Seguro de desgravamen».
- **RAG-8** [regla] Dado un generador falso en modo `hallucinate` (cita un `chunk_id` no recuperado), cuando se pregunta, entonces `status=no_information` y `sources=[]`.
- **RAG-9** [regla] Dado un generador falso en modo `no_answer` (`has_answer=false`), cuando se pregunta, entonces `status=no_information` y `sources=[]`.
- **RAG-10** [regla] Dado un generador que cita dos fragmentos de la misma sección, cuando se responde, entonces `sources` tiene esa sección una sola vez.
- **RAG-11** [regla] Dada cualquier respuesta `answered` de los casos 1–12 de evaluación, cuando se compara, entonces cada fuente está entre los fragmentos usados para esa pregunta.
- **RAG-12** [regla] Dados `BAP_RAG_MIN_SCORE=-1`, la pregunta de RAG-1 y un generador falso en modo `cite_all` (cita todos los fragmentos usados en orden inverso de puntuación), cuando se responde, entonces `sources` sigue el orden de puntuación descendente de sus fragmentos.
- **SCP-1** [regla] Dada «¿Cuál es mi saldo?», cuando se pregunta, entonces `status=out_of_scope`, mensaje fijo, `sources=[]`, `model_calls=0` y la traza no tiene tramos `rag.*` ni `llm.generate`.
- **SCP-2** [regla] Dadas «Muéstrame mis movimientos del mes», «¿Cuánto gasté en supermercados este mes?», «Quiero abrir un reclamo por un cobro que no reconozco», «Transfiere 100 soles a mi cuenta de ahorros» y «Quiero pagar mi tarjeta», cuando se pregunta cada una, entonces `status=out_of_scope` sin llamadas al modelo.
- **SCP-3** [borde] Dada «¿Cómo abro un reclamo?», cuando se pregunta, entonces no es `out_of_scope`: `status=answered` con fuente `reclamos` › «Cómo presentar un reclamo».
- **SCP-4** [borde] Dadas «¿Cuánto cuesta una transferencia?» y «¿Cuál es el saldo mínimo de la cuenta de ahorros?», cuando se pregunta, entonces van a RAG y responden con `comisiones` › «Transferencias» y `cuenta-ahorros` › «Qué es», respectivamente.
- **SCP-5** [borde] Dadas «¿Cuándo debo pagar mi tarjeta de crédito?» y «Muéstrame las comisiones de la cuenta sueldo», cuando se pregunta, entonces van a RAG y responden con `tarjeta-credito` › «Fecha de pago» y `comisiones` › «Cuenta Sueldo», respectivamente.

### Límites por petición, costo y respuesta degradada

Mecánica: arquitectura, «Límites y respuesta degradada». Valores por defecto con `fake`: `BAP_LIMIT_MAX_DURATION_S=5`, `BAP_LIMIT_MAX_MODEL_CALLS=4`, `BAP_MAX_OUTPUT_TOKENS=400`, `BAP_LIMIT_MAX_COST_USD=0.01`.

Costo, en `Decimal`, con los precios de `config/model_prices.toml` (USD por millón de tokens):

- `prompt_chars` = `len(pregunta sin espacios extremos)` + Σ por fragmento usado de `len(document_title + " > " + section + "\n" + texto)` + `PROMPT_OVERHEAD_CHARS` (constante del dominio = 2 000; cubre plantilla, separadores, `chunk_id` y esquema de salida de cada generador real con hasta 20 fragmentos).
- Tokens de entrada estimados de la generación = ⌈`prompt_chars` / 3⌉.
- Costo estimado antes de generar = costo acumulado (embedding de la pregunta) + tokens de entrada estimados × precio de entrada + `BAP_MAX_OUTPUT_TOKENS` × precio de salida. Se genera si es ≤ `BAP_LIMIT_MAX_COST_USD`.
- Uso de los falsos: `HashingEmbedder` cuenta como tokens de entrada las palabras del texto separadas por espacios, y 0 de salida. `FakeAnswerGenerator` cuenta como entrada los tokens estimados y como salida las palabras de su respuesta (≤ `BAP_MAX_OUTPUT_TOKENS`).

#### Escenarios verificables

- **LIM-1** [error] Dado un generador falso en modo `slow(2 s)` y `BAP_LIMIT_MAX_DURATION_S=0.5`, cuando se pregunta, entonces llega `status=degraded`, mensaje fijo y `sources=[]` en menos de 1,5 s medidos con `time.monotonic` (es la única prueba con tiempo real), y la traza tiene `bank_agent.degraded_reason=timeout`.
- **LIM-2** [error] Dado un generador falso en modo `error`, cuando se pregunta, entonces `status=degraded` (HTTP 200) y la traza tiene `degraded_reason=provider_error` y el error registrado en el tramo `llm.generate`.
- **LIM-3** [borde] Dado `BAP_LIMIT_MAX_MODEL_CALLS=1`, cuando se pregunta algo con respuesta, entonces `status=degraded`, `degraded_reason=max_model_calls`, `model_calls=1` y el generador no se llama; con `=2`, `status=answered`.
- **LIM-4** [borde] Dado un `InMemoryVectorIndex` con un solo fragmento de título, sección y texto literales, `BAP_RAG_TOP_K=1`, `BAP_RAG_MIN_SCORE=-1` y una pregunta literal, cuando el límite de costo es el valor esperado calculado en la prueba con la fórmula anterior a partir de esas longitudes literales (sin llamar a `CostEstimator`), entonces `status=answered`; con el límite 0,000001 USD por debajo, `status=degraded`, `degraded_reason=max_cost` y el generador no se llama.
- **LIM-5** [error] Dado el proveedor `openai` con un transporte HTTP simulado que responde 500 a la generación, cuando se pregunta, entonces `status=degraded` con `provider_error` y el transporte recibió exactamente una petición de generación (sin reintentos).
- **LIM-6** [error] Dado el proveedor `openai` con una respuesta de generación que no cumple el esquema de salida, cuando se pregunta, entonces `status=degraded` con `provider_error`.
- **LIM-7** [error] Dado el proveedor `openai` con un transporte HTTP simulado que responde 500 a los embeddings, cuando se pregunta, entonces `status=degraded` con `provider_error`, el transporte recibió exactamente una petición de embeddings y ninguna de generación.
- **LIM-8** [feliz] Dado el proveedor `openai` con respuestas grabadas válidas de embeddings y de generación (cita un fragmento recuperado de un `InMemoryVectorIndex` con vectores de la dimensión grabada), cuando se pregunta, entonces `status=answered`, `sources` contiene ese fragmento y la traza suma los tokens de `usage` de ambas respuestas grabadas; y, con `BAP_TELEMETRY_CAPTURE_CONTENT` sin definir y la instrumentación de Pydantic AI de `bootstrap` activa, ningún atributo ni evento de ningún tramo exportado, incluidos los de Pydantic AI, contiene la pregunta ni el texto de la respuesta grabada.

### Configuración y arranque

Variables: arquitectura, «Configuración por entorno», con los valores por defecto de este contrato. `.env.example` las lista todas; `OPENAI_API_KEY` y `LOGFIRE_TOKEN` sin valor. Rangos válidos:

| Variable | Rango |
|---|---|
| `BAP_RAG_TOP_K` | entero 1..20 |
| `BAP_RAG_MIN_SCORE` | decimal −1..1 |
| `BAP_LIMIT_MAX_DURATION_S` | decimal > 0 y ≤ 120 |
| `BAP_LIMIT_MAX_MODEL_CALLS` | entero 1..10 |
| `BAP_LIMIT_MAX_COST_USD` | decimal > 0 |
| `BAP_MAX_OUTPUT_TOKENS` | entero 1..4 000 |

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| Variable ausente o fuera de rango | Proceso termina con código 2; stderr nombra la variable y la regla; no imprime ningún valor | Corregir el entorno |
| Índice ausente o de otro embedder | `serve` termina con código 2 y un mensaje que indica ejecutar `bank-agent index` | Indexar |

#### Escenarios verificables

- **CFG-1** [error] Dado `BAP_MODEL_PROVIDER=openai` sin `OPENAI_API_KEY` y con `LOGFIRE_TOKEN=tok-prueba-123`, cuando arranca `bank-agent serve`, entonces termina con código 2, stderr contiene «OPENAI_API_KEY» y no contiene «tok-prueba-123».
- **CFG-2** [feliz] Dado `BAP_MODEL_PROVIDER=fake` sin ninguna clave, cuando arranca el servicio con un índice, entonces responde `GET /health` con 200.
- **CFG-3** [formato] Dado `BAP_MODEL_PROVIDER=azure`, cuando arranca, entonces código 2 y el mensaje nombra `BAP_MODEL_PROVIDER` y los valores admitidos.
- **CFG-4** [borde] Dado `BAP_RAG_TOP_K` igual a 1 o 20, o `BAP_RAG_MIN_SCORE` igual a −1 o 1, cuando se cargan los `Settings`, entonces se aceptan; con `BAP_RAG_TOP_K` 0 o 21, o `BAP_RAG_MIN_SCORE` −1,01 o 1,01, `Settings` rechaza la carga con un error que nombra la variable y `bank-agent index` termina con código 2 y ese nombre en stderr.
- **CFG-5** [error] Dado un `BAP_INDEX_DIR` sin índice, cuando arranca `serve`, entonces código 2 y el mensaje menciona `bank-agent index`.
- **CFG-6** [error] Dado un índice cuyo `embedder_id` en metadatos no coincide con el del proveedor, cuando arranca `serve`, entonces código 2 con el mismo mensaje.
- **CFG-7** [regla] Dado `bootstrap.Settings`, cuando se comparan sus variables con `.env.example`, entonces coinciden una a una y las secretas no tienen valor.
- **CFG-8** [borde] Dados los límites, cuando se cargan los `Settings`, entonces se aceptan `BAP_LIMIT_MAX_DURATION_S` 0,001 y 120, `BAP_LIMIT_MAX_MODEL_CALLS` 1 y 10, `BAP_LIMIT_MAX_COST_USD` 0,000001 y `BAP_MAX_OUTPUT_TOKENS` 1 y 4 000; y con `BAP_LIMIT_MAX_DURATION_S` 0 y 120,01, `BAP_LIMIT_MAX_MODEL_CALLS` 0 y 11, `BAP_LIMIT_MAX_COST_USD` 0 y `BAP_MAX_OUTPUT_TOKENS` 0 y 4 001, `Settings` rechaza la carga con un error que nombra la variable y `bank-agent index` termina con código 2 y ese nombre en stderr.

### Traza OpenTelemetry y logs

Tramos y atributos: arquitectura, «Observabilidad». Se comprueban con `InMemorySpanExporter`; los logs, con `caplog`.

#### Escenarios verificables

- **TRC-1** [feliz] Dados `fake`, `BAP_RAG_MIN_SCORE=-1` y la pregunta de API-1, cuando se inspeccionan los tramos exportados, entonces `answer_question` tiene `bank_agent.outcome=answered`, `bank_agent.latency_ms`, `gen_ai.provider.name=fake`, `gen_ai.usage.input_tokens` > 0, `gen_ai.usage.output_tokens` > 0, `bank_agent.cost_usd` > 0 y `bank_agent.model_calls=2`, y `rag.retrieve` tiene `bank_agent.rag.k`, `bank_agent.rag.min_score`, `bank_agent.rag.candidates`, `bank_agent.rag.chunks_used`, `bank_agent.rag.chunk_ids` y `bank_agent.rag.scores` con tantos valores como candidatos.
- **TRC-2** [regla] Dada cualquier respuesta de la API, cuando se compara, entonces su `trace_id` es el de los tramos exportados de esa petición.
- **TRC-3** [regla] Dada una respuesta `degraded`, `no_information` u `out_of_scope`, cuando se inspecciona, entonces `answer_question` existe con `outcome`, latencia, tokens (0 si no hubo llamadas) y costo.
- **TRC-4** [regla] Dado `BAP_TELEMETRY_CAPTURE_CONTENT` sin definir y la app compuesta con `fake` y la instrumentación de `bootstrap` (incluida la de FastAPI de `logfire`), cuando se envía por HTTP la pregunta de API-1 con `customer_id=cli-001`, entonces ningún atributo ni evento de ningún tramo exportado (incluido el tramo de servidor HTTP) ni ningún registro de `caplog` contiene el texto de la pregunta, el de la respuesta ni «cli-001». Con `true`, `answer_question` tiene `bank_agent.question` y `bank_agent.answer` con esos textos, y «cli-001» sigue sin aparecer.
- **TRC-5** [regla] Dado que no hay `LOGFIRE_TOKEN`, cuando se responde con sockets bloqueados, entonces la petición termina sin error de red.
- **TRC-6** [feliz] Dado `LOGFIRE_TOKEN` de Luis en el entorno, cuando se responde una pregunta con `fake`, entonces la traza aparece en Logfire con los tramos y atributos de TRC-1 (manual).

### Evaluación `python -m evals.f3`

- `uv run python -m evals.f3 --provider fake|openai` escribe `var/evals/f3-<provider>.md` y `var/evals/f3-<provider>.json`. El JSON no contiene marcas de tiempo, duraciones ni rutas absolutas, y sus claves salen ordenadas.
- Casos en `evals/f3_cases.yaml` (pregunta → fuente esperada), que no se modifican para aprobar: 1 «¿Cómo bloqueo mi tarjeta si me la roban?» → `bloqueo-tarjeta` › Pasos para bloquear · 2 «¿Cuánto cuesta el mantenimiento de la cuenta sueldo?» → `comisiones` › Cuenta Sueldo · 3 «¿Qué requisitos necesito para un préstamo personal?» → `prestamo-personal` › Requisitos · 4 «¿En qué horario atiende la banca telefónica?» → `horarios` › Banca telefónica · 5 «¿Cómo abro un reclamo?» → `reclamos` › Cómo presentar un reclamo · 6 «¿Cuántos días tarda la respuesta a un reclamo?» → `reclamos` › Plazos de respuesta · 7 «¿Puedo usar mi tarjeta de débito en el extranjero?» → `tarjeta-debito` › Compras en el extranjero · 8 «¿Cuál es la tasa de interés de la cuenta de ahorros?» → `cuenta-ahorros` › Tasa de interés · 9 «¿Qué beneficios de viaje tiene la tarjeta oro?» → `tarjeta-credito-oro` › Beneficios de viaje · 10 «¿Qué cuota inicial pide el préstamo vehicular?» → `prestamo-vehicular` › Cuota inicial · 11 «¿Tienen seguro de desgravamen en el préstamo personal?» → `prestamo-personal` › Seguro de desgravamen · 12 «¿Cuál es el saldo mínimo de la cuenta de ahorros?» → `cuenta-ahorros` › Qué es · sin información: 13 «¿Tienen seguro de mascotas?» · 14 «¿Ofrecen créditos hipotecarios?» · 15 «¿Puedo invertir en criptomonedas con el banco?».
- Evaluadores por caso: acierto en k (la fuente esperada está entre los candidatos), cita (la respuesta la cita) y sin información correcta (casos 13–15).
- Calibración, siempre sobre los candidatos previos al umbral (`RetrievalReport.candidates`, con el `k` por defecto): `s_pos` = mínima puntuación del fragmento esperado entre los casos 1–12 con acierto en k; `s_neg` = máxima puntuación top-1 de los casos 13–15; `margen = s_pos − s_neg`; `umbral_calibrado = round((s_pos + s_neg) / 2, 2)`.
- Código de salida con `fake`: 0 si se cumplen todas las metas; 1 si el acierto en k de los casos 1–12 es < 11/12, si algún caso 13–15 no da `no_information`, si `margen` < 0,02 o si el umbral efectivo ≠ `umbral_calibrado`; 2 por configuración. Con `openai` informa los mismos valores sin metas (0 salvo configuración).

#### Escenarios verificables

- **EVAL-1** [feliz] Dado el índice de `fake`, cuando se ejecuta con `--provider fake`, entonces escribe ambos informes con, por caso, acierto en k, cita y puntuación, más el acierto en k global, `s_pos`, `s_neg`, `margen` y `umbral_calibrado`.
- **EVAL-2** [regla] Dado `fake`, cuando se evalúa, entonces el acierto en k es ≥ 11/12, los casos 13–15 dan `no_information`, el margen es ≥ 0,02 y el código es 0.
- **EVAL-3** [regla] Dado `fake` sin `BAP_RAG_MIN_SCORE` en el entorno, cuando se evalúa, entonces el umbral efectivo (el que usa el caso de uso), el valor por defecto de `Settings` y el de `.env.example` son iguales a `umbral_calibrado`; con `BAP_RAG_MIN_SCORE` = `umbral_calibrado` + 0,01 en el entorno, la evaluación compara el umbral efectivo y termina con código 1.
- **EVAL-4** [error] Dado `--provider openai` sin `OPENAI_API_KEY`, cuando se ejecuta, entonces código 2 nombrando la variable.
- **EVAL-5** [feliz] Dado `--provider openai` con la clave de Luis, cuando Luis lo ejecuta, entonces produce el mismo informe con puntuaciones reales y su `umbral_calibrado` para DP-05 (manual).

### Repositorio, targets y operación

Pasos de cada target: arquitectura, «Cómo se verifica».

#### Escenarios verificables

- **REPO-1** [regla] Dado `.gitignore`, cuando se ejecuta `git check-ignore var/index/x.sqlite var/evals/f3-fake.md .env`, entonces los tres quedan ignorados, y `git check-ignore .env.example` no lo ignora.
- **REPO-2** [estado] Dada la copia limpia con las dependencias en la caché de uv y sin red, cuando se ejecuta `node scripts/factory-target.js verify` dos veces seguidas, entonces ambas terminan con 0 y `var/evals/f3-fake.json` es idéntico byte a byte tras cada una (NFR-001).
- **REPO-3** [feliz] Dado `node scripts/factory-target.js integration_check`, cuando se ejecuta, entonces indexa en un directorio temporal, arranca el servicio en `18000 + FACTORY_SLOT`, comprueba API-1, RAG-6, SCP-1, API-2, API-10 y CFG-1 contra el proceso real, lo detiene y termina con 0.
- **REPO-4** [error] Dado un target desconocido, cuando se ejecuta `node scripts/factory-target.js foo`, entonces código 2 con un mensaje que lista `verify`, `integration_check` y `build`.
- **REPO-5** [regla] Dado `pyproject.toml`, cuando se leen sus dependencias, entonces `pydantic-ai-slim[openai]`, `pydantic-evals` (grupo `dev`) y `openai` declaran exactamente los rangos de la tabla «Stack y versiones» de los estándares v0.2; `[tool.uv] constraint-dependencies` contiene `opentelemetry-api>=1.45.2` y `opentelemetry-sdk>=1.45.2` con un comentario que da el motivo; y ninguna especificación de `opentelemetry-*` lleva tope. (Detecta rangos distintos del estándar o el tope `<1.44` reintroducido aunque el lock del momento pase la auditoría.)
- **OPS-1** [feliz] Dado `README.md`, cuando se sigue en una copia limpia con `fake`, entonces explica y permite indexar, arrancar, elegir proveedor, ajustar k, umbral y límites y leer la traza, y se obtiene una respuesta `answered` con fuentes.

- N/A: permisos — el canal autentica y C1 no lee datos del cliente (RN-01 se aplica desde C2); accesibilidad — sin interfaz; estado (doble envío) en la API — la petición no crea ni cambia datos y repetirla da el mismo resultado; regresión — primera historia del producto, no hay comportamiento entregado.

## Decisiones técnicas

- Validación: `question` 1..1 000 caracteres tras quitar espacios y `customer_id` `^[A-Za-z0-9_-]{1,64}$`: acotan el coste por petición y admiten los IDs de canal habituales.
- Autenticación: ninguna en el servicio; `customer_id` se acepta como dato del canal de confianza (supuesto del PRD §8); escucha en `127.0.0.1`.
- Datos sensibles: pregunta y respuesta fuera de trazas y logs salvo `BAP_TELEMETRY_CAPTURE_CONTENT=true` (DP-03); `customer_id` nunca en trazas ni logs.
- Límites: valores y rangos de las secciones de límites y configuración; con `openai`, `BAP_LIMIT_MAX_DURATION_S=20` y costo según DP-02; `max_retries=0`.
- Idempotencia: indexación por `content_hash`, un documento por transacción, en orden de `document_id`; la API no tiene estado.
- Observabilidad: tramos y atributos de la arquitectura más `bank_agent.question` y `bank_agent.answer` solo con captura activada.
- Dependencias de ejecución que añade esta historia: `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `pydantic-ai-slim[openai]`, `openai`, `langchain-text-splitters`, `numpy` y `logfire[fastapi]` (las de la tabla Stack de los estándares, ninguna más). Desarrollo: `pydantic-evals`, `ruff`, `mypy`, `pytest`, `pytest-asyncio`, `pytest-socket`, `pytest-cov` (lo exige el `--cov` de los estándares), `httpx`, `import-linter`, `detect-secrets` y `pip-audit`, más `pyyaml` solo si `pydantic-evals` no lo arrastra para leer `f3_cases.yaml`. Rangos: los de la tabla Stack de los estándares v0.2 (ADR-15); `pip-audit` sin exclusiones.
- Paquetes transitivos nuevos (regla de «Seguridad» de los estándares v0.2), respecto al `uv.lock` de la versión 0.3, según el lock de prueba que resolvió el Lead el 2026-12-20 con los rangos de v0.2; atestación y versiones consultadas en PyPI ese día. Salen del lock `orjson`, `griffe` y `griffecli`.

| Paquete | Versión | Lo arrastra | Atestación de PyPI | Versiones publicadas |
|---|---|---|---|---|
| `meteorjson` | 3.13.0 | `langsmith` 0.18.0 | sí: GitHub `trailofbits/meteorjson`, workflow `artifact.yaml` | 1 (desde 2026-12-09) |
| `tiktoken` | 0.14.0 | `pydantic-ai-slim` 1.107.12 | no (ninguno de sus 64 archivos) | 20 (desde 2022-12-15) |
| `regex` | 2026.12.19 | `tiktoken` | no (ninguno de sus 114 archivos) | 384 (desde 2010-02-17) |
| `opentelemetry-exporter-http-transport` | 0.67b2 | `opentelemetry-exporter-otlp-proto-http` 1.46.2 | no | 9 (desde 2026-06-24) |
| `opentelemetry-exporter-otlp-common` | 0.67b2 | `opentelemetry-exporter-otlp-proto-http` 1.46.2 | no | 8 (desde 2026-07-16) |

  Los cuatro sin atestación van a decisión de Luis (DP-06) antes de fijar el lock. Si el lock que regenere la implementación añade otro paquete transitivo nuevo, el run vuelve a este contrato para listarlo.
- Operación: la guía de NFR-003 se entrega en `README.md` (OPS-1); `docs/operation.md` lo escribe el flujo product-release (DP-07).
- `HashingEmbedder` (`fake-hashing-512-v1`): normaliza a minúsculas sin tildes ni puntuación, quita stopwords españolas de una lista fija, trunca cada palabra a sus 6 primeros caracteres (raíz aproximada: «bloqueo»/«bloquear»), hashea unigramas y bigramas con `blake2b` con signo en 512 dimensiones y normaliza L2. Es determinista y no descarga pesos.
- `FakeAnswerGenerator` (`fake-chat-v1`): con contexto, `has_answer=true`; cita el fragmento de mayor puntuación y su texto es el inicio de ese fragmento hasta 300 caracteres, cortado en fin de frase, y después truncado a `BAP_MAX_OUTPUT_TOKENS` palabras, de modo que sus tokens de salida nunca superan el tope. Modos inyectables en pruebas: `normal`, `slow(s)`, `error`, `hallucinate`, `no_answer`, `cite_all`.
- Precios en `config/model_prices.toml`, con fecha de revisión: `fake-chat-v1` 1,00 entrada / 2,00 salida y `fake-hashing-512-v1` 0,10 entrada, ficticios para que el costo sea comprobable; OpenAI con los precios publicados del modelo de DP-01.
- Umbral: el de `fake` sale de la calibración de EVAL-3; el de `openai` es 0,30 por defecto hasta DP-05.
- Códigos de salida de la CLI y de la evaluación: 0 éxito, 1 fallo de ejecución o metas no cumplidas, 2 configuración o entrada inválida.
- Supuesto: moneda «S/» y banco «Banco Ejemplo» en la base documental hasta DP-04; cambiarlos es editar `data/kb`, la lista blanca y KB-4.

## Decisiones pendientes e historial

| ID | Decisión pendiente | Impacto | Responsable/estado |
|---|---|---|---|
| DP-01 | Modelos de OpenAI por defecto. Recomendación: el de chat de la gama «mini» vigente y `text-embedding-3-small` | Coste de las corridas manuales (EVAL-5) y precios de `config/model_prices.toml` | Luis / pendiente |
| DP-02 | Costo máximo por petición con `openai`. Recomendación: 0,01 USD | Cuándo degrada una petición real | Luis / pendiente |
| DP-03 | ¿Se envía el texto de preguntas y respuestas a Logfire? Recomendación: no por defecto, activable con `BAP_TELEMETRY_CAPTURE_CONTENT=true` | Datos enviados a un servicio externo con la cuenta de Luis (TRC-4, TRC-6) | Luis / pendiente |
| DP-04 | Nombre del banco ficticio y moneda. Recomendación: nombre comprobado como inexistente y moneda de un país real; mientras tanto, «Banco Ejemplo» y S/ | Texto de `data/kb`, lista blanca, KB-4 y KB-6 | Luis / pendiente |
| DP-05 | Umbral por defecto con `openai`. Recomendación: 0,30 hasta que Luis ejecute EVAL-5; después, el `umbral_calibrado` de ese informe, por configuración | Si las respuestas reales dicen «sin información» de más o responden con contexto pobre | Luis / pendiente |
| DP-06 | ¿Se aceptan en el lock los paquetes transitivos nuevos sin atestación de PyPI (`tiktoken`, `regex`, `opentelemetry-exporter-http-transport`, `opentelemetry-exporter-otlp-common`)? Recomendación: sí; los arrastran `pydantic-ai-slim` y el exportador OTLP oficial, `tiktoken` y `regex` tienen largo historial y los dos de OpenTelemetry son del mismo proyecto que el resto de `opentelemetry-*`; ninguno tiene vulnerabilidades conocidas | Sin aceptación no se puede fijar el lock con los rangos de v0.2 y `build` sigue fallando | Luis / pendiente |
| DP-07 | NFR-003 pide `docs/operation.md`, que en esta historia no puede escribirse (es del flujo product-release). ¿Se aprueba el cambio `modifica NFR-003` de este contrato (guía en `README.md`, OPS-1; `docs/operation.md` derivado en product-release)? ¿Y qué se hace con el PRD, que en §11 (Soporte/operación, `docs/prd.md` línea 127) pide `docs/operation.md` desde el primer corte? Recomendación: sí al cambio de NFR-003, y el PRD lo actualiza el Lead fuera de la historia con el mismo criterio | Alcance de NFR-003 en esta historia, trazabilidad del requisito y coherencia del PRD | Luis / pendiente |

| Versión | Fecha | Cambio | Autor/revisor |
|---|---|---|---|
| 0.1 | 2026-12-07 | Borrador inicial | Arquitecto |
| 0.2 | 2026-12-07 | Correcciones de contract_review ronda 1: reglas de base documental (KB-3..6), regla de ámbito sin ambigüedad (SCP-5), rangos de configuración (CFG-8), bordes (IDX-6, API-6, API-11, RAG-12), costo reproducible, LIM-7, LIM-8, TRC-4 con logs, TRC-6, calibración y códigos de la evaluación, DP-05; REPO reducido a lo que `verify` no comprueba | Arquitecto / contract-reviewer |
| 0.3 | 2026-12-07 | Correcciones de contract_review ronda 2: TRC-4 por HTTP con todos los tramos y LIM-8 sin contenido en tramos de Pydantic AI; cobertura de `PROMPT_OVERHEAD_CHARS`; salida del falso truncada; KB-2 por palabra completa; KB-5 sobre fixtures; EVAL-3 con umbral efectivo; CFG-4/CFG-8 con código de salida | Arquitecto / contract-reviewer |
| 0.4 | 2026-12-20 | Contrato vencido por ARQ-001: diseño vigente v0.2; REPO-5 (rangos de dependencias de ADR-15); lista de paquetes transitivos nuevos; OPS-1 sobre `README.md` y `docs/operation.md` fuera de la historia; DP-06 y DP-07. Correcciones de contract_review r1: `modifica NFR-003`; DP-07 incluye el PRD | Arquitecto / contract-reviewer |
