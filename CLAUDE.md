# Bank Agent Platform

## Contexto del producto
- Propósito: plataforma de referencia para llevar un agente de IA a producción en un banco ficticio: el agente atiende consultas de movimientos y abre reclamos, y se entrega como API (REST y gRPC) y SDK versionados.
- Usuarios: equipos internos que integran el agente en sus canales (consumidores del SDK/API) y clientes del banco ficticio (usuarios finales del agente).
- Datos: todos ficticios. No se usan datos reales de clientes ni de ninguna entidad financiera.
- Decisiones de negocio vigentes: en docs/ (idea, PRD, requisitos).

## Ingeniería
- Mantén este repositorio independiente. Es público: no registres secretos, credenciales ni datos personales.
- El dominio no importa frameworks ni proveedores: LangGraph, Pydantic AI, LangChain y los SDK de modelos viven en adaptadores detrás de puertos.
- Declara stack y comandos reales en project.yaml; los targets provisionales fallan hasta sustituirlos.
