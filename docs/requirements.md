# Requisitos

Estado: en revisión

Fuente de negocio: [docs/prd.md](prd.md) v0.2 (DEC-02: C1 = RAG de productos y procedimientos) · Versión: 0.1 · Fecha: 2026-12-07

Un producto con un único `requirements.md`: los IDs llevan prefijo por capacidad (`PLT` plataforma, `RAG` preguntas sobre productos). Los criterios Given/When/Then son ejemplos verificables; el enunciado es la norma.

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

### REQ-RAG-006 — Fuera del ámbito de C1

- Estado: propuesto
- Fuente/decisión: DEC-02 (F1 y F2 llegan en C2 y C3); RN-01, RN-03.
- Enunciado: IF el cliente pide sus movimientos, su saldo, abrir un reclamo o mover dinero, THEN THE SYSTEM SHALL responder que esa operación aún no está disponible en este canal, sin acceder a datos de cuentas.
- Criterios de aceptación:
  - Given la pregunta «¿cuál es mi saldo?», When se responde, Then se indica que no está disponible y no se consulta ningún dato de cuenta.
- Dependencias/excepciones: se modifica en C2 y C3.

### REQ-PLT-001 — API REST de conversación

- Estado: propuesto
- Fuente/decisión: PRD §1 y §5 (API REST); supuesto: el canal autentica y envía la identidad del cliente.
- Enunciado: WHEN un canal envía por REST una pregunta con la identidad del cliente, THE SYSTEM SHALL devolver la respuesta, sus fuentes y un identificador de traza, con un esquema documentado en OpenAPI.
- Criterios de aceptación:
  - Given una petición válida, When se envía, Then la respuesta tiene texto, fuentes (posiblemente vacías) e identificador de traza.
  - Given una petición sin identidad de cliente o sin pregunta, When se envía, Then se rechaza con un error de validación descriptivo.
- Dependencias/excepciones: REQ-RAG-004.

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
- Enunciado: THE SYSTEM SHALL emitir para cada petición una traza OpenTelemetry con latencia total, tokens, costo estimado y un tramo de recuperación con k, umbral, número de fragmentos usados y sus puntuaciones; con token de Logfire en el entorno se envía a Logfire y, sin él, queda en local/consola.
- Criterios de aceptación:
  - Given una pregunta respondida con el modelo falso, When se inspecciona la traza exportada en la prueba, Then contiene latencia, tokens, costo y el tramo de recuperación con sus puntuaciones.
- Dependencias/excepciones: la vista en Logfire se comprueba manualmente.

### REQ-PLT-005 — Evaluación de calidad de F3

- Estado: propuesto
- Fuente/decisión: PRD OBJ-06 y DEC-04.
- Enunciado: THE SYSTEM SHALL incluir una suite de Pydantic Evals con al menos 10 casos de F3 que mida si el top-k contiene la fuente esperada (acierto en k), si la respuesta cita esa fuente y si responde «sin información» cuando corresponde; corre en CI con el modelo falso y manualmente contra OpenAI con informe de puntuación.
- Criterios de aceptación:
  - Given el modelo falso, When se ejecuta la evaluación en CI, Then produce un informe con el acierto en k y la puntuación por caso.
  - Given la evaluación contra OpenAI, When Luis la ejecuta, Then produce el mismo informe con puntuaciones reales.
- Dependencias/excepciones: REQ-RAG-003..005.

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
- Condición y umbral medible: `README.md` explica cómo indexar, arrancar, elegir proveedor, ajustar k, umbral y límites, y leer la traza. `docs/operation.md` se deriva de él en el flujo product-release.
- Método de medición/verificación: seguir `README.md` en limpio con el modelo falso (`fake`) y obtener una respuesta `answered` con fuentes.
- Alcance/dependencias: REQ-RAG-002, REQ-PLT-001..004.
- Historia: modificado por HU-001 (2026-12-20, DP-07 aprobada por Luis).

## Restricciones e interfaces

| ID | Restricción o interfaz | Fuente | Criterio comprobable |
|---|---|---|---|
| RST-001 | El dominio no importa frameworks ni SDK de modelos; recuperación, generación y almacén de vectores van detrás de puertos | CLAUDE.md del producto | Una comprobación de imports en `verify` falla si el dominio importa LangGraph, LangChain, Pydantic AI u OpenAI |

## Historias/capacidades relacionadas

| ID | Historia/capacidad | Requisitos vinculados | Estado |
|---|---|---|---|
| HU-001 | C1 — Preguntas sobre productos y procedimientos con RAG, por REST | REQ-RAG-001..006, REQ-PLT-001..005, NFR-001..003, RST-001 | done (cerrada 2026-12-20, run 9cd6d232) |

**HU-001 — Preguntas sobre productos con RAG**

Como cliente del banco ficticio, quiero preguntar por productos y procedimientos y recibir una respuesta con su fuente, para resolver dudas sin llamar al banco; y como equipo integrador, quiero hacerlo por una API REST documentada.

Fuera de alcance: movimientos y saldo (C2), reclamos (C3), reintentos, fallback, circuit breaker, caché semántica y rate limits (C4), gRPC, SDK y cliente C# (C5), búsqueda híbrida y reranking, memoria de conversación entre preguntas, interfaz de usuario, despliegue.

## Elementos retirados

| ID | Requisito anterior | Motivo/decisión | Reemplazo |
|---|---|---|---|
| | | | |
