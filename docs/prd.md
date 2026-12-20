# PRD — Bank Agent Platform

Estado: aprobado por Luis (2026-11-17); v0.2 con el orden de cortes cambiado por Luis (2026-12-07)

Versión: 0.2 · Fecha: 2026-12-07 · Responsable de producto: Luis (redacta el Lead)

Fuente: [idea aprobada](idea.md) (Luis, 2026-11-17).

## 1. Resumen

Componente de referencia, público y con datos ficticios, que empaqueta un agente de atención bancaria (movimientos, saldo, reclamos y preguntas sobre productos) para que otros equipos lo consuman y operen en producción: API REST y gRPC, SDK Python versionado, cliente C#, capa de modelos intercambiable, integración resiliente con proveedores de IA y observabilidad con OpenTelemetry. Es el proyecto de portafolio de Luis para vacantes de AI Software Engineer en el sector financiero.

## 2. Problema y oportunidad

- Problema observable: los prototipos de agentes acoplan el dominio al proveedor de modelos, no controlan latencia, costo ni errores del proveedor, no se pueden observar ni degradar de forma controlada y no ofrecen un contrato estable a quien los consume.
- A quién afecta: equipos integradores de canales (web, móvil, backoffice) y equipos de operación en organizaciones reguladas.
- Evidencia o fuente: análisis de la vacante objetivo hecho con Luis (sesión 2026-11-12); la experiencia previa de Luis no muestra estas capacidades en Python.
- Alternativa actual y sus límites: ejemplos de frameworks (LangGraph, LangChain, Pydantic AI) que muestran el agente pero no su empaquetado, versionado, resiliencia ni operación.

## 3. Usuarios y necesidades

| Usuario/segmento | Contexto | Necesidad | Resultado que valora |
|---|---|---|---|
| Equipo integrador | Construye un canal que habla con el agente | Contrato estable (REST, gRPC, SDK) sin conocer modelo ni framework | Integrar leyendo solo la documentación; actualizaciones sin romper su código |
| Cliente del banco ficticio | Usa un canal del banco | Consultar movimientos y saldo, abrir reclamos y resolver dudas de productos | Respuestas correctas sobre *sus* datos; nada se crea sin su confirmación |
| Operación | Mantiene el componente en marcha | Trazas, métricas de latencia, tokens y costo; límites; degradación y rollback | Diagnosticar y contener fallos del proveedor sin tocar código |
| Evaluador técnico (reclutador o entrevistador) | Revisa el repositorio público | Ver de punta a punta cómo se lleva un agente a producción | Entender diseño y evidencia en minutos; poder ejecutarlo en local |

## 4. Objetivos y métricas de resultado

| ID | Resultado esperado | Métrica y método | Línea base | Objetivo/fecha |
|---|---|---|---|---|
| OBJ-01 | Un integrador usa el agente solo con la documentación | Recorrido documentado instalar SDK → llamar → leer traza, ejecutado en limpio en CI | No existe | Al cerrar el corte de entrega (C5); sin fecha comprometida |
| OBJ-02 | Cambiar de proveedor de modelo es configuración | Misma suite de escenarios en verde con al menos dos proveedores, sin cambio de código | No existe | Desde C1 con modelo falso + un proveedor real (ver DEC-01) |
| OBJ-03 | La suite es determinista | Suite completa en CI sin red ni modelo real, verde dos veces seguidas | No existe | Desde C1 |
| OBJ-04 | Cada respuesta es observable | 100 % de respuestas con traza que incluye latencia, tokens y costo estimado | No existe | Desde C1 |
| OBJ-06 | La calidad de las respuestas se mide, no se supone | Suite de casos de evaluación con Pydantic Evals por flujo (F1–F3); en CI contra el modelo falso, y manual contra OpenAI con informe de puntuación (en RAG, también la calidad de la recuperación: si el top-k contiene la fuente correcta) | No existe | Desde C1 para F3; cada corte añade sus casos |
| OBJ-05 | Los fallos del proveedor no se propagan sin control | Escenarios de timeout, error y límite de costo terminan en respuesta degradada definida | No existe | C4 |

Son objetivos de un proyecto de portafolio; ninguna fecha está comprometida.

## 5. Alcance

### Incluye
- Consulta de movimientos y saldo del cliente autenticado (datos ficticios).
- Reclamo sobre un movimiento, creado solo tras confirmación explícita del cliente.
- Preguntas sobre productos y procedimientos respondidas desde la documentación ficticia del banco (RAG), citando la fuente.
- Capa de modelos tras puertos: modelo falso determinista para pruebas y adaptadores de proveedores reales.
- Resiliencia con proveedores: streaming, timeouts, reintentos con backoff, circuit breaker, fallback entre modelos, rate limits, caché semántica y control de costo por request.
- Límites de ejecución del agente (iteraciones, tiempo, costo) y degradación controlada.
- Entrega: API REST y gRPC, SDK Python con semver y cliente C# generado desde el `.proto`.
- Evaluación de calidad del agente con Pydantic Evals (DEC-04).
- Observabilidad con OpenTelemetry, visualizada en Pydantic Logfire (DEC-03), y documentación operativa.

### Fuera de alcance
- Interfaz de usuario propia (se prueba por API, SDK y, si hace falta, una consola mínima).
- Operaciones que muevan dinero (transferencias, pagos).
- Datos de clientes reales y autenticación real de un banco.
- Despliegue productivo real; se demuestra en contenedores locales y CI.

## 6. Flujos principales

**F1. Consultar movimientos o saldo**
- Actor: cliente, a través de un canal integrador.
- Disparador: pregunta en lenguaje natural («¿cuánto gasté en supermercados este mes?»).
- Precondiciones: cliente autenticado por el canal; el agente recibe su identidad, no credenciales.
- Recorrido: el agente interpreta la pregunta, consulta solo las cuentas de ese cliente y responde con los datos.
- Resultado: respuesta con los movimientos o el saldo y su traza.
- Excepciones: cuenta de otro cliente → se rechaza; sin datos en el período → lo dice; pregunta ambigua → pide precisión.

**F2. Abrir un reclamo**
- Actor: cliente.
- Disparador: el cliente desconoce o disputa un movimiento.
- Precondiciones: el movimiento pertenece al cliente.
- Recorrido: el agente identifica el movimiento, propone el reclamo con su resumen y espera confirmación; solo al confirmar lo crea y devuelve su número.
- Resultado: reclamo creado una sola vez, con número.
- Excepciones: el cliente no confirma o cancela → no se crea nada; reintento del canal → no se duplica.

**F3. Preguntar por productos y procedimientos**
- Actor: cliente.
- Disparador: duda sobre un producto o trámite.
- Recorrido: el agente busca en la documentación ficticia y responde citando la fuente.
- Resultado: respuesta con fuente.
- Excepciones: sin información en la documentación → lo dice en vez de inventar.

**F4. Operar el componente**
- Actor: operación.
- Disparador: degradación del proveedor, costo o latencia anómalos.
- Recorrido: revisa trazas y métricas, ajusta límites, proveedor o fallback por configuración.
- Resultado: servicio contenido sin cambio de código.

## 7. Reglas y restricciones de negocio

- RN-01: el agente solo accede a datos del cliente autenticado que recibe del canal.
- RN-02: ninguna acción que cree o cambie datos (reclamo) se ejecuta sin confirmación explícita del cliente en la misma conversación.
- RN-03: el agente no mueve dinero.
- RN-04: si no tiene información fiable, el agente lo dice; no inventa datos de cuentas ni de productos.
- RN-05: todos los datos son ficticios.

## 8. Dependencias, riesgos y supuestos

| Tipo | Descripción | Fuente/impacto | Tratamiento o decisión pendiente |
|---|---|---|---|
| Dependencia | Proveedor real de modelos: OpenAI (DEC-01) | Requiere clave de Luis en el entorno; sin ella solo corre el modelo falso | Clave fuera del repo; pruebas reales manuales |
| Riesgo | Costo de llamadas a modelos reales | Gasto de Luis | Suite sin modelo real; pruebas reales manuales y acotadas |
| Riesgo | Alcance amplio para un portafolio | Proyecto inacabado | Cortes verticales entregables uno a uno (DEC-02) |
| Dependencia | Cuenta de Pydantic Logfire de Luis (DEC-03) | Servicio externo: recibe trazas con datos ficticios; sin token, las trazas quedan en local/consola | Token fuera del repo, en el entorno |
| Supuesto | La autenticación la hace el canal; el agente recibe la identidad del cliente | Simplifica el corte | Reversible; registrado por el Lead |
| Supuesto | Español como idioma de las conversaciones y de la documentación ficticia | Afecta datos y RAG | Reversible; registrado por el Lead |

## 9. Decisiones pendientes

| ID | Pregunta | Alternativas e impacto | Responsable | Estado |
|---|---|---|---|---|
| DEC-01 | ¿Qué proveedores reales de modelo se usan? | (a) Azure OpenAI: alineado con la vacante, requiere suscripción. (b) Modelo local con Ollama (p. ej. Qwen pequeño): gratis, sin cuenta, corre en la laptop, más lento. (c) Otro proveedor por API con clave propia. Recomendado: modelo falso + Ollama ya; Azure como segundo real cuando haya suscripción | Luis | decidido 2026-11-17: (c) API de OpenAI con clave de Luis (variable de entorno), pago por uso; prepara el paso a Azure OpenAI, que sigue aplazado |
| DEC-02 | Primer corte y orden de capacidades | C1 preguntas de productos y procedimientos con RAG (F3) por REST, con modelo falso, un proveedor real, límites y traza; C2 consulta de movimientos/saldo (F1); C3 reclamo con confirmación (F2); C4 resiliencia completa (circuit breaker, fallback, caché semántica, rate limits); C5 gRPC, SDK Python semver y cliente C# | Luis | decidido 2026-12-07: RAG primero, para aprender RAG/top-k de cara a la mentoría; HU-001 = C1 (RAG). Sustituye el orden del 2026-11-17 (C1 consulta, C2 reclamo, C3 RAG) |
| DEC-03 | ¿Dónde se visualiza la telemetría? | Decidido 2026-11-17 (Luis): Pydantic Logfire, alimentado por la instrumentación OpenTelemetry de Pydantic AI; la instrumentación sigue siendo OpenTelemetry estándar, así que otro destino es configuración | Luis | decidido |
| DEC-04 | ¿Cómo se evalúa la calidad del agente? | Decidido 2026-11-17 (Luis): Pydantic Evals, con casos por flujo; las corridas contra el modelo real consumen la clave de OpenAI | Luis | decidido |

## 10. Requisitos y aceptación

La especificación detallada vive en `requirements.md`, con IDs estables y criterios verificables. Este PRD mantiene el contexto y resultados de negocio; no duplica la lista normativa de requisitos.

## 11. Lanzamiento y operación

- Restricciones de lanzamiento: repositorio público; sin despliegue productivo; cada corte se publica al cerrarse su historia.
- Soporte/operación: guía de operación en `README.md` desde el primer corte; `docs/operation.md` se deriva de ella al preparar el release (DP-07 de HU-001, aprobada por Luis el 2026-12-20).
- Privacidad, seguridad o cumplimiento relevantes: solo datos ficticios; ninguna clave ni secreto en el repositorio; las claves de proveedores se leen del entorno.

## 12. Historial

| Versión | Fecha | Cambio | Autor/revisor |
|---|---|---|---|
| 0.1 | 2026-11-17 | Borrador inicial desde la idea aprobada; aprobado | Lead / Luis |
| 0.2 | 2026-12-07 | DEC-02: RAG (F3) pasa a ser el primer corte y HU-001; OBJ-06 empieza por F3 | Lead / Luis |
