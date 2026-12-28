# Requisitos

Estado: en revisión

Fuente de negocio: [docs/prd.md](prd.md) v0.2 (DEC-02: C1 = RAG de productos y procedimientos; C2 = movimientos y saldo) · Versión: 0.2 · Fecha: 2026-12-20

Un producto con un único `requirements.md`: los IDs llevan prefijo por capacidad (`PLT` plataforma, `RAG` preguntas sobre productos, `ACC` consulta de cuentas). Los criterios Given/When/Then son ejemplos verificables; el enunciado es la norma.

## Requisitos funcionales

### REQ-RAG-001 — Base documental ficticia

- Estado: propuesto
- Fuente/decisión: PRD §5 (RAG), RN-05; supuesto de idioma español.
- Enunciado: THE SYSTEM SHALL incluir en el repositorio una base documental ficticia del banco, en español, con al menos 12 documentos de productos (cuentas, tarjetas, préstamos) y procedimientos (bloqueo de tarjeta, reclamos, horarios, comisiones), cada uno con título y secciones identificables.
- Justificación: F3 necesita una fuente propia, pública y sin datos reales.
- Criterios de aceptación:
  - Given el repositorio, When se listan los documentos de la base, Then hay al menos 12 y cada uno tiene título y al menos una sección.
  - Given la base, When se busca un nombre de entidad o persona real, Then no aparece ninguno (todos los datos son ficticios).
- Dependencias/excepciones: ninguna.

### REQ-RAG-002 — Indexación

- Estado: propuesto
- Fuente/decisión: PRD §5 (RAG).
- Enunciado: WHEN el operador ejecuta el comando de indexación, THE SYSTEM SHALL dividir los documentos en fragmentos que conservan documento y sección de origen, calcular sus embeddings y guardarlos en el índice, de modo que repetir el comando sin cambios en los documentos deje el mismo índice, sin duplicados.
- Justificación: la recuperación necesita un índice reproducible.
- Criterios de aceptación:
  - Given la base documental, When se indexa dos veces, Then el número de fragmentos es el mismo las dos veces.
  - Given un documento modificado, When se vuelve a indexar, Then sus fragmentos anteriores se sustituyen y los de los demás documentos no cambian.
- Dependencias/excepciones: REQ-RAG-001.

### REQ-RAG-003 — Recuperación top-k con umbral

- Estado: propuesto
- Fuente/decisión: PRD F3; objetivo de aprendizaje de Luis (RAG/top-k, 2026-12-07).
- Enunciado: WHEN llega una pregunta sobre productos o procedimientos, THE SYSTEM SHALL recuperar los k fragmentos más similares (k configurable, 4 por defecto) y descartar los que estén por debajo de un umbral de similitud configurable antes de construir la respuesta.
- Justificación: top-k y umbral son los parámetros que controlan qué contexto ve el modelo.
- Criterios de aceptación:
  - Given k = 2, When se pregunta por el bloqueo de tarjeta, Then se usan como máximo 2 fragmentos y entre ellos está el del procedimiento de bloqueo.
  - Given un umbral más alto que la similitud de todos los fragmentos, When se pregunta, Then no se usa ningún fragmento (se aplica REQ-RAG-005).
- Dependencias/excepciones: REQ-RAG-002.

### REQ-RAG-004 — Respuesta con fuentes

- Estado: propuesto
- Fuente/decisión: PRD F3 y RN-04.
- Enunciado: WHEN el agente responde con información de la base, THE SYSTEM SHALL basar la respuesta solo en los fragmentos recuperados y devolver junto a ella la lista de fuentes usadas (documento y sección).
- Justificación: el cliente y el evaluador pueden comprobar de dónde sale cada respuesta.
- Criterios de aceptación:
  - Given la pregunta «¿cuánto cuesta el mantenimiento de la cuenta sueldo?», When se responde, Then la respuesta da el importe del documento de comisiones y las fuentes incluyen ese documento y su sección.
  - Given cualquier respuesta con información, When se inspecciona, Then cada fuente citada está entre los fragmentos recuperados para esa pregunta.
- Dependencias/excepciones: REQ-RAG-003.

### REQ-RAG-005 — Sin información, sin invención

- Estado: propuesto
- Fuente/decisión: PRD F3 (excepción) y RN-04.
- Enunciado: IF no queda ningún fragmento tras el umbral, o la base no contiene la respuesta, THEN THE SYSTEM SHALL decir que no tiene esa información, sin fuentes y sin inventar datos.
- Criterios de aceptación:
  - Given una pregunta sobre un producto que no existe en la base («seguro de mascotas»), When se responde, Then la respuesta indica que no tiene información y la lista de fuentes está vacía.
- Dependencias/excepciones: REQ-RAG-003.

### REQ-RAG-006 — Operaciones no disponibles

- Estado: propuesto
- Fuente/decisión: DEC-02 (F2 llega en C3); RN-02, RN-03.
- Enunciado: IF el cliente pide abrir un reclamo o mover dinero, THEN THE SYSTEM SHALL responder que esa operación no está disponible en este canal, sin crear ni cambiar ningún dato.
- Criterios de aceptación:
  - Given la pregunta «quiero transferir 100 soles a mi hermano», When se responde, Then se indica que no está disponible y no se crea ni cambia ningún dato.
  - Given la pregunta «quiero reclamar un cargo», When se responde, Then se indica que no está disponible y no se crea ningún reclamo.
- Dependencias/excepciones: se modifica en C3 (reclamos). Movimientos y saldo dejan de estar aquí: los cubren REQ-ACC-001..007.
- Historia: modificado por HU-002 (movimientos y saldo pasan a REQ-ACC).

### REQ-PLT-001 — API REST de conversación

- Estado: propuesto
- Fuente/decisión: PRD §1 y §5 (API REST); supuesto: el canal autentica y envía la identidad del cliente.
- Enunciado: WHEN un canal envía por REST una pregunta con la identidad del cliente, THE SYSTEM SHALL devolver la respuesta, sus fuentes, los datos de cuenta usados (si los hay) y un identificador de traza, con un esquema documentado en OpenAPI.
- Criterios de aceptación:
  - Given una petición válida, When se envía, Then la respuesta tiene texto, fuentes (posiblemente vacías), datos de cuenta (posiblemente vacíos) e identificador de traza.
  - Given una petición sin identidad de cliente o sin pregunta, When se envía, Then se rechaza con un error de validación descriptivo.
- Dependencias/excepciones: REQ-RAG-004, REQ-ACC-006.
- Historia: modificado por HU-002 (datos de cuenta en la respuesta).

### REQ-PLT-002 — Proveedor de modelo por configuración

- Estado: propuesto
- Fuente/decisión: PRD OBJ-02, OBJ-03 y DEC-01.
- Enunciado: THE SYSTEM SHALL elegir por configuración entre un modelo falso determinista (generación y embeddings) y OpenAI, sin cambiar código; la clave de OpenAI se lee del entorno.
- Criterios de aceptación:
  - Given la configuración del modelo falso, When se ejecuta la suite, Then pasa sin red y sin clave.
  - Given la configuración de OpenAI sin clave en el entorno, When arranca el servicio, Then falla al arrancar con un mensaje que nombra la variable que falta, sin mostrar valores.
- Dependencias/excepciones: las corridas reales con OpenAI son manuales (coste de Luis).

### REQ-PLT-003 — Límites por petición y respuesta degradada

- Estado: propuesto
- Fuente/decisión: PRD §5 (límites de ejecución y degradación controlada).
- Enunciado: IF una petición supera el tiempo máximo, el máximo de llamadas al modelo o el costo máximo configurados, o el proveedor falla, THEN THE SYSTEM SHALL cortar la ejecución y devolver una respuesta degradada definida (mensaje fijo, sin fuentes) en vez de un error sin controlar.
- Criterios de aceptación:
  - Given un modelo falso que tarda más que el tiempo máximo, When se pregunta, Then llega la respuesta degradada dentro del tiempo máximo más un margen pequeño.
  - Given un modelo falso que devuelve error, When se pregunta, Then llega la respuesta degradada y la traza registra el error.
- Dependencias/excepciones: reintentos, fallback y circuit breaker quedan para C4.

### REQ-PLT-004 — Traza de cada respuesta

- Estado: propuesto
- Fuente/decisión: PRD OBJ-04 y DEC-03.
- Enunciado: THE SYSTEM SHALL emitir para cada petición una traza OpenTelemetry con latencia total, tokens, costo estimado y un tramo de recuperación con k, umbral, número de fragmentos usados y sus puntuaciones, y un tramo por cada consulta de cuentas con su operación y el número de registros devueltos, sin importes ni identificadores de cuenta; con token de Logfire en el entorno se envía a Logfire y, sin él, queda en local/consola.
- Criterios de aceptación:
  - Given una pregunta respondida con el modelo falso, When se inspecciona la traza exportada en la prueba, Then contiene latencia, tokens, costo y el tramo de recuperación con sus puntuaciones.
  - Given una pregunta de saldo respondida con el modelo falso, When se inspecciona la traza, Then contiene el tramo de consulta de cuentas con su operación y número de registros, y ningún importe ni número de cuenta.
- Dependencias/excepciones: la vista en Logfire se comprueba manualmente.
- Historia: modificado por HU-002 (tramo de consulta de cuentas).

### REQ-PLT-005 — Evaluación de calidad de F3

- Estado: propuesto
- Fuente/decisión: PRD OBJ-06 y DEC-04.
- Enunciado: THE SYSTEM SHALL incluir una suite de Pydantic Evals con al menos 10 casos de F3 que mida si el top-k contiene la fuente esperada (acierto en k), si la respuesta cita esa fuente y si responde «sin información» cuando corresponde; corre en CI con el modelo falso y manualmente contra OpenAI con informe de puntuación.
- Criterios de aceptación:
  - Given el modelo falso, When se ejecuta la evaluación en CI, Then produce un informe con el acierto en k y la puntuación por caso.
  - Given la evaluación contra OpenAI, When Luis la ejecuta, Then produce el mismo informe con puntuaciones reales.
- Dependencias/excepciones: REQ-RAG-003..005.

### REQ-ACC-001 — Datos ficticios de cuentas

- Estado: propuesto
- Fuente/decisión: PRD §5 y F1; RN-05.
- Enunciado: THE SYSTEM SHALL incluir en el repositorio un conjunto de datos ficticios de cuentas que se carga por un comando del operador, con al menos 3 clientes, al menos uno con dos cuentas (una en soles y otra en dólares), y al menos 60 movimientos en 3 meses, cada uno con fecha, importe con signo, moneda, comercio o concepto y categoría (por ejemplo supermercados, restaurantes, transporte, servicios, sueldo).
- Justificación: F1 necesita datos propios, públicos y reproducibles.
- Criterios de aceptación:
  - Given el conjunto de datos, When se carga dos veces, Then los saldos y el número de movimientos son los mismos las dos veces.
  - Given el conjunto de datos, When se busca un nombre de entidad o persona real, Then no aparece ninguno.
- Dependencias/excepciones: ninguna.

### REQ-ACC-002 — Consulta de saldo

- Estado: propuesto
- Fuente/decisión: PRD F1.
- Enunciado: WHEN el cliente pregunta por su saldo, THE SYSTEM SHALL responder con el saldo disponible de cada una de sus cuentas, o de la cuenta que nombre, con su moneda y la fecha del dato.
- Criterios de aceptación:
  - Given un cliente con una cuenta en soles y otra en dólares, When pregunta «¿cuál es mi saldo?», Then la respuesta da los dos saldos con su moneda, iguales a los del conjunto de datos.
  - Given el mismo cliente, When pregunta «¿cuánto tengo en mi cuenta en dólares?», Then la respuesta da solo el saldo de esa cuenta.
- Dependencias/excepciones: REQ-ACC-001, REQ-ACC-004.

### REQ-ACC-003 — Consulta de movimientos y gasto por período

- Estado: propuesto
- Fuente/decisión: PRD F1 («¿cuánto gasté en supermercados este mes?»).
- Enunciado: WHEN el cliente pregunta por sus movimientos o su gasto, THE SYSTEM SHALL interpretar el período (fechas explícitas o relativas como «este mes», «la semana pasada» o «los últimos 30 días», calculadas sobre una fecha de referencia configurable) y los filtros de categoría o comercio, y responder con los movimientos que cumplen (como máximo 20 listados, con el número total) y la suma de sus importes por moneda.
- Criterios de aceptación:
  - Given la fecha de referencia 2026-12-15 y un cliente con compras en supermercados en diciembre, When pregunta «¿cuánto gasté en supermercados este mes?», Then la respuesta da la suma exacta de esos movimientos del 2026-12-01 al 2026-12-15 y los lista.
  - Given un período con más de 20 movimientos, When se consultan, Then se listan 20, se informa el total y la suma cubre todos.
  - Given una pregunta sin período («¿cuáles son mis movimientos?»), When se responde, Then se usan los últimos 30 días hasta la fecha de referencia y la respuesta lo indica.
- Dependencias/excepciones: REQ-ACC-001, REQ-ACC-004.

### REQ-ACC-004 — Solo datos del cliente autenticado

- Estado: propuesto
- Fuente/decisión: PRD F1 (excepción) y RN-01.
- Enunciado: THE SYSTEM SHALL consultar solo las cuentas del cliente cuya identidad envía el canal; IF la pregunta se refiere a una cuenta u otro cliente ajeno, THEN THE SYSTEM SHALL rechazarla sin revelar si esa cuenta o cliente existe.
- Criterios de aceptación:
  - Given el cliente A, When pregunta por el saldo de una cuenta del cliente B, Then la respuesta indica que solo puede consultar sus propias cuentas y no contiene ningún dato de B.
  - Given cualquier consulta de cuentas, When se inspecciona la consulta al repositorio, Then va filtrada por la identidad recibida y no por un dato tomado del texto de la pregunta.
  - Given una identidad válida sin cuentas en los datos, When pregunta por su saldo, Then la respuesta indica que no tiene cuentas registradas.
- Dependencias/excepciones: REQ-PLT-001.

### REQ-ACC-005 — Sin datos o pregunta ambigua

- Estado: propuesto
- Fuente/decisión: PRD F1 (excepciones) y RN-04.
- Enunciado: IF no hay movimientos en el período pedido, THEN THE SYSTEM SHALL decirlo sin inventar ninguno; IF la pregunta admite más de una cuenta o período y la diferencia cambia la respuesta, o no se puede interpretar el período, THEN THE SYSTEM SHALL pedir la precisión que falta, sin devolver datos.
- Criterios de aceptación:
  - Given un período sin movimientos, When se consulta, Then la respuesta indica que no hay movimientos en ese período y los datos de cuenta van vacíos.
  - Given un cliente con dos cuentas en la misma moneda, When pregunta «¿cuánto tengo en mi cuenta de ahorros?» y ambas son de ahorros, Then se le pide que indique cuál.
  - Given «¿cuánto gasté el mes de Pascuas?», When se responde, Then se le pide un período con fechas o un mes concreto.
- Dependencias/excepciones: sin memoria de conversación: la precisión llega en una pregunta nueva y completa.

### REQ-ACC-006 — Cifras trazables a los datos

- Estado: propuesto
- Fuente/decisión: RN-04; PRD §3 («respuestas correctas sobre *sus* datos»).
- Enunciado: WHEN la respuesta incluye saldos, importes o movimientos, THE SYSTEM SHALL devolver junto al texto los datos de cuenta usados (saldo o lista de movimientos y suma) tal como los dio el repositorio, y cada importe del texto debe coincidir con esos datos; IF el modelo propone un importe que no está en ellos, THEN THE SYSTEM SHALL devolver la respuesta degradada de REQ-PLT-003.
- Criterios de aceptación:
  - Given una consulta de saldo, When se inspecciona la respuesta, Then el importe del texto es igual al de los datos de cuenta devueltos.
  - Given un modelo falso que redacta un importe distinto del de los datos, When se pregunta, Then llega la respuesta degradada y la traza registra el motivo.
- Dependencias/excepciones: REQ-ACC-002, REQ-ACC-003, REQ-PLT-003.

### REQ-ACC-007 — Evaluación de calidad de F1

- Estado: propuesto
- Fuente/decisión: PRD OBJ-06 y DEC-04 («cada corte añade sus casos»).
- Enunciado: THE SYSTEM SHALL incluir una suite de Pydantic Evals con al menos 10 casos de F1 (saldo, gasto por categoría y período, sin datos, ambigua, cuenta ajena) que mida si se llamó a la consulta correcta con los filtros esperados y si las cifras de la respuesta coinciden con las esperadas; corre en CI con el modelo falso y manualmente contra OpenAI con informe de puntuación.
- Criterios de aceptación:
  - Given el modelo falso, When se ejecuta la evaluación en CI, Then produce un informe con la puntuación por caso y el acierto de consulta y de cifras.
  - Given la evaluación contra OpenAI, When Luis la ejecuta, Then produce el mismo informe con puntuaciones reales.
- Dependencias/excepciones: REQ-ACC-002..005.

## Requisitos no funcionales

### NFR-001 — Suite determinista

- Estado y fuente: propuesto; PRD OBJ-03.
- Condición y umbral medible: la suite completa pasa sin red ni clave, dos veces seguidas con el mismo resultado.
- Método de medición/verificación: dos ejecuciones consecutivas del target `verify` sin red.
- Alcance/dependencias: REQ-PLT-002.

### NFR-002 — Sin secretos en el repositorio

- Estado y fuente: propuesto; PRD §11; repositorio público.
- Condición y umbral medible: ninguna clave ni token en archivos versionados; las claves solo en variables de entorno documentadas en `.env.example` sin valor.
- Método de medición/verificación: escáner de secretos en `verify`.
- Alcance/dependencias: todo el repositorio.

### NFR-003 — Documentación operativa

- Estado y fuente: propuesto; PRD §11.
- Condición y umbral medible: `README.md` explica cómo indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, cargar los datos ficticios de cuentas, consultar saldo y movimientos, y leer la traza. `docs/operation.md` se deriva de él en el flujo product-release.
- Método de medición/verificación: seguir `README.md` en limpio con el modelo falso (`fake`) y obtener una respuesta `answered` con fuentes.
- Alcance/dependencias: REQ-RAG-002, REQ-PLT-001..004.
- Historia: modificado por HU-001 (2026-12-20, DP-07 aprobada por Luis) y por HU-002 (datos de cuentas).

## Restricciones e interfaces

| ID | Restricción o interfaz | Fuente | Criterio comprobable |
|---|---|---|---|
| RST-001 | El dominio no importa frameworks ni SDK de modelos; recuperación, generación, almacén de vectores y repositorio de cuentas van detrás de puertos (HU-002 añade el repositorio de cuentas) | CLAUDE.md del producto | Una comprobación de imports en `verify` falla si el dominio importa LangGraph, LangChain, Pydantic AI u OpenAI |

## Historias/capacidades relacionadas

| ID | Historia/capacidad | Requisitos vinculados | Estado |
|---|---|---|---|
| HU-001 | C1 — Preguntas sobre productos y procedimientos con RAG, por REST | REQ-RAG-001..006, REQ-PLT-001..005, NFR-001..003, RST-001 | done (cerrada 2026-12-20, run 9cd6d232) |
| HU-002 | C2 — Consulta de saldo y movimientos, por REST | REQ-ACC-001..007, REQ-RAG-006, REQ-PLT-001, REQ-PLT-004, NFR-003, RST-001 | propuesta |

**HU-001 — Preguntas sobre productos con RAG**

Como cliente del banco ficticio, quiero preguntar por productos y procedimientos y recibir una respuesta con su fuente, para resolver dudas sin llamar al banco; y como equipo integrador, quiero hacerlo por una API REST documentada.

Fuera de alcance: movimientos y saldo (C2), reclamos (C3), reintentos, fallback, circuit breaker, caché semántica y rate limits (C4), gRPC, SDK y cliente C# (C5), búsqueda híbrida y reranking, memoria de conversación entre preguntas, interfaz de usuario, despliegue.

**HU-002 — Consultar saldo y movimientos**

Como cliente del banco ficticio, quiero preguntar en lenguaje natural por mi saldo, mis movimientos y cuánto gasté por categoría o comercio en un período, y recibir cifras exactas de mis cuentas, para no tener que revisar el extracto; y como equipo integrador, quiero recibir esas cifras como datos estructurados en la misma API REST.

Criterios: REQ-ACC-001..007, más REQ-RAG-006, REQ-PLT-001 y REQ-PLT-004 modificados. Las preguntas de productos (C1) siguen funcionando igual.

Fuera de alcance: reclamos (C3), operaciones que mueven dinero, preguntas que mezclan cuentas y productos en una sola petición (se pide hacerlas por separado), conversión entre monedas, extractos descargables, memoria de conversación entre preguntas, resiliencia (C4), gRPC, SDK y cliente C# (C5), autenticación real.

## Elementos retirados

| ID | Requisito anterior | Motivo/decisión | Reemplazo |
|---|---|---|---|
| | | | |
