# Bank Agent Platform — estado del proyecto

Revisión: 2026-11-12

## Situación actual
Producto creado el 2026-11-12 en Software Factory (`bank-agent-platform`, flujo `product-delivery` v10, sin UI ni diseño). Repositorio público `luisgermr/bank-agent-platform`, `main` publicado con el andamiaje (`4fa3bba`). Objetivo de Luis: un único proyecto de portafolio que cubra lo que pide una vacante de AI Software Engineer (sector financiero) y que su experiencia previa no muestra en Python.

## Decisiones vigentes
- Un solo proyecto, con datos ficticios: el agente de atención de un banco (consultas de movimientos y reclamos).
- Python 3.12. Frameworks requeridos por Luis: LangGraph y LangChain; Pydantic AI para la capa de modelos. Reparto propuesto (sin confirmar, valor reversible): LangGraph orquesta, Pydantic AI llama al modelo, LangChain se ocupa del RAG y las herramientas; todos detrás de puertos.
- Observabilidad con OpenTelemetry; Logfire como un destino posible.
- Entrega con API REST y gRPC, SDK Python con semver y cliente C#.

## Decisiones pendientes
- Suscripción de Azure / Azure OpenAI: planteada el 2026-11-12, sin respuesta. Mientras tanto, el adaptador de Azure se prueba contra un modelo falso.

## Próximo paso
Abrir la primera historia con `start --kind product` (discovery → PRD → requisitos → arquitectura y estándares) y definir el primer corte de punta a punta. Los targets `verify`, `integration_check` y `build` son provisionales y fallan hasta que la arquitectura fije los comandos reales.

## Límites
Sin código ni pruebas todavía. Los agentes `bank-agent-platform--*` se instalaron en la sesión central; pueden requerir una sesión nueva de Claude Code para aparecer.
