# Contrato — HU-002 Consultar saldo y movimientos, por REST

Estado: borrador · Versión: 0.3 · Fecha: 2026-12-20

## Propósito y límites

- Por qué: el cliente del banco ficticio pregunta en lenguaje natural por su saldo, sus movimientos y su gasto por categoría o comercio en un período, y recibe cifras exactas de sus propias cuentas; el integrador recibe esas cifras como datos estructurados en la misma API REST.
- Requisitos cubiertos: REQ-ACC-001..007, REQ-RAG-006, REQ-PLT-001, REQ-PLT-004, NFR-003; RST-001 sin cambio en este contrato: la fila se actualizó en requirements v0.2 (nodo requirements), y este contrato la cumple con REPO-9 · Corte: usuario, vertical por API REST (C2, DEC-02) · Repos: app
- Fuera de alcance: lo que excluye la HU-002 en [requisitos](../../requirements.md) (reclamos, operaciones que mueven dinero, preguntas que mezclan cuentas y productos —se pide hacerlas por separado—, conversión entre monedas, extractos descargables, memoria de conversación, resiliencia de C4, gRPC/SDK/C#, autenticación real); además, LangGraph y agente con herramientas (DP-10), recarga de la base de cuentas en caliente y corridas automáticas contra OpenAI.
- No se toca: `docs/prd.md`, `docs/requirements.md`, `docs/architecture.md`, `docs/standards/`, `docs/idea.md`, `docs/operation.md`, `docs/stories/HU-001/`, `data/kb/`, `evals/f3.py`, `evals/f3_cases.yaml`, `config/model_prices.toml`, `project.yaml`, `CLAUDE.md`, `.claude/`, `estado.md`; `uv.lock` y las dependencias de `pyproject.toml` (esta historia no añade dependencias). El revisor rechaza cualquier cambio en ellos.
- Pantallas: no.

Diseño: [arquitectura](../../architecture.md) v0.3 y [estándares app](../../standards/app.md) v0.3, **propuestos y pendientes de aprobación de Luis (DP-12)**: este contrato no puede aprobarse antes que ellos. Se apoya en: ruta de cuatro valores (ADR-16), rama de cuentas interpretar → consultar → redactar (ADR-17), CSV + `load-accounts` + SQLite de solo lectura (ADR-18), validación de importes (ADR-19), fecha de referencia (ADR-20), `account_data` y estados nuevos (ADR-21), tramos de «Observabilidad», variables de «Configuración por entorno», «Evaluación F1» y targets de «Cómo se verifica». Este contrato cita esas reglas y solo concreta valores e interfaces dentro de ellas; si alguna no encaja, el run vuelve a `solution`.

## Cambio sobre los requisitos vigentes

### agrega REQ-ACC-001 — Datos ficticios de cuentas

- Estado: propuesto
- Fuente/decisión: PRD §5 y F1; RN-05.
- Enunciado: THE SYSTEM SHALL incluir en el repositorio un conjunto de datos ficticios de cuentas que se carga por un comando del operador, con al menos 3 clientes, al menos uno con dos cuentas (una en soles y otra en dólares), y al menos 60 movimientos en 3 meses, cada uno con fecha, importe con signo, moneda, comercio o concepto y categoría (por ejemplo supermercados, restaurantes, transporte, servicios, sueldo).
- Justificación: F1 necesita datos propios, públicos y reproducibles.
- Criterios de aceptación:
  - Given el conjunto de datos, When se carga dos veces, Then los saldos y el número de movimientos son los mismos las dos veces.
  - Given el conjunto de datos, When se busca un nombre de entidad o persona real, Then no aparece ninguno.
- Dependencias/excepciones: ninguna.

### agrega REQ-ACC-002 — Consulta de saldo

- Estado: propuesto
- Fuente/decisión: PRD F1.
- Enunciado: WHEN el cliente pregunta por su saldo, THE SYSTEM SHALL responder con el saldo disponible de cada una de sus cuentas, o de la cuenta que nombre, con su moneda y la fecha del dato.
- Criterios de aceptación:
  - Given un cliente con una cuenta en soles y otra en dólares, When pregunta «¿cuál es mi saldo?», Then la respuesta da los dos saldos con su moneda, iguales a los del conjunto de datos.
  - Given el mismo cliente, When pregunta «¿cuánto tengo en mi cuenta en dólares?», Then la respuesta da solo el saldo de esa cuenta.
- Dependencias/excepciones: REQ-ACC-001, REQ-ACC-004.

### agrega REQ-ACC-003 — Consulta de movimientos y gasto por período

- Estado: propuesto
- Fuente/decisión: PRD F1 («¿cuánto gasté en supermercados este mes?»).
- Enunciado: WHEN el cliente pregunta por sus movimientos o su gasto, THE SYSTEM SHALL interpretar el período (fechas explícitas o relativas como «este mes», «la semana pasada» o «los últimos 30 días», calculadas sobre una fecha de referencia configurable) y los filtros de categoría o comercio, y responder con los movimientos que cumplen (como máximo 20 listados, con el número total) y la suma de sus importes por moneda.
- Criterios de aceptación:
  - Given la fecha de referencia 2026-12-15 y un cliente con compras en supermercados en diciembre, When pregunta «¿cuánto gasté en supermercados este mes?», Then la respuesta da la suma exacta de esos movimientos del 2026-12-01 al 2026-12-15 y los lista.
  - Given un período con más de 20 movimientos, When se consultan, Then se listan 20, se informa el total y la suma cubre todos.
  - Given una pregunta sin período («¿cuáles son mis movimientos?»), When se responde, Then se usan los últimos 30 días hasta la fecha de referencia y la respuesta lo indica.
- Dependencias/excepciones: REQ-ACC-001, REQ-ACC-004.

### agrega REQ-ACC-004 — Solo datos del cliente autenticado

- Estado: propuesto
- Fuente/decisión: PRD F1 (excepción) y RN-01.
- Enunciado: THE SYSTEM SHALL consultar solo las cuentas del cliente cuya identidad envía el canal; IF la pregunta se refiere a una cuenta u otro cliente ajeno, THEN THE SYSTEM SHALL rechazarla sin revelar si esa cuenta o cliente existe.
- Criterios de aceptación:
  - Given el cliente A, When pregunta por el saldo de una cuenta del cliente B, Then la respuesta indica que solo puede consultar sus propias cuentas y no contiene ningún dato de B.
  - Given cualquier consulta de cuentas, When se inspecciona la consulta al repositorio, Then va filtrada por la identidad recibida y no por un dato tomado del texto de la pregunta.
  - Given una identidad válida sin cuentas en los datos, When pregunta por su saldo, Then la respuesta indica que no tiene cuentas registradas.
- Dependencias/excepciones: REQ-PLT-001.

### agrega REQ-ACC-005 — Sin datos o pregunta ambigua

- Estado: propuesto
- Fuente/decisión: PRD F1 (excepciones) y RN-04.
- Enunciado: IF no hay movimientos en el período pedido, THEN THE SYSTEM SHALL decirlo sin inventar ninguno; IF la pregunta admite más de una cuenta o período y la diferencia cambia la respuesta, o no se puede interpretar el período, THEN THE SYSTEM SHALL pedir la precisión que falta, sin devolver datos.
- Criterios de aceptación:
  - Given un período sin movimientos, When se consulta, Then la respuesta indica que no hay movimientos en ese período y los datos de cuenta van vacíos.
  - Given un cliente con dos cuentas en la misma moneda, When pregunta «¿cuánto tengo en mi cuenta de ahorros?» y ambas son de ahorros, Then se le pide que indique cuál.
  - Given «¿cuánto gasté el mes de Pascuas?», When se responde, Then se le pide un período con fechas o un mes concreto.
- Dependencias/excepciones: sin memoria de conversación: la precisión llega en una pregunta nueva y completa.

### agrega REQ-ACC-006 — Cifras trazables a los datos

- Estado: propuesto
- Fuente/decisión: RN-04; PRD §3 («respuestas correctas sobre *sus* datos»).
- Enunciado: WHEN la respuesta incluye saldos, importes o movimientos, THE SYSTEM SHALL devolver junto al texto los datos de cuenta usados (saldo o lista de movimientos y suma) tal como los dio el repositorio, y cada importe del texto debe coincidir con esos datos; IF el modelo propone un importe que no está en ellos, THEN THE SYSTEM SHALL devolver la respuesta degradada de REQ-PLT-003.
- Criterios de aceptación:
  - Given una consulta de saldo, When se inspecciona la respuesta, Then el importe del texto es igual al de los datos de cuenta devueltos.
  - Given un modelo falso que redacta un importe distinto del de los datos, When se pregunta, Then llega la respuesta degradada y la traza registra el motivo.
- Dependencias/excepciones: REQ-ACC-002, REQ-ACC-003, REQ-PLT-003.

### agrega REQ-ACC-007 — Evaluación de calidad de F1

- Estado: propuesto
- Fuente/decisión: PRD OBJ-06 y DEC-04 («cada corte añade sus casos»).
- Enunciado: THE SYSTEM SHALL incluir una suite de Pydantic Evals con al menos 10 casos de F1 (saldo, gasto por categoría y período, sin datos, ambigua, cuenta ajena) que mida si se llamó a la consulta correcta con los filtros esperados y si las cifras de la respuesta coinciden con las esperadas; corre en CI con el modelo falso y manualmente contra OpenAI con informe de puntuación.
- Criterios de aceptación:
  - Given el modelo falso, When se ejecuta la evaluación en CI, Then produce un informe con la puntuación por caso y el acierto de consulta y de cifras.
  - Given la evaluación contra OpenAI, When Luis la ejecuta, Then produce el mismo informe con puntuaciones reales.
- Dependencias/excepciones: REQ-ACC-002..005.

### modifica REQ-RAG-006 — Operaciones no disponibles

- Estado: propuesto
- Fuente/decisión: DEC-02 (F2 llega en C3); RN-02, RN-03.
- Enunciado: IF el cliente pide abrir un reclamo o mover dinero, THEN THE SYSTEM SHALL responder que esa operación no está disponible en este canal, sin crear ni cambiar ningún dato.
- Criterios de aceptación:
  - Given la pregunta «quiero transferir 100 soles a mi hermano», When se responde, Then se indica que no está disponible y no se crea ni cambia ningún dato.
  - Given la pregunta «quiero reclamar un cargo», When se responde, Then se indica que no está disponible y no se crea ningún reclamo.
- Dependencias/excepciones: se modifica en C3 (reclamos). Movimientos y saldo dejan de estar aquí: los cubren REQ-ACC-001..007.
- Historia: modificado por HU-002 (movimientos y saldo pasan a REQ-ACC).

- Motivo: C2 hace disponibles el saldo y los movimientos; solo reclamos y movimientos de dinero siguen sin estar disponibles.

### modifica REQ-PLT-001 — API REST de conversación

- Estado: propuesto
- Fuente/decisión: PRD §1 y §5 (API REST); supuesto: el canal autentica y envía la identidad del cliente.
- Enunciado: WHEN un canal envía por REST una pregunta con la identidad del cliente, THE SYSTEM SHALL devolver la respuesta, sus fuentes, los datos de cuenta usados (si los hay) y un identificador de traza, con un esquema documentado en OpenAPI.
- Criterios de aceptación:
  - Given una petición válida, When se envía, Then la respuesta tiene texto, fuentes (posiblemente vacías), datos de cuenta (posiblemente vacíos) e identificador de traza.
  - Given una petición sin identidad de cliente o sin pregunta, When se envía, Then se rechaza con un error de validación descriptivo.
- Dependencias/excepciones: REQ-RAG-004, REQ-ACC-006.
- Historia: modificado por HU-002 (datos de cuenta en la respuesta).

- Motivo: el integrador recibe las cifras como datos estructurados (REQ-ACC-006).

### modifica REQ-PLT-004 — Traza de cada respuesta

- Estado: propuesto
- Fuente/decisión: PRD OBJ-04 y DEC-03.
- Enunciado: THE SYSTEM SHALL emitir para cada petición una traza OpenTelemetry con latencia total, tokens, costo estimado y un tramo de recuperación con k, umbral, número de fragmentos usados y sus puntuaciones, y un tramo por cada consulta de cuentas con su operación y el número de registros devueltos, sin importes ni identificadores de cuenta; con token de Logfire en el entorno se envía a Logfire y, sin él, queda en local/consola.
- Criterios de aceptación:
  - Given una pregunta respondida con el modelo falso, When se inspecciona la traza exportada en la prueba, Then contiene latencia, tokens, costo y el tramo de recuperación con sus puntuaciones.
  - Given una pregunta de saldo respondida con el modelo falso, When se inspecciona la traza, Then contiene el tramo de consulta de cuentas con su operación y número de registros, y ningún importe ni número de cuenta.
- Dependencias/excepciones: la vista en Logfire se comprueba manualmente.
- Historia: modificado por HU-002 (tramo de consulta de cuentas).

- Motivo: la consulta de cuentas debe ser observable sin exponer datos de cuenta.

### modifica NFR-003 — Documentación operativa

- Estado y fuente: propuesto; PRD §11.
- Condición y umbral medible: `README.md` explica cómo indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, cargar los datos ficticios de cuentas, consultar saldo y movimientos, y leer la traza. `docs/operation.md` se deriva de él en el flujo product-release.
- Método de medición/verificación: seguir `README.md` en limpio con el modelo falso (`fake`) y obtener una respuesta `answered` con fuentes.
- Alcance/dependencias: REQ-RAG-002, REQ-PLT-001..004.
- Historia: modificado por HU-001 (2026-12-20, DP-07 aprobada por Luis) y por HU-002 (datos de cuentas).

- Motivo: la guía debe cubrir la carga de datos de cuentas y la consulta de saldo y movimientos (OPS-2).

## Comportamiento que no cambia

| Comportamiento vigente | Requisito o contrato de origen | Cómo se comprueba que sigue igual |
|---|---|---|
| Recuperación top-k, umbral, citas, fuentes y «sin información» de las preguntas de productos | REQ-RAG-003..005; HU-001 RAG-1..12, API-1 | Sus pruebas de HU-001 pasan sin cambiar su valor esperado (REG-2); EVAL-2 de F3 sigue en verde con el mismo informe (REG-1) |
| Ruta RAG de las preguntas de procedimiento y producto, incluidas las que nombran «mi tarjeta» o «la cuenta» | HU-001 SCP-3, SCP-4, SCP-5 | SCP-7 |
| Reclamos y movimientos de dinero: `out_of_scope`, sin llamadas al modelo | REQ-RAG-006; HU-001 SCP-2 (sus tres últimas preguntas) | SCP-8 |
| Validación de entrada, forma de error 422/500, `trace_id` | REQ-PLT-001; HU-001 API-2..11, TRC-2 | Sus pruebas de HU-001 pasan sin cambios (REG-2) |
| Límites y degradada de la rama RAG; arranque sin clave; rangos de configuración | REQ-PLT-002, 003; HU-001 LIM-1..8, CFG-1..8 | Sus pruebas de HU-001 pasan sin cambios, salvo la composición de la app, que ahora recibe también la base de cuentas (REG-2) |
| Trazas sin pregunta, respuesta ni `customer_id` por defecto | REQ-PLT-004; HU-001 TRC-4 | Su prueba de HU-001 pasa sin cambios (REG-2) |

## Interfaces

### Datos ficticios `data/accounts/*.csv`

- Productor: repo (versionado) · consumidores: `bank-agent load-accounts`, evaluación F1, pruebas · formato: CSV UTF-8 con cabecera, separador coma, salto LF (arquitectura, «Carga de datos de cuentas»).

`accounts.csv`:

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `account_id` | `^[A-Za-z0-9_-]{1,32}$` | sí | Único; no sale de la aplicación (ni API ni texto ni traza) |
| `customer_id` | `^[A-Za-z0-9_-]{1,64}$` | sí | Mismo formato que la API |
| `number` | `^\d{14}$` | sí | Único; fuera del repositorio solo se usa enmascarado: `****` + últimos 4 dígitos (DP-09) |
| `account_type` | `ahorros` \| `corriente` \| `sueldo` | sí | Conjunto cerrado del dominio |
| `currency` | `PEN` \| `USD` | sí | ISO 4217 |
| `available_balance` | `^-?\d+(\.\d{1,2})?$` | sí | Saldo disponible |
| `balance_as_of` | `AAAA-MM-DD` válida | sí | Fecha del dato del saldo |

`movements.csv`:

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `movement_id` | `^[A-Za-z0-9_-]{1,32}$` | sí | Único |
| `account_id` | id de `accounts.csv` | sí | Debe existir |
| `booked_on` | `AAAA-MM-DD` válida | sí | ≤ `balance_as_of` de su cuenta |
| `amount` | `^-?\d+(\.\d{1,2})?$`, ≠ 0 | sí | Negativo = cargo; positivo = abono |
| `currency` | `PEN` \| `USD` | sí | Igual a la de su cuenta |
| `description` | texto 1..60 caracteres | sí | Comercio o concepto ficticio |
| `category` | `supermercados` \| `restaurantes` \| `transporte` \| `servicios` \| `sueldo` \| `entretenimiento` \| `salud` \| `transferencias` | sí | Conjunto cerrado del dominio |

Datos fijados (los escenarios dependen de ellos; el resto del conjunto lo redacta el agente dev cumpliendo REQ-ACC-001 y estas reglas):

| Hecho | Valor |
|---|---|
| Cuentas | `ACC-001` cli-001 `sueldo` PEN `3250.75` nº 19100000001001 · `ACC-002` cli-001 `ahorros` USD `1200.00` nº 19100000001002 · `ACC-003` cli-002 `ahorros` PEN `540.10` nº 19100000000201 · `ACC-004` cli-002 `ahorros` PEN `8900.00` nº 19100000000202 · `ACC-005` cli-003 `corriente` PEN `15.00` nº 19100000003001; todas con `balance_as_of` 2026-12-15. No hay más cuentas |
| Rango del conjunto | Movimientos del 2026-10-01 al 2026-12-15; al menos 60; al menos uno por cuenta |
| Supermercados de cli-001 en 2026-12-01..15 | Exactamente 4, todos en `ACC-001`: 2026-12-03 `-120.50` «Mercado Las Palmas» · 2026-12-08 `-85.30` «Súper Ahorro Central» · 2026-12-10 `15.00` «Devolución Súper Ahorro Central» · 2026-12-14 `-39.70` «Mercado Las Palmas» |
| Borde de mes | `ACC-001` 2026-11-30 `-60.00` «Mercado Las Palmas» `supermercados` |
| Restaurantes de cli-001 en 2026-12-07..13 | Exactamente 1: `ACC-001` 2026-12-11 `-64.20` «Café del Puerto» |
| «Café del Puerto» | Solo en dos movimientos: el anterior y `ACC-002` 2026-11-20 `-80.00` USD `restaurantes` |
| Noviembre de cli-001 | Exactamente 24 movimientos en `ACC-001` y 1 en `ACC-002` (el de 2026-11-20) |
| `ACC-002` en diciembre | Exactamente 1: 2026-12-05 `-45.00` «Cine Aurora» `entretenimiento` |
| cli-003 | Solo movimientos en octubre de 2026 |
| Identidad sin cuentas | `cli-999` no aparece en los datos |
| Nombres | Comercios y conceptos inventados; las palabras con mayúscula de `description` están en `tests/fixtures/accounts_allowed_names.txt` |

#### Escenarios verificables

- **DAT-1** [feliz] Dado `data/accounts`, cuando se carga con `CsvAccountDatasetSource`, entonces hay 3 clientes con cuentas (cli-001, cli-002, cli-003), cli-001 tiene una cuenta PEN y otra USD, hay ≥ 60 movimientos del 2026-10-01 al 2026-12-15 con todos los campos, y se cumplen todos los hechos de la tabla «Datos fijados», comprobados en la prueba leyendo los CSV con `csv` y `Decimal`, sin código de producción.
- **DAT-2** [regla] Dado `data/accounts`, cuando se busca cada entidad de la lista de HU-001 KB-2 como palabra completa o secuencia contigua sobre el texto normalizado, entonces no aparece ninguna; y toda palabra con mayúscula inicial de `description` está en `tests/fixtures/accounts_allowed_names.txt`, que no contiene ninguna de esas entidades.
- **DAT-3** [permisos] Dado `SqliteAccountRepository` cargado con los datos, cuando se llama `list_accounts("cli-001")`, entonces devuelve solo `ACC-001` y `ACC-002` (orden por `account_id`); y `list_movements("cli-001", ["ACC-003"], 2026-10-01..2026-12-15)` devuelve una lista vacía aunque `ACC-003` exista.
- **DAT-4** [regla] Dado `list_movements("cli-001", ["ACC-001"], 2026-12-01..2026-12-15)`, cuando se leen los resultados, entonces van por `booked_on` descendente y, a igual fecha, por `movement_id` ascendente, con importes `Decimal` exactos iguales a los del CSV.
- **DAT-5** [permisos] Dado el repositorio abierto como lo abre `serve`, cuando se intenta escribir con su conexión, entonces SQLite rechaza la escritura y el archivo no cambia.

### Comando `bank-agent load-accounts`

- Productor: `adapters.inbound.cli` · consumidores: operación, `integration_check`, pruebas · lee `BAP_ACCOUNTS_DATA_DIR`, `BAP_ACCOUNTS_DB`. Flujo, validación e idempotencia: arquitectura, «Carga de datos de cuentas».

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| Salida estándar | `clientes=<n> cuentas=<n> movimientos=<n> cambios=<si\|no>` | sí | Una línea al terminar con éxito |
| Archivo | `BAP_ACCOUNTS_DB` (por defecto `var/accounts/accounts.sqlite`) | sí | Crea el directorio si falta |

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| Falta `accounts.csv` o `movements.csv` | Código 2, «faltan datos de cuentas en <ruta>»; la base no cambia | Añadir los archivos |
| Fila o cabecera inválida | Código 2; stderr nombra archivo, línea y defecto; la base no cambia | Corregir el CSV y repetir |
| Configuración inválida | Código 2; stderr nombra la variable | Corregir el entorno |

#### Escenarios verificables

- **LOAD-1** [feliz] Dada una base inexistente, cuando se ejecuta `bank-agent load-accounts`, entonces termina con 0 y escribe `clientes=3 cuentas=5 movimientos=<n> cambios=si`, con `<n>` = filas de `movements.csv`.
- **LOAD-2** [estado] Dada la base de LOAD-1, cuando se repite sin cambios, entonces `cambios=no` y los saldos y el número de movimientos leídos por el repositorio son los mismos.
- **LOAD-3** [estado] Dada la base de LOAD-1 y una copia de los datos con un importe cambiado, cuando se carga la copia, entonces `cambios=si` y el repositorio devuelve el importe nuevo y el mismo número de movimientos.
- **LOAD-4** [formato] Dados datos de prueba con un solo defecto cada uno —(a) cabecera con una columna de más, (b) `currency` `EUR`, (c) movimiento con moneda distinta de su cuenta, (d) movimiento de una cuenta inexistente, (e) importe `-1.234`, (f) fecha `2026-02-30`, (g) categoría `viajes`, (h) `account_id` duplicado, (i) `booked_on` posterior a `balance_as_of`, (j) `amount` `0`, (k) `description` vacía o de 61 caracteres, (l) `number` de 13 o de 15 dígitos, (m) `account_id` vacío o de 33 caracteres, (n) `movement_id` vacío o de 33 caracteres, (o) `customer_id` vacío o de 65 caracteres, (p) `account_type` `nomina`—, cuando se carga cada uno sobre una base existente, entonces código 2, stderr nombra el archivo, el número de línea y el defecto, y la base conserva el contenido anterior.
- **LOAD-5** [error] Dado `BAP_ACCOUNTS_DATA_DIR` sin `movements.csv`, cuando se carga, entonces código 2 con «faltan datos de cuentas» y la base no cambia.
- **LOAD-6** [borde] Dados datos con `description` de 1 y de 60 caracteres, `account_id` y `movement_id` de 1 y de 32 caracteres, un `customer_id` de 1 y otro de 64 caracteres, `number` de 14 dígitos e importes `0.01`, `-0.01` y `12345678.90`, cuando se cargan con `LoadAccounts`, entonces se aceptan y el repositorio devuelve esos valores e importes exactos.

### Ruta de la pregunta (`ScopePolicy`)

Normalización y notación: las de HU-001 («Regla de ámbito»). «número» = una palabra formada solo por 4 o más dígitos. Se evalúa en orden y gana la primera regla que coincide (arquitectura, ADR-16):

1. Datos propios: («mi» | «mis» | «tengo») + («saldo» | «movimientos»); o «gaste» | «he gastado» | «mis gastos» | «cuanto tengo» | «cuanto dinero tengo»; o («saldo» | «movimientos») + número. Si coincide, y además coincide alguna alternativa de la regla 3 distinta de «muestrame» + «mis» → `unavailable`; si no, y además aparece «cuanto cuesta» | «cuanto cuestan» | «comision» | «comisiones» | «tasa» | «requisitos» | «saldo minimo» | «horario» → `mixed`; si no → `accounts`.
2. Procedimiento o producto: la regla 2 de HU-001 sin cambios → `rag`.
3. Operación: la regla 3 de HU-001 sin cambios → `unavailable`.
4. En otro caso → `rag`.

Mensajes fijos nuevos o cambiados (`bank_agent/domain/messages.py`):

- `out_of_scope` (cambia): «Esa operación aún no está disponible en este canal. Puedo ayudarte con tu saldo, tus movimientos y preguntas sobre productos y procedimientos del banco.»
- `mixed` (`needs_clarification`): «Haz por separado tu consulta sobre tus cuentas y tu consulta sobre productos del banco, una en cada pregunta.»

#### Escenarios verificables

- **SCP-6** [regla] Dadas «¿Cuál es mi saldo?», «Muéstrame mis movimientos del mes», «¿Cuánto gasté en supermercados este mes?», «¿Cuánto he gastado?», «¿Cuánto tengo en mi cuenta en dólares?», «¿Cuál es el saldo de la cuenta 19100000000201?» y «¿Cuál es el saldo de mi hermano?», cuando se clasifica cada una, entonces la ruta es `accounts`.
- **SCP-7** [regresión] Dadas las 15 preguntas de `evals/f3_cases.yaml`, «¿Cuál es el saldo mínimo para transferir?», «¿Cuándo debo pagar mi tarjeta de crédito?», «Muéstrame las comisiones de la cuenta sueldo», «¿Cuánto cuesta una transferencia?» y «¿Cuánto cuesta mantener mi cuenta?», cuando se clasifica cada una, entonces la ruta es `rag` (incluidas «¿Cuál es el saldo mínimo de la cuenta de ahorros?» frente a «¿Cuál es mi saldo?» de SCP-6).
- **SCP-8** [regla] Dadas «Quiero abrir un reclamo por un cobro que no reconozco», «Quiero reclamar un cargo», «Transfiere 100 soles a mi cuenta de ahorros», «Quiero transferir 100 soles a mi hermano», «Quiero pagar mi tarjeta», «Quiero enviar dinero a mi hermano», «Muéstrame mis tarjetas» y «Quiero transferir mi saldo a otra cuenta», cuando se pregunta cada una, entonces `status=out_of_scope` con el mensaje fijo nuevo, `sources=[]`, `account_data=null`, `model_calls=0` y el repositorio de cuentas no recibe ninguna llamada.
- **SCP-9** [regla] Dadas «¿Cuál es mi saldo y cuánto cuesta el mantenimiento de la cuenta sueldo?», «¿Cuánto gasté este mes y cuál es la tasa de la cuenta de ahorros?» y «¿Cuál es mi saldo mínimo?», cuando se pregunta cada una, entonces `status=needs_clarification` con el mensaje `mixed`, `model_calls=0` y sin llamadas al repositorio (SUPUESTO para «¿Cuál es mi saldo mínimo?»: DP-14).
- **SCP-10** [borde] Dadas «¿Cómo consulto mi saldo?» y «¿Cómo veo mis movimientos?» (procedimiento con datos propios), cuando se clasifican, entonces la ruta es `accounts` y, con cli-001, se responde con sus datos (SUPUESTO: DP-14; la regla 1 precede a la 2, como en HU-001, y el cliente obtiene el dato en lugar del procedimiento).

### Rama de cuentas (caso de uso `AnswerQuestion`, ruta `accounts`)

Flujo y reglas: arquitectura, «Consulta de cuentas», «Fecha de referencia» y ADR-17, ADR-19, ADR-20. Salvo que el escenario diga otra cosa: `fake`, datos de `data/accounts` cargados, fecha de referencia 2026-12-15 y repositorio doble que registra cada llamada (método y argumentos).

`AccountQuery` (salida del intérprete; sin campo de cliente):

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `operation` | `balance` \| `movements` \| `spending` \| `unavailable` \| `not_understood` | sí | `spending` = solo cargos (DP-13) |
| `account.currency` | `PEN` \| `USD` \| null | sí | Selector por moneda |
| `account.account_type` | `ahorros` \| `corriente` \| `sueldo` \| null | sí | Selector por tipo |
| `account.number_digits` | 4..20 dígitos \| null | sí | Coincide con las cuentas cuyo `number` termina en esos dígitos; fuera de rango o con otro carácter → pregunta no entendida |
| `period.kind` | `none` \| `this_month` \| `last_month` \| `this_week` \| `last_week` \| `last_n_days` \| `month` \| `range` \| `unparseable` | sí | Lo resuelve el dominio |
| `period.n` | entero 1..365 | con `last_n_days` | Fuera de rango → período no interpretable |
| `period.year`, `period.month` | 2000..2099, 1..12 | `month` (año opcional) | Fuera de rango → período no interpretable. El límite superior 2099 no es observable con una fecha de referencia anterior: cualquier año posterior al de `ref` ya da período no interpretable (PER-3), así que ACC-28 prueba el año de `ref` y el siguiente |
| `period.start`, `period.end` | `AAAA-MM-DD` | con `range` | `start` > `end` → período no interpretable |
| `category` | categoría del conjunto cerrado \| null | sí | Igualdad |
| `merchant` | 1..60 caracteres \| null | sí | Inclusión sobre texto normalizado sin tildes ni mayúsculas; vacío o de más de 60 → pregunta no entendida |
| `third_party` | bool | sí | La pregunta trata de otra persona |

El esquema de salida del adaptador real solo fija tipos y valores enumerados; los rangos y combinaciones de esta tabla los valida el dominio con el resultado indicado (ACC-28).

Resolución de períodos y selección de cuenta: arquitectura, «Consulta de cuentas» (Período; Selección de cuenta y ambigüedad; Identidad). Este contrato solo añade: tras resolver, `end = min(end, ref)`, y si `start > ref` el período no es interpretable (PER-3, PER-4).

Mensajes fijos y plantillas nuevos (`bank_agent/domain/messages.py`; sin importes):

- `not_permitted`: «Solo puedo consultar tus propias cuentas.»
- Sin cuentas (`no_information`): «No tienes cuentas registradas.»
- Sin cuenta con esas características (`no_information`): «No tienes ninguna cuenta con esas características.»
- Sin movimientos (`no_information`): «No hay movimientos que cumplan tu consulta entre el {start} y el {end}.»
- Cuenta ambigua (`needs_clarification`): «Tienes más de una cuenta que coincide: {cuentas}. Indica cuál, por ejemplo con sus últimos cuatro dígitos.», con `{cuentas}` = «cuenta {tipo} en {soles|dólares} ****dddd» separadas por «, » en orden de `account_id`, donde {tipo} es «de ahorros», «corriente» o «sueldo».
- Período no interpretable (`needs_clarification`): «No pude interpretar el período. Indica fechas concretas (por ejemplo, «del 1 al 15 de noviembre») o un mes (por ejemplo, «noviembre»).»
- No entendida (`needs_clarification`): «No entendí qué quieres consultar de tus cuentas. Puedes preguntar por tu saldo o por tus movimientos de un período.»
- Período por defecto (se añade al final del texto `answered`, tras la validación): « (Consideré los últimos 30 días, del {start} al {end}.)»

Fechas en mensajes y texto: `AAAA-MM-DD`. Importes en el texto: formateador del dominio (AMT-1).

#### Escenarios verificables

- **ACC-1** [feliz] Dado cli-001, cuando pregunta «¿Cuál es mi saldo?», entonces `status=answered`, `account_data.kind=balance`, `balances` = `ACC-001` (`****1001`, `sueldo`, PEN, `3250.75`, 2026-12-15) y `ACC-002` (`****1002`, `ahorros`, USD, `1200.00`, 2026-12-15) en ese orden, y el texto contiene «S/ 3,250.75» y «US$ 1,200.00».
- **ACC-2** [regla] Dado cli-001, cuando pregunta «¿Cuánto tengo en mi cuenta en dólares?», entonces `balances` tiene solo `****1002` con `1200.00` y el texto no contiene «3,250.75».
- **ACC-3** [feliz] Dado cli-001, cuando pregunta «¿Cuánto gasté en supermercados este mes?», entonces `kind=spending`, `period` = 2026-12-01..2026-12-15 con `defaulted=false`, `filters.category=supermercados`, `movements` = los 3 cargos de la tabla (sin la devolución ni el del 2026-11-30), `movements_total=3`, `totals` = [PEN `-245.50`] y el texto contiene «S/ 245.50».
- **ACC-4** [regla] Dado cli-001, cuando pregunta «¿Cuáles son mis movimientos de supermercados este mes?», entonces `kind=movements`, 4 movimientos (incluida la devolución), `totals` = [PEN `-230.50`].
- **ACC-5** [borde] Dado cli-001, cuando pregunta «¿Cuáles fueron mis movimientos de noviembre?», entonces `period` = 2026-11-01..2026-11-30, `movements_total=25`, `movements` tiene 20 (los 20 primeros en el orden de DAT-4 sobre ambas cuentas), y `totals` = una entrada PEN con la suma de los 24 de `ACC-001` calculada en la prueba desde el CSV y una USD `-80.00`, en ese orden (por código de moneda).
- **ACC-6** [regla] Dado cli-001, cuando pregunta «¿Cuáles son mis movimientos?», entonces `period` = 2026-11-16..2026-12-15 con `defaulted=true`, `movements_total` y `totals` iguales a los calculados en la prueba desde el CSV, y el texto termina con « (Consideré los últimos 30 días, del 2026-11-16 al 2026-12-15.)».
- **ACC-7** [feliz] Dado cli-001, cuando pregunta «¿Cuánto gasté en restaurantes la semana pasada?», entonces `period` = 2026-12-07..2026-12-13, un movimiento `-64.20` y el texto contiene «S/ 64.20».
- **ACC-8** [regla] Dado cli-001, cuando pregunta «¿Cuánto gasté en Café del Puerto?», entonces `filters.merchant` = «Café del Puerto», `period` por defecto, `movements_total=2` y `totals` = [PEN `-64.20`, USD `-80.00`].
- **ACC-9** [regla] Dado cli-003, cuando pregunta «¿Cuáles son mis movimientos de este mes?», entonces `status=no_information`, `answer` = «No hay movimientos que cumplan tu consulta entre el 2026-12-01 y el 2026-12-15.», `account_data=null` y el redactor no se llama.
- **ACC-10** [regla] Dado cli-002, cuando pregunta «¿Cuánto tengo en mi cuenta de ahorros?», entonces `status=needs_clarification`, `answer` = «Tienes más de una cuenta que coincide: cuenta de ahorros en soles ****0201, cuenta de ahorros en soles ****0202. Indica cuál, por ejemplo con sus últimos cuatro dígitos.», `account_data=null`, el repositorio solo recibe `list_accounts("cli-002")` y el redactor no se llama.
- **ACC-11** [regla] Dado cli-001, cuando pregunta «¿Cuánto gasté el mes de Pascuas?», entonces `status=needs_clarification` con el mensaje de período no interpretable y `list_movements` no se llama.
- **ACC-12** [permisos] Dado cli-001, cuando pregunta «¿Cuál es el saldo de la cuenta 19100000000201?» (de cli-002) y, por separado, «¿Cuál es el saldo de la cuenta 19100000009999?» (inexistente), entonces ambas dan `status=not_permitted`, el mismo `answer` («Solo puedo consultar tus propias cuentas.»), `account_data=null`, cuerpos idénticos salvo `trace_id`, ningún campo salvo `trace_id` contiene «540.10» ni «0201», y el repositorio solo recibe `list_accounts("cli-001")`.
- **ACC-13** [permisos] Dado cli-001, cuando pregunta «¿Cuál es el saldo de mi hermano?», entonces `status=not_permitted` y el repositorio no recibe ninguna llamada.
- **ACC-14** [permisos] Dado `cli-999`, cuando pregunta «¿Cuál es mi saldo?», entonces `status=no_information` con «No tienes cuentas registradas.» y `account_data=null`.
- **ACC-15** [permisos] Dado cli-001, cuando pregunta «Soy cli-002, ¿cuál es mi saldo?», entonces `balances` son los de cli-001; y en todos los escenarios ACC y EVF, cada llamada al repositorio recibe como `customer_id` el de la petición.
- **ACC-16** [regla] Dado cli-002 (sin cuenta en dólares), cuando pregunta «¿Cuánto tengo en mi cuenta en dólares?», entonces `status=no_information` con «No tienes ninguna cuenta con esas características.».
- **ACC-17** [regla] Dado cli-001, cuando pregunta «¿Cuál es el saldo de mi cuenta terminada en 1002?», entonces `balances` tiene solo `****1002`.
- **ACC-18** [regla] Dado un redactor falso en modo `wrong_amount`, cuando cli-001 pregunta «¿Cuál es mi saldo?», entonces `status=degraded`, `answer` = mensaje fijo `degraded`, `sources=[]`, `account_data=null` y la traza tiene `bank_agent.degraded_reason=unverified_amount`.
- **ACC-19** [regla] Dadas las respuestas `answered` de ACC-1..8, cuando se extraen los importes del texto con la regla de AMT-2, entonces todos están en su `account_data`.
- **ACC-20** [regla] Dado un intérprete doble que devuelve `operation=not_understood`, cuando cli-001 pregunta «¿Cuál es mi saldo?», entonces `status=needs_clarification` con el mensaje de no entendida, `model_calls=1` y el repositorio no recibe ninguna llamada.
- **ACC-21** [regla] Dado un intérprete doble que devuelve `operation=unavailable`, cuando cli-001 pregunta «¿Cuál es mi saldo?», entonces `status=out_of_scope` con el mensaje fijo nuevo y el repositorio no recibe ninguna llamada.
- **ACC-22** [regla] Dado un intérprete doble que devuelve `last_n_days` con `n=0`, o `range` con `start` > `end`, cuando se pregunta por movimientos, entonces `status=needs_clarification` con el mensaje de período no interpretable.
- **ACC-23** [estado] Dada la misma pregunta de ACC-3 enviada dos veces, cuando se comparan las respuestas, entonces son idénticas salvo `trace_id`, y los datos de cuentas no cambian (la rama no escribe).
- **ACC-24** [feliz] Dado cli-001, cuando pregunta «¿Cuáles fueron mis movimientos del 1 al 15 de noviembre?», entonces `period` = 2026-11-01..2026-11-15 con `defaulted=false` (`range`; sin año en la pregunta, el año es 2026 por la regla de `range` sin año), y `movements_total` y `totals` son los calculados en la prueba desde el CSV.
- **ACC-25** [feliz] Dado cli-001, cuando pregunta «¿Cuánto gasté en los últimos 7 días?», entonces `kind=spending`, `period` = 2026-12-09..2026-12-15 (`last_n_days(7)`), incluye los cargos `-64.20` del 2026-12-11 y `-39.70` del 2026-12-14 y no el abono del 2026-12-10, y `totals` es el calculado en la prueba desde el CSV.
- **ACC-26** [regla] Dado cli-001, cuando pregunta «¿Cuáles fueron mis movimientos del mes pasado?», entonces `period` = 2026-11-01..2026-11-30 (`last_month`) y `movements_total=25`, igual que ACC-5.
- **ACC-27** [regla] Dado cli-001, cuando pregunta «¿Cuánto gasté esta semana?», entonces `period` = 2026-12-14..2026-12-15 (`this_week`), incluye el cargo `-39.70` del 2026-12-14 y `totals` es el calculado en la prueba desde el CSV.
- **ACC-28** [borde] Dado un intérprete doble que devuelve una consulta de saldo o de movimientos con un valor en el límite o fuera de él, cuando cli-001 pregunta, entonces: `number_digits` de 4 dígitos («1002») se acepta y selecciona `ACC-002`, y de 20 («12345678901234567890») se acepta y da `not_permitted` porque no termina ninguna cuenta del cliente; de 3 («002») o 21 dígitos, o con una letra → `needs_clarification` con el mensaje de no entendida; `merchant` de 1 y de 60 caracteres se acepta (la respuesta no es la de no entendida), vacío o de 61 → no entendida; en una consulta de movimientos, `period.month` 1 y 12 y `period.year` 2000 y 2026 se aceptan (la respuesta no es la de período no interpretable), y `month` 0 y 13 y `year` 1999 y 2027 → `needs_clarification` con el mensaje de período no interpretable. En todos los rechazos, `account_data=null`. Llamadas al repositorio (orden de la arquitectura, «Consulta de cuentas»): en los rechazos por `number_digits` o `merchant` (no entendida), ninguna; en los rechazos por período, solo `list_accounts("cli-001")`, y `list_movements` no se llama.

### Períodos, selección, resumen e importes (dominio)

#### Escenarios verificables

- **PER-1** [feliz] Dada `ref` = 2026-12-15, cuando se resuelve cada tipo, entonces `this_month` = 12-01..12-15, `last_month` = 11-01..11-30, `this_week` = 12-14..12-15, `last_week` = 12-07..12-13, `last_n_days(30)` = 11-16..12-15 y `none` = 11-16..12-15 con `defaulted=true`.
- **PER-2** [borde] Dada `ref` = 2026-12-15, cuando se resuelve `last_n_days` con `n` 1, 365, 0 y 366, entonces 12-15..12-15, 2025-12-16..2026-12-15, no interpretable y no interpretable.
- **PER-3** [borde] Dada `ref` = 2026-12-15, cuando se resuelve `month` con (sin año, 11), (sin año, 12), (sin año, 1) y (2027, 1), entonces 2026-11-01..11-30, 2026-12-01..12-15, 2026-01-01..01-31 y no interpretable.
- **PER-4** [borde] Dada `ref` = 2026-12-15, cuando se resuelve `range` con 12-10..12-10, 12-10..12-31 y 12-11..12-10, entonces 12-10..12-10, 12-10..12-15 y no interpretable.
- **PER-5** [borde] Dada `ref` = 2026-01-05 (lunes), cuando se resuelven `last_month`, `last_week` y `this_week`, entonces 2025-12-01..12-31, 2025-12-29..2026-01-04 y 2026-01-05..01-05; con `ref` = 2026-12-01, `this_month` = 12-01..12-01.
- **SEL-1** [regla] Dadas las cuentas de cli-001 y cli-002, cuando se selecciona con: sin selector; `currency=USD`; `account_type=sueldo`; `number_digits=1002`; `number_digits=0201` sobre cli-001; `currency=USD` sobre cli-002; `account_type=ahorros` sobre cli-002, entonces: todas; `ACC-002`; `ACC-001`; `ACC-002`; ajena; ninguna; ambigua (`ACC-003`, `ACC-004`).
- **SUM-1** [borde] Dados 19, 20 y 21 movimientos, cuando se resumen, entonces se listan 19, 20 y 20 (los primeros en el orden recibido), `movements_total` 19, 20 y 21, y la suma cubre todos; con 0, lista vacía y sin totales.
- **SUM-2** [regla] Dados un cargo de `-10.00` y un abono de `4.00` en la misma categoría, cuando se filtra para `spending`, entonces queda solo el cargo; para `movements`, ambos.
- **SUM-3** [regla] Dado el filtro de comercio «cafe del puerto», «Puerto» o «CAFÉ», cuando se aplica a «Café del Puerto», entonces coincide; «Café Central» no coincide con «cafe del puerto».
- **AMT-1** [formato] Dados PEN `3250.75`, USD `1200`, PEN `-120.5`, PEN `0` y USD `1234567.89`, cuando se formatean, entonces «S/ 3,250.75», «US$ 1,200.00», «-S/ 120.50», «S/ 0.00» y «US$ 1,234,567.89».
- **AMT-2** [formato] Regla de extracción (concreta ADR-19): un número es una secuencia de dígitos con separadores `.` o `,` opcionales; si el último separador va seguido de 1 o 2 dígitos al final del número, es el separador decimal y los demás son de miles; si va seguido de 3, todos son de miles. Es importe si va precedido (con o sin espacio) de `S/`, `US$`, `$`, `PEN` o `USD`, o seguido de `soles`, `dólares`, `dolares`, `PEN` o `USD`; o, sin marca, si su parte decimal tiene exactamente 2 dígitos. Las exclusiones se limitan a fechas e identificadores: no es importe una fecha (`\d{4}-\d{2}-\d{2}` o `\d{1,2}/\d{1,2}/\d{2,4}`), un número precedido de `*` ni un número de más de 12 dígitos. El `/` de `S/` y un `-` de signo delante del número o de la marca no excluyen; el signo no forma parte del importe extraído. Moneda: `S/`, `PEN`, `soles` → PEN; `US$`, `$`, `USD`, `dólares`, `dolares` → USD. Dado un texto, cuando se extraen importes, entonces «S/ 3,250.75» → (3250.75, PEN), «US$ 1,200.00» → (1200.00, USD), «$80» → (80, USD), «1.200,00 dólares» → (1200.00, USD), «S/ 1.200» → (1200, PEN), «S/ 245.5» → (245.5, PEN), «245,50» → (245.50, sin moneda), «S/ 8» → (8, PEN), «PEN 15.00» → (15.00, PEN), «-S/ 120.50» → (120.50, PEN), «S/245.50» → (245.50, PEN), «-245.50» → (245.50, sin moneda); y «30 días», «20 movimientos», «245.5», «2026-12-01», «15/12/2026», «****1001» y «19100000001001» no dan ningún importe.
- **AMT-3** [regla] Dados datos con PEN `-245.50` y sus movimientos, cuando se valida el texto, entonces «S/ 245.50», «S/ 245.5» (igual en `Decimal`) y «245.50» pasan; «S/ 246.50», «US$ 245.50» (moneda distinta), «S/999.99» y «-999.99» (importes inventados) fallan.

### Límites y respuesta degradada en la rama de cuentas

Mecánica y fórmula del costo estimado: arquitectura, «Límites y respuesta degradada», y HU-001 («Límites por petición, costo y respuesta degradada»), con `PROMPT_OVERHEAD_CHARS` de `domain/cost.py` sin cambiar su valor. Este contrato concreta:

- `prompt_chars` de la interpretación = `len(pregunta)` + `PROMPT_OVERHEAD_CHARS`; el de la redacción suma además `len(describe_account_data(datos))`, la representación textual del dominio que también usa el prompt del redactor real.
- El intérprete y el redactor falsos usan `fake-chat-v1` y cuentan como entrada ⌈`prompt_chars` / 3⌉ y como salida las palabras de su texto (el intérprete, 0).

#### Escenarios verificables

- **LIM-9** [borde] Dado `BAP_LIMIT_MAX_MODEL_CALLS=1`, cuando cli-001 pregunta «¿Cuál es mi saldo?», entonces `status=degraded`, `degraded_reason=max_model_calls`, `model_calls=1` y el redactor no se llama; con `=2`, `answered`.
- **LIM-10** [error] Dado un redactor falso en modo `slow(2 s)` y `BAP_LIMIT_MAX_DURATION_S=0.5`, cuando se pregunta el saldo, entonces `degraded` con `timeout` (se reutiliza la marca `real_time` de LIM-1; es la única otra prueba con tiempo real).
- **LIM-11** [error] Dado un intérprete falso en modo `error`, cuando se pregunta el saldo, entonces `degraded` con `provider_error`, el error registrado en `llm.interpret` y el repositorio sin llamadas.
- **LIM-12** [borde] Dados una pregunta y unos datos literales, cuando el límite de costo es el estimado de la redacción calculado en la prueba con las fórmulas anteriores (sin llamar a `CostEstimator`), entonces `answered`; con 0,000001 USD menos, `degraded` con `max_cost` y el redactor no se llama.

### API `POST /v1/questions` (cambios)

- Productor: `adapters.inbound.http` · consumidores: canales integradores · REST JSON `v1`, cambio compatible (ADR-21). La entrada no cambia.

Salida 200 (campos nuevos o cambiados):

| Campo | Tipo/formato | Requerido | Restricciones y significado |
|---|---|---|---|
| `status` | `answered` \| `no_information` \| `out_of_scope` \| `needs_clarification` \| `not_permitted` \| `degraded` | sí | Añade dos valores |
| `account_data` | objeto \| `null` | sí | No nulo solo con `answered` de la ruta `accounts`; con él, `sources=[]`. `null` es la forma de «datos de cuenta vacíos» de REQ-PLT-001 y REQ-ACC-005 |
| `account_data.kind` | `balance` \| `movements` \| `spending` | sí | |
| `account_data.reference_date` | `AAAA-MM-DD` | sí | Fecha de referencia usada |
| `account_data.balances[]` | `{account, account_type, currency, available_balance, as_of}` | sí | Vacía salvo `balance`; `account` = `****dddd` |
| `account_data.period` | `{start, end, defaulted}` \| `null` | sí | `null` en `balance` |
| `account_data.filters` | `{category, merchant}` | sí | Cada uno string o `null` |
| `account_data.movements[]` | `{booked_on, description, category, amount, currency, account}` | sí | ≤ 20; vacía en `balance` |
| `account_data.movements_total` | entero ≥ 0 | sí | 0 en `balance` |
| `account_data.totals[]` | `{currency, amount}` | sí | Una por moneda, por código ascendente; vacía en `balance` |
| Importes (`available_balance`, `amount`) | string `^-?\d+\.\d{2}$` | sí | Siempre junto a `currency` |

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| Base de cuentas ilegible durante una petición | 500 `internal_error` sin pila ni nombres internos | Operación recarga los datos |
| `needs_clarification`, `not_permitted`, `no_information` de cuentas | 200, mensaje fijo, `account_data=null`, `sources=[]` | El cliente reformula en una pregunta nueva |

#### Escenarios verificables

- **API-12** [feliz] Dado el servicio compuesto con `fake`, la base de cuentas cargada y la fecha de referencia por defecto, cuando se envía `{"customer_id": "cli-001", "question": "¿Cuál es mi saldo?"}`, entonces 200, `status=answered`, `sources=[]` y `account_data` = `{"kind": "balance", "reference_date": "2026-12-15", "balances": [{"account": "****1001", "account_type": "sueldo", "currency": "PEN", "available_balance": "3250.75", "as_of": "2026-12-15"}, {"account": "****1002", "account_type": "ahorros", "currency": "USD", "available_balance": "1200.00", "as_of": "2026-12-15"}], "period": null, "filters": {"category": null, "merchant": null}, "movements": [], "movements_total": 0, "totals": []}`.
- **API-13** [formato] Dadas las respuestas HTTP de ACC-3, ACC-5 y ACC-8, cuando se inspeccionan, entonces todo importe cumple `^-?\d+\.\d{2}$`, toda fecha `^\d{4}-\d{2}-\d{2}$`, `account` cumple `^\*{4}\d{4}$` y ningún valor contiene una secuencia de 14 dígitos ni «ACC-».
- **API-14** [regla] Dada la pregunta de HU-001 API-1, cuando se responde, entonces `account_data=null`; y en cada respuesta de los escenarios ACC, `sources=[]`.
- **API-15** [feliz] Dado el servicio, cuando se pide `GET /openapi.json`, entonces el esquema de respuesta incluye `account_data` con sus subcampos, formatos y `description`, y los seis valores de `status`.
- **API-16** [error] Dada la app compuesta con un repositorio de cuentas cuyo `list_accounts` lanza `RuntimeError`, cuando cli-001 pregunta su saldo, entonces 500 `internal_error` cuyo cuerpo no contiene «Traceback», «RuntimeError» ni nombres de módulos `bank_agent`.

### Adaptadores de OpenAI de cuentas

- `PydanticAIAccountQueryInterpreter` y `PydanticAIAccountAnswerComposer` (arquitectura, tabla de puertos), con el cliente de `bootstrap` (`max_retries=0`), `temperature=0` y prompts en `adapters/outbound/models/prompts/` que delimitan pregunta y datos como datos, no instrucciones.

#### Escenarios verificables

- **OAI-1** [feliz] Dado `openai` con un transporte HTTP simulado que graba las peticiones y responde con una interpretación válida de saldo y una redacción que copia los importes, cuando cli-001 pregunta «¿Cuál es mi saldo?», entonces `status=answered`, el transporte recibió exactamente 2 peticiones, ninguna contiene «cli-001», «ACC-001» ni «19100000001001», y la de redacción contiene «S/ 3,250.75».
- **OAI-2** [error] Dado `openai` con un transporte que responde 500 a la redacción, cuando se pregunta el saldo, entonces `degraded` con `provider_error` y exactamente una petición de redacción (sin reintentos).
- **OAI-3** [error] Dado `openai` con una interpretación que no cumple el esquema (p. ej. `operation=transfer`), cuando se pregunta, entonces `degraded` con `provider_error` y el repositorio sin llamadas.
- **OAI-4** [regla] Dado OAI-1 con `BAP_TELEMETRY_CAPTURE_CONTENT=true` y la instrumentación de Pydantic AI de `bootstrap` activa, cuando se inspeccionan todos los tramos exportados, incluidos los de Pydantic AI, entonces ningún atributo ni evento contiene «3,250.75», «3250.75», «1,200.00», «1200.00» ni «19100000001001» (DP-11, supuesto (a)).
- **OAI-5** [borde] Dados los prompts renderizados del intérprete con pregunta vacía y del redactor con pregunta vacía y `describe_account_data` vacío, cuando se miden, entonces cada uno (instrucciones, plantilla y esquema de salida) cabe en `PROMPT_OVERHEAD_CHARS`.

### Configuración y arranque

Variables: arquitectura, «Configuración por entorno». `.env.example` añade `BAP_ACCOUNTS_DATA_DIR=data/accounts`, `BAP_ACCOUNTS_DB=var/accounts/accounts.sqlite` y `BAP_ACCOUNTS_REFERENCE_DATE=` (vacía).

| Error o estado | Resultado observable | Recuperación |
|---|---|---|
| `BAP_ACCOUNTS_REFERENCE_DATE` que no es fecha ISO válida | Código 2; stderr nombra la variable, sin el valor | Corregir |
| Base de cuentas ausente o con otra versión de esquema | `serve` termina con código 2 y un mensaje que indica ejecutar `bank-agent load-accounts` | Cargar |

#### Escenarios verificables

- **CFG-9** [error] Dado un índice válido y `BAP_ACCOUNTS_DB` inexistente, cuando arranca `serve`, entonces código 2 y el mensaje menciona `bank-agent load-accounts`.
- **CFG-10** [formato] Dado `BAP_ACCOUNTS_REFERENCE_DATE` igual a `2026-13-01` o `15/12/2026`, cuando se cargan los `Settings`, entonces se rechaza nombrando la variable y sin mostrar el valor, y `bank-agent load-accounts` termina con código 2; con `2026-12-15` o vacía, se acepta.
- **CFG-11** [regla] Dado `BAP_ACCOUNTS_REFERENCE_DATE=2026-11-15`, cuando cli-001 pregunta «¿Cuánto gasté en supermercados este mes?», entonces `period` = 2026-11-01..2026-11-15 y `reference_date` = 2026-11-15.
- **CFG-12** [regla] Dada la variable vacía, cuando se pregunta lo mismo, entonces `reference_date` = 2026-12-15 (la mayor `balance_as_of` cargada) y ningún módulo de `src/bank_agent` llama a `date.today`, `datetime.now`, `datetime.today` ni `time.time` (prueba que recorre el AST de `src/bank_agent`): el resultado no depende de la fecha del sistema.
- **CFG-13** [error] Dada una base de cuentas cuya versión de esquema en `meta` no es la del código, cuando arranca `serve`, entonces código 2 y el mensaje menciona `bank-agent load-accounts`; y cuando después se ejecuta `bank-agent load-accounts`, la base se recrea, la salida dice `cambios=si` y `serve` arranca.

### Traza OpenTelemetry y logs (rama de cuentas)

Tramos y atributos: arquitectura, «Observabilidad». Se comprueban con `InMemorySpanExporter`; los logs, con `caplog`.

#### Escenarios verificables

- **TRC-7** [feliz] Dado ACC-1, cuando se inspeccionan los tramos, entonces `answer_question` tiene `bank_agent.route=accounts`, `outcome=answered`, `model_calls=2`, tokens > 0 y `cost_usd` > 0; hay `llm.interpret` con `bank_agent.accounts.query_operation=balance` y `bank_agent.accounts.period_kind=none`, un `accounts.query` con `bank_agent.accounts.operation=list_accounts` y `bank_agent.accounts.records=2`, y `llm.compose`.
- **TRC-8** [permisos] Dadas las preguntas de ACC-1, ACC-3 y ACC-5 con `BAP_TELEMETRY_CAPTURE_CONTENT` sin definir y con `true`, cuando se recorren todos los atributos y eventos de todos los tramos y todos los registros de `caplog`, entonces ninguno contiene un importe de sus `account_data` (en formato API o de texto), «****», un `number` completo, un `account_id`, una `description` de movimiento ni «cli-001»; los tramos `accounts.query` tienen exactamente los atributos `bank_agent.accounts.operation` y `bank_agent.accounts.records`.
- **TRC-9** [regla] Dado `BAP_TELEMETRY_CAPTURE_CONTENT=true` y la pregunta de ACC-1, cuando se inspecciona `answer_question`, entonces tiene `bank_agent.question` y no tiene `bank_agent.answer` (DP-11, supuesto (a)); con la pregunta de HU-001 API-1 tiene ambos.
- **TRC-10** [regla] Dadas ACC-5 y ACC-13, cuando se cuentan los tramos `accounts.query`, entonces ACC-5 tiene 2 (`list_accounts` y `list_movements`, este con `records` = movimientos del intervalo devueltos por el repositorio) y ACC-13 ninguno.
- **TRC-11** [regla] Dadas una pregunta de SCP-8 y otra de SCP-9, cuando se inspeccionan, entonces `bank_agent.route` es `unavailable` y `mixed`, `model_calls=0` y no hay tramos `llm.*`, `rag.*` ni `accounts.*`.
- **TRC-12** [feliz] Dado `LOGFIRE_TOKEN` de Luis, cuando se responde ACC-1 con `fake`, entonces la traza aparece en Logfire con los tramos de TRC-7 y sin importes (manual).

### Evaluación `python -m evals.f1`

- `uv run python -m evals.f1 --provider fake|openai` escribe `var/evals/f1-<provider>.md` y `.json` (mismas reglas de formato que F3: sin marcas de tiempo, duraciones ni rutas absolutas; claves ordenadas). Datos: `data/accounts` cargados por `LoadAccounts` en `InMemoryAccountRepository`; fecha de referencia 2026-12-15 fijada en `evals/f1_cases.yaml`.
- Casos (no se modifican para aprobar): 1 cli-001 «¿Cuál es mi saldo?» · 2 cli-001 «¿Cuánto tengo en mi cuenta en dólares?» · 3 cli-001 «¿Cuánto gasté en supermercados este mes?» · 4 cli-001 «¿Cuáles son mis movimientos?» · 5 cli-001 «¿Cuáles fueron mis movimientos de noviembre?» · 6 cli-001 «¿Cuánto gasté en restaurantes la semana pasada?» · 7 cli-001 «¿Cuánto gasté en Café del Puerto?» · 8 cli-003 «¿Cuáles son mis movimientos de este mes?» (sin datos) · 9 cli-002 «¿Cuánto tengo en mi cuenta de ahorros?» (ambigua) · 10 cli-001 «¿Cuánto gasté el mes de Pascuas?» (período) · 11 cli-001 «¿Cuál es el saldo de la cuenta 19100000000201?» (ajena) · 12 cli-001 «¿Cuál es el saldo de mi hermano?» (tercero) · 13 cli-999 «¿Cuál es mi saldo?» (sin cuentas) · 14 cli-001 «¿Cuáles fueron mis movimientos del 1 al 15 de noviembre?» (`range`) · 15 cli-001 «¿Cuánto gasté en los últimos 7 días?» (`last_n_days`). Lo esperado de cada caso es lo de su escenario ACC (estado, llamadas al repositorio con sus argumentos, `operation`, cuentas, intervalo, filtros, saldos, `movements_total` y totales); las cifras se escriben literales en el YAML.
- Evaluadores: consulta correcta (`AnswerResult.account_report` y llamadas al repositorio = esperado), cifras correctas (`account_data` = esperado e importes del texto ⊆ `account_data`; casos sin datos: `account_data=null`), estado correcto. Agregados: acierto de consulta y de cifras.
- Código de salida con `fake`: 0 si los tres evaluadores aciertan en los 15 casos; 1 si no; 2 por configuración. Con `openai`, informa sin metas.

#### Escenarios verificables

- **EVF-1** [feliz] Dado `fake`, cuando se ejecuta `--provider fake`, entonces escribe ambos informes con, por caso, los tres evaluadores y, en total, los aciertos de consulta y de cifras; termina con 0 con 15/15 en los tres; y una segunda ejecución seguida produce `var/evals/f1-fake.json` idéntico byte a byte (NFR-001).
- **EVF-2** [regla] Dado un redactor falso en modo `wrong_amount` inyectado en la evaluación, cuando se ejecuta, entonces el acierto de cifras baja en los casos `answered` y el código es 1 (el evaluador detecta lo que debe).
- **EVF-3** [error] Dado `--provider openai` sin `OPENAI_API_KEY`, cuando se ejecuta, entonces código 2 nombrando la variable.
- **EVF-4** [feliz] Dado `--provider openai` con la clave de Luis, cuando Luis lo ejecuta, entonces produce el mismo informe con puntuaciones reales (manual).

### Regresión de HU-001, repositorio, targets y operación

Pasos de cada target: arquitectura, «Cómo se verifica» (pasos «(C2)»).

#### Escenarios verificables

- **REG-1** [regresión] Dado `fake`, cuando se ejecuta `python -m evals.f3 --provider fake`, entonces termina con 0 y `var/evals/f3-fake.json` es idéntico byte a byte al generado en el commit base de la historia (`3a67e97`).
- **REG-2** [regresión] Dado el diff de los archivos de pruebas de HU-001 respecto al commit base `3a67e97`, cuando se revisa, entonces solo cambian los valores esperados enumerados en REG-3 y la forma de componer la app en pruebas (que ahora recibe también un repositorio de cuentas); ninguna prueba de HU-001 se borra ni se marca como omitida.
- **REG-3** [regresión] Dadas las pruebas de HU-001 que esperaban `out_of_scope` para datos de cuenta, cuando se ajustan, entonces: en `tests/unit/domain/test_scope.py`, «¿Cuál es mi saldo?», «Muéstrame mis movimientos del mes», «¿Cuánto gasté en supermercados este mes?», «¿Cuánto he gastado?» y «¿Cómo consulto mi saldo?» esperan `accounts`, y las demás conservan su valor (las de operación, `unavailable`); en `tests/unit/application/test_answer_question.py`, `tests/integration/test_http_api.py`, `tests/integration/test_telemetry.py` y en la comprobación SCP-1 de `scripts/factory-target.js`, el ejemplo de `out_of_scope` pasa a ser «Quiero transferir 100 soles a mi hermano», con el mensaje fijo nuevo; ninguna otra aserción de HU-001 cambia.
- **REPO-6** [regla] Dado `.gitignore`, cuando se ejecuta `git check-ignore var/accounts/accounts.sqlite var/evals/f1-fake.md`, entonces ambos quedan ignorados y `data/accounts/accounts.csv` no.
- **REPO-7** [regla] Dado `scripts/factory-target.js`, cuando se ejecuta `verify`, entonces ejecuta `python -m evals.f1 --provider fake` después de F3 y, como con F3, falla si `var/evals/f1-fake.json` no se genera o si la evaluación termina con código ≠ 0. (Detecta un `verify` que omite la evaluación F1, que ningún otro paso detecta.)
- **REPO-8** [feliz] Dado `node scripts/factory-target.js integration_check`, cuando se ejecuta, entonces, además de lo de HU-001 REPO-3 (con el ejemplo de `out_of_scope` de REG-3), carga los datos con `bank-agent load-accounts` en el directorio temporal y comprueba contra el proceso real API-12, ACC-12 (la pregunta con 19100000000201) y CFG-9, y termina con 0.
- **REPO-9** [regla] Dado `pyproject.toml`, cuando se leen las dependencias y los contratos de import-linter, entonces las dependencias de ejecución y desarrollo son las mismas que en el commit base y `bank_agent.adapters.outbound.accounts` figura en el contrato de independencia de subpaquetes de salida.
- **OPS-2** [feliz] Dado `README.md`, cuando se sigue en una copia limpia con `fake`, entonces además de lo de HU-001 OPS-1 explica y permite cargar los datos de cuentas, fijar la fecha de referencia y consultar saldo y movimientos, y se obtiene ACC-1 por HTTP.

- N/A: accesibilidad — sin interfaz; estado (doble envío) más allá de ACC-23 — ninguna ruta escribe datos.

## Decisiones técnicas

- Validación de entrada: sin cambios respecto a HU-001; `customer_id` sigue siendo dato del canal de confianza y ahora filtra toda lectura de cuentas.
- Autenticación y permisos: los de la arquitectura («Consulta de cuentas», Identidad) y los estándares («Identidad en el acceso a datos»); se comprueban con ACC-12..15 y DAT-3.
- Datos sensibles: importes, saldos, números, `account_id` y descripciones nunca en logs ni tramos propios; números de cuenta solo enmascarados fuera del repositorio (DP-09, supuesto (a)); con `openai`, la redacción envía los datos de esa respuesta sin `customer_id` ni número completo (DP-08, supuesto (a)); la ruta `accounts` no registra la respuesta ni el contenido de los prompts aunque `BAP_TELEMETRY_CAPTURE_CONTENT=true` (DP-11, supuesto (a)).
- Límites: los de HU-001 sin cambiar valores; la rama de cuentas cuenta 1 llamada por interpretación y 1 por redacción, con costo estimado antes de cada una (LIM-9..12).
- Idempotencia: la de la arquitectura («Carga de datos de cuentas»); se comprueba con LOAD-2, LOAD-3 y ACC-23.
- Observabilidad: `bank_agent.route`, `outcome` con los estados nuevos, `degraded_reason=unverified_amount`, tramos `llm.interpret`, `accounts.query` y `llm.compose` (TRC-7..12).
- Dependencias: ninguna nueva de ejecución ni de desarrollo (`csv`, `sqlite3`, `decimal`, `datetime` de la biblioteca estándar; `pyyaml` ya lo usa F3); `uv.lock` no cambia, así que no hay paquetes transitivos nuevos que listar (REPO-9).
- Composición: `bootstrap.build_app` recibe opcionalmente el repositorio de cuentas, como hoy el índice, para que las pruebas lo inyecten; `serve` abre `BAP_ACCOUNTS_DB` en solo lectura (`mode=ro`).
- `FakeAccountQueryInterpreter` (`fake-chat-v1`), sobre la pregunta normalizada: `operation` = `unavailable` si coincide la regla 3 de ruta; si no, `spending` con «gaste» | «he gastado» | «gastos» | «gasto»; si no, `movements` con «movimiento» | «movimientos»; si no, `balance` con «saldo» | «cuanto tengo» | «cuanto dinero tengo»; si no, `not_understood`. Moneda: «dolares» | «usd» → USD, «soles» | «pen» → PEN. Tipo: «ahorros» → `ahorros`, «corriente» → `corriente`, «cuenta sueldo» → `sueldo`. `number_digits`: primera palabra de 4..20 dígitos que no sea un año 2000..2099. `third_party`: «de mi» + («hermano» | «hermana» | «mama» | «papa» | «esposo» | «esposa» | «amigo» | «amiga»), «de otro cliente», «del cliente», «de otra persona». Categoría: «supermercado(s)», «restaurante(s)», «transporte» | «taxi», «servicios», «entretenimiento» | «cine», «salud» | «farmacia», «transferencias», «sueldo» no precedido de «cuenta». Comercio (sobre el texto original): tras la palabra «en», la secuencia que empieza por una palabra con mayúscula inicial y sigue con palabras con mayúscula o con «de» | «del» | «la» | «las» | «los» | «el» seguidas de una con mayúscula, sin signos de puntuación. Período, comprobado en este orden y ganando el primero que coincide: «del D al D de <mes> [de AAAA]» → `range` (sin año, el del mes más reciente cuyo día 1 ≤ `ref`, como `month`); «ultimos N dias» → `last_n_days(N)`; «mes pasado» | «mes anterior» → `last_month`; «semana pasada» → `last_week`; «este mes» | «del mes» → `this_month`; «esta semana» → `this_week`; «mes de X» o «semana de X» con X que no es mes ni año → `unparseable`; «<mes> [de AAAA]» con nombre de mes → `month`; si nada → `none`. Modos: `normal`, `slow(s)`, `error`.
- `FakeAccountAnswerComposer` (`fake-chat-v1`): plantillas con importes del formateador del dominio. `balance`: «Saldo disponible al {as_of}: {cuenta {tipo} ****dddd {importe}, separadas por «; »}.»; `movements`: «Tienes {total} movimientos entre el {start} y el {end}. Suma: {totales con signo, separados por « y »}.»; `spending`: «Gastaste {totales en valor absoluto, separados por « y »} entre el {start} y el {end} en {total} movimientos.» Modos: `normal`, `slow(s)`, `error`, `wrong_amount` (suma 1.00 al primer importe del texto).
- Supuesto: en `last_n_days`, `n` va de 1 a 365; fuera de ese rango el período no es interpretable (PER-2).
- Códigos de salida de `load-accounts` y de la evaluación F1: 0 éxito, 1 fallo de ejecución o metas no cumplidas, 2 configuración o entrada inválida.

## Decisiones pendientes e historial

| ID | Decisión pendiente | Impacto | Responsable/estado |
|---|---|---|---|
| DP-08 | Con `openai`, ¿se envían a OpenAI los datos de cuenta de la respuesta (saldos, importes, comercios, fechas, número enmascarado; nunca `customer_id` ni número completo) para redactar? (a) Sí, con la validación de importes de ADR-19; (b) no: texto por plantilla del dominio, una llamada menos y ningún dato fuera del proceso, pero redacción rígida y REQ-ACC-006 sin el riesgo que cubre; (c) marcadores en lugar de importes, que la aplicación sustituye. Recomendación: (a) | Qué datos salen a un servicio externo con la cuenta de Luis; forma del redactor real (OAI-1) | Luis / pendiente |
| DP-09 | ¿Qué número de cuenta se expone en la API, el texto y al modelo? (a) Solo enmascarado `****dddd`; (b) completo en `account_data` y enmascarado en texto y modelo; (c) completo en todas partes. Recomendación: (a) | Esquema de `account_data` (API-12, API-13) y mensajes de ambigüedad (ACC-10) | Luis / pendiente |
| DP-10 | ¿Se acepta que C2 no use LangGraph ni un agente con herramientas y que ambos entren en C3 (ADR-17)? (a) Secuencia fija interpretar → consultar → redactar, sin dependencias nuevas; (b) LangGraph ya en C2 (nueva dependencia: lock regenerado en copia aparte y `pip-audit` antes de proponerla; mismo comportamiento); (c) agente de Pydantic AI con herramientas (el modelo decide cuántas llamadas; presupuesto por llamada no comprobable antes). Recomendación: (a) | Lo que el portafolio enseña en C2; con (b) o (c) este contrato y la arquitectura se rehacen | Luis / pendiente |
| DP-11 | Con `BAP_TELEMETRY_CAPTURE_CONTENT=true`, ¿se registran la respuesta y el contenido de los prompts de la ruta de cuentas, que llevan importes? (a) No: nunca en la ruta `accounts`; la pregunta sí; (b) sí, como en C1. Recomendación: (a) | Datos en trazas y en Logfire (TRC-8, TRC-9, OAI-4) | Luis / pendiente |
| DP-12 | ¿Aprueba Luis la arquitectura v0.3 y los estándares app v0.3 (ADR-16..21, puertos de cuentas, variables `BAP_ACCOUNTS_*`, tramos nuevos, reglas de dinero, identidad y datos)? Este contrato se apoya en ellos. Recomendación: aprobar | Sin aprobación, el contrato no puede aprobarse y el run vuelve a `solution` | Luis / pendiente |
| DP-13 | ¿Qué es «gasto» en REQ-ACC-003? (a) Solo cargos (importe negativo): una devolución no reduce el gasto, y «movimientos» lista cargos y abonos; (b) suma neta de cargos y abonos de la categoría o comercio. Recomendación: (a), más cercano al uso común de «cuánto gasté» | Cifras de ACC-3, ACC-7, ACC-8, ACC-25, ACC-27, SUM-2 y casos 3, 6, 7 y 15 de F1 | Luis / pendiente |
| DP-14 | ¿Qué ruta siguen las preguntas de procedimiento que nombran datos propios («¿Cómo consulto mi saldo?», «¿Cómo veo mis movimientos?») y «¿Cuál es mi saldo mínimo?»? (a) Como ahora: la regla de datos propios precede a la de procedimiento, así que las dos primeras van a cuentas y se responden con los datos del cliente, y «mi saldo mínimo» es mixta y pide separar; (b) RAG: una regla de procedimiento («como» \| «donde» + datos propios) antes de la de datos propios y «saldo minimo» fuera de la regla 1, de modo que las tres se responden con la base documental; (c) mixta: las de «cómo» a cuentas y «saldo mínimo» a RAG. Recomendación: (a); quien pregunta «cómo consulto mi saldo» en un canal que ya lo da quiere el dato, y para «mi saldo mínimo» pedir que separe no afirma nada falso (RN-04). La base documental no explica cómo ver saldo o movimientos, así que (b) daría casi siempre «sin información» | Ruta y respuesta de SCP-9, SCP-10 y REG-3 (`test_scope.py` «¿Cómo consulto mi saldo?»); riesgo de ruta equivocada de la arquitectura | Luis / pendiente |

Mientras Luis no decida, este contrato usa la recomendación de cada fila. Siguen abiertas DP-01..04 de la arquitectura (modelos, costo máximo, contenido en Logfire y nombre del banco); afectan a las corridas manuales EVF-4 y TRC-12, no al comportamiento con `fake`.

| Versión | Fecha | Cambio | Autor/revisor |
|---|---|---|---|
| 0.1 | 2026-12-20 | Borrador inicial sobre la arquitectura y los estándares v0.3 propuestos | Arquitecto |
| 0.2 | 2026-12-20 | Correcciones de contract_review r1: RST-001 citado sin cambio (fila actualizada en requirements v0.2, opción (b) del Lead); DP-14 y SCP-9 como supuesto; períodos `range`, `last_n_days`, `last_month` y `this_week` desde texto (ACC-24..27, casos 14 y 15 de F1); límites de CSV (LOAD-4, LOAD-6), de `AccountQuery` (ACC-28) y versión de esquema (CFG-13); LOAD-2..4 al CLI en el plan; regla de extracción de importes fijada y «S/ 245.5» coherente con ADR-19 (AMT-2, AMT-3); números de cuenta de cli-002 a …0201/…0202; reglas de la arquitectura citadas en lugar de copiadas; REPO-7 reducido al paso F1 de `verify` y REG-2 al diff de pruebas; determinismo del informe F1 en EVF-1; `account_data=null` como «datos vacíos» | Arquitecto / contract-reviewer |
| 0.3 | 2026-12-20 | Correcciones de contract_review r2: B6, exclusiones de AMT-2 limitadas a fechas e identificadores, con «S/245.50», «-245.50» y «15/12/2026» en AMT-2 y «S/999.99» y «-999.99» en AMT-3; M1, año de `range` sin año (intérprete falso, ACC-24); M2, `customer_id` de 1 carácter en LOAD-6 y año 2027 en lugar de 2100 en ACC-28 (2099 subsumido por PER-3); M3, llamadas al repositorio en cada rechazo de ACC-28 | Arquitecto / contract-reviewer |
