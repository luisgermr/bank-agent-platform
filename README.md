# Bank Agent Platform

Plataforma de referencia para llevar un agente de IA a producción: el agente de un banco ficticio, empaquetado como API (REST y gRPC) y SDK versionados, con la capa de modelos aislada del dominio (ports & adapters), resiliencia (retries, circuit breaker, fallback entre modelos, límites de ejecución y costo) y observabilidad con OpenTelemetry.

Estado: primer corte implementado (HU-001): preguntas sobre productos y procedimientos con RAG por REST (`POST /v1/questions`). La idea, el PRD, los requisitos y la arquitectura están en `docs/`.

Stack previsto: Python 3.12 · LangGraph · Pydantic AI · LangChain · FastAPI · gRPC · OpenTelemetry · Azure OpenAI / Anthropic · cliente C#.

## Guía de operación

Todos los datos son ficticios. Esta guía cubre cómo indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, y leer la traza.

### Requisitos

- [`uv`](https://docs.astral.sh/uv/) 0.5 o superior (instala Python 3.12 y las dependencias desde `uv.lock`).
- Node.js 18 o superior, solo para los targets de verificación (`scripts/factory-target.js`).
- Sin red ni claves con el proveedor `fake`: es el modo por defecto y el que usan las pruebas.

### Puesta en marcha (proveedor `fake`)

Desde la raíz del repositorio:

```bash
uv sync                      # instala las dependencias fijadas en uv.lock
uv run bank-agent index      # indexa data/kb en var/index (idempotente)
uv run bank-agent serve      # escucha en 127.0.0.1:8000 (BAP_PORT)
```

`bank-agent index` imprime una línea como
`añadidos=12 actualizados=0 sin_cambios=0 eliminados=0 fragmentos=37`. Repetirlo sin cambios da
`sin_cambios=12`. Tras reindexar hay que reiniciar el servicio (no hay recarga en caliente).

Con el servicio en marcha, en otra terminal (el puerto por defecto es 8000; se cambia con `BAP_PORT`):

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/v1/questions \
  -H "content-type: application/json" \
  -d '{"customer_id": "cli-001", "question": "Cuanto cuesta el mantenimiento de la cuenta sueldo?"}'
```

El ejemplo va sin tildes porque `curl` de Windows no envía UTF-8 desde la línea de comandos; el servicio entiende las preguntas con o sin tildes. Con tildes, enviar el cuerpo desde un archivo UTF-8 (`-d @pregunta.json`).

En PowerShell: `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/questions -ContentType "application/json; charset=utf-8" -Body '{"customer_id":"cli-001","question":"¿Cuánto cuesta el mantenimiento de la cuenta sueldo?"}'`.

La respuesta esperada tiene `status` `answered`, un `answer` con «8,00», `sources` con
`comisiones` › `Cuenta Sueldo` y un `trace_id` de 32 caracteres hexadecimales. El esquema completo
(campos, restricciones y valores de `status`) está en `GET /openapi.json`.

#### Estados de la respuesta (HTTP 200)

| `status` | Significado | `sources` |
|---|---|---|
| `answered` | Respuesta con la documentación del banco | No vacía |
| `no_information` | La documentación no cubre la pregunta (o el modelo no pudo respaldarla) | Vacía |
| `out_of_scope` | Operación de cuenta, reclamo o dinero: aún no disponible en este canal | Vacía |
| `degraded` | Límite superado o fallo del proveedor; reintentar | Vacía |

Los errores HTTP tienen siempre la forma `{"error": {"code", "message", "details", "trace_id"}}`:
422 `validation_error` (un detalle por campo), 404 `not_found`, 500 `internal_error` (sin pila ni
nombres internos).

### Elegir el proveedor de modelos

`BAP_MODEL_PROVIDER` elige a la vez generador y embeddings:

| Valor | Uso | Requisitos |
|---|---|---|
| `fake` (defecto) | Pruebas, CI y desarrollo sin coste | Ninguno |
| `openai` | Respuestas reales | `OPENAI_API_KEY` en el entorno; red |

Con `openai`: `BAP_OPENAI_CHAT_MODEL` (por defecto `gpt-4o-mini`) y
`BAP_OPENAI_EMBEDDING_MODEL` (por defecto `text-embedding-3-small`). Los precios que usa el límite
de costo están en `config/model_prices.toml` (USD por millón de tokens, con fecha de revisión):
actualizarlos es operación, no código.

Cada proveedor de embeddings tiene su propio índice (`var/index/<embedder_id>.sqlite`). Al cambiar
de proveedor o de modelo de embeddings hay que ejecutar `bank-agent index` con la nueva
configuración; si no, `bank-agent serve` termina con código 2 pidiendo indexar.

```bash
export OPENAI_API_KEY=...        # nunca en el repositorio ni en .env.example
BAP_MODEL_PROVIDER=openai uv run bank-agent index
BAP_MODEL_PROVIDER=openai uv run bank-agent serve
```

La clave solo se lee del entorno (o de un `.env` local no versionado) y nunca se imprime.

### Ajustar recuperación y límites

Todas son variables de entorno (lista completa y valores por defecto en `.env.example`). Una
variable fuera de rango hace terminar el proceso con código 2 y un mensaje que nombra la variable
y la regla, sin imprimir su valor.

| Variable | Defecto | Rango | Efecto |
|---|---|---|---|
| `BAP_RAG_TOP_K` | 4 | 1..20 | Fragmentos candidatos (k) |
| `BAP_RAG_MIN_SCORE` | 0,32 con `fake`; 0,30 con `openai` | −1..1 | Descarta fragmentos con menor similitud; si ninguno la supera, `no_information` |
| `BAP_LIMIT_MAX_DURATION_S` | 5 (`fake`), 20 (`openai`) | > 0 y ≤ 120 | Tiempo máximo por petición; al superarlo, `degraded` (`timeout`) |
| `BAP_LIMIT_MAX_MODEL_CALLS` | 4 | 1..10 | Llamadas al modelo por petición (cada pregunta usa 2) |
| `BAP_LIMIT_MAX_COST_USD` | 0,01 | > 0 | Costo máximo estimado por petición, antes de generar |
| `BAP_MAX_OUTPUT_TOKENS` | 400 | 1..4000 | Tope de tokens de salida |
| `BAP_KB_DIR`, `BAP_INDEX_DIR`, `BAP_PRICES_FILE` | `data/kb`, `var/index`, `config/model_prices.toml` | — | Rutas |
| `BAP_PORT` | 8000 (más el valor de `FACTORY_SLOT` si está definida) | 1..65535 | Puerto HTTP (el servicio escucha solo en `127.0.0.1`) |

Los umbrales de `fake` y `openai` no son comparables (escalas de similitud distintas). El de `fake`
sale de la evaluación:

```bash
uv run python -m evals.f3 --provider fake     # escribe var/evals/f3-fake.md y .json
```

El informe muestra por caso el acierto en k, la cita y la puntuación, más `s_pos`, `s_neg`,
`margen` y `umbral_calibrado`. Termina con 1 si las metas no se cumplen o si el umbral efectivo no
coincide con el calibrado. Con `--provider openai` (corrida manual, con coste, requiere
`OPENAI_API_KEY` e índice de OpenAI) informa los mismos valores sin metas: el `umbral_calibrado` de
ese informe es el valor a poner en `BAP_RAG_MIN_SCORE` para `openai`.

### Leer la traza y los logs

Cada petición genera una traza OpenTelemetry. `trace_id` de la respuesta (y del error HTTP) es el
identificador de esa traza.

- Tramos: `POST /v1/questions` (servidor HTTP) → `answer_question` → `rag.embed_query`,
  `rag.retrieve` y `llm.generate` (estos dos últimos solo si se ejecutan).
- `answer_question`: `bank_agent.outcome` (`answered` | `no_information` | `out_of_scope` |
  `degraded`), `bank_agent.degraded_reason` (`timeout`, `max_model_calls`, `max_cost`,
  `provider_error`), `bank_agent.latency_ms`, `gen_ai.usage.input_tokens`,
  `gen_ai.usage.output_tokens`, `bank_agent.cost_usd`, `bank_agent.model_calls` y
  `gen_ai.provider.name`.
- `rag.retrieve`: `bank_agent.rag.k`, `bank_agent.rag.min_score`, `bank_agent.rag.candidates`,
  `bank_agent.rag.chunks_used`, `bank_agent.rag.chunk_ids` y `bank_agent.rag.scores`
  (puntuaciones de los candidatos, en orden): sirven para ajustar k y el umbral.
- Sin `LOGFIRE_TOKEN` las trazas se muestran en la consola del servicio y no salen de la máquina.
  Con `LOGFIRE_TOKEN` en el entorno se exportan además a Pydantic Logfire; buscar por `trace_id`.
- Por defecto no se registra la pregunta, la respuesta ni `customer_id` (ni en trazas ni en logs).
  `BAP_TELEMETRY_CAPTURE_CONTENT=true` añade `bank_agent.question` y `bank_agent.answer` al tramo
  `answer_question` (y contenido en las trazas de Pydantic AI); `customer_id` nunca se registra.
- Logs: `logging` estándar; `WARNING` por cada respuesta degradada, con su motivo y `trace_id`.

### Códigos de salida

| Código | Significado |
|---|---|
| 0 | Éxito |
| 1 | Fallo de ejecución (p. ej. el proveedor de embeddings falló al indexar; repetir es seguro) o metas de evaluación no cumplidas |
| 2 | Configuración o entrada inválida (variable fuera de rango, clave ausente, documento mal formado, índice ausente o de otro embedder, base documental vacía) |

### Targets de verificación

```bash
node scripts/factory-target.js verify              # formato, estilo, tipos, capas, secretos, pruebas, evaluación F3 (sin red)
node scripts/factory-target.js integration_check   # indexa, arranca el servicio real en el puerto 18000 (más `FACTORY_SLOT`) y lo comprueba
node scripts/factory-target.js build               # lock, paquete y auditoría de dependencias (requiere red)
```

`verify` e `integration_check` fuerzan el proveedor `fake` y quitan `OPENAI_API_KEY` y
`LOGFIRE_TOKEN` del entorno; las dependencias deben estar en la caché de uv.

### Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `serve` termina con código 2 y menciona `bank-agent index` | No hay índice para el proveedor configurado o es de otro embedder: ejecutar `bank-agent index` con la misma configuración |
| Respuestas `no_information` para preguntas que la base cubre | Umbral demasiado alto: revisar `bank_agent.rag.scores` en la traza y bajar `BAP_RAG_MIN_SCORE` |
| Respuestas con contexto pobre | Umbral demasiado bajo: subirlo (con `openai`, usar el `umbral_calibrado` de `evals.f3`) |
| `degraded` frecuente | Ver `bank_agent.degraded_reason` en la traza: ajustar el límite correspondiente o revisar el proveedor |
| Salida con caracteres raros en Windows | Usar una terminal UTF-8 (`chcp 65001`) |
