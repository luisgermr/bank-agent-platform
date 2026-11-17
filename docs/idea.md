# Idea

Estado: aprobado por Luis (2026-11-17).

## Problema
Llevar un agente de IA de un prototipo a producción en una organización regulada exige más que el agente: los equipos que lo consumen necesitan un componente estable, versionado y operable por su cuenta. Los prototipos típicos acoplan el dominio al proveedor de modelos, no controlan latencia, costo ni errores del proveedor, y no se pueden observar ni degradar de forma controlada.

## Usuarios
- **Equipos integradores** (canales web, app móvil, backoffice): consumen el agente como API REST/gRPC o SDK, sin conocer el modelo ni el framework que lo mueve.
- **Clientes del banco ficticio**: hablan con el agente para consultar sus movimientos y abrir reclamos.
- **Operación**: necesita trazas, métricas de latencia, tokens y costo, límites y rollback para operar el componente.

## Oportunidad
Un componente de referencia, público, que muestre de punta a punta cómo se empaqueta un agente para producción:
- capa de modelos e inferencia aislada del dominio (ports & adapters), de modo que cambiar de modelo, proveedor o framework no afecte al consumidor;
- integración con servicios de IA resiliente: streaming, caching semántico, rate limits, timeouts, retries con backoff, circuit breaker, fallback entre modelos y control de costo por request;
- límites de ejecución del agente (iteraciones, tiempo, costo) y degradación controlada;
- contratos versionados (semver, retrocompatibilidad) en API y SDK;
- observabilidad con OpenTelemetry y documentación operativa.

## Alcance del dominio (ficticio)
- Consultar movimientos y saldo de una cuenta del cliente autenticado.
- Abrir un reclamo sobre un movimiento, con confirmación explícita del cliente antes de crearlo.
- Responder preguntas sobre productos y procedimientos del banco desde su documentación (RAG).

Todos los datos son ficticios. No hay dinero real, transferencias ni datos de clientes reales.

## Fuera de alcance
- Interfaz de usuario propia (el consumidor es otro equipo; se probará por API, SDK y una consola mínima si hace falta).
- Operaciones que muevan dinero.
- Despliegue productivo real; se demuestra en contenedores locales y CI.

## Criterio de éxito
- Un equipo integrador puede instalar el SDK, llamar al agente y operarlo leyendo solo la documentación del repo.
- Cambiar el proveedor de modelo es configuración, demostrado con al menos dos proveedores.
- Toda la suite corre determinista sin red ni modelo real.
- Cada respuesta deja una traza con latencia, tokens y costo.

## Pendiente de definir
- Uso de Azure OpenAI real o solo contra un modelo falso (depende de una suscripción).
- Primer corte de punta a punta y orden de las capacidades.
