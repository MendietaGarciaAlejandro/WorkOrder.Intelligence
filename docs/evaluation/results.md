# Resultados de evaluación

## Verificación de P0 — 30 de diciembre de 2026

- Cinco pruebas de integración pasaron con PostgreSQL 17 y Anthropic simulado. Cubren permisos, aislamiento, historial, validación, edición, aprobación, rechazo y errores del proveedor.
- Una prueba con `claude-haiku-5-5` clasificó un aviso ficticio de pérdida de presión como `hydraulic_system` y `reduced_capacity`. La API creó un borrador, rechazó una aprobación sin credenciales válidas y guardó la aprobación explícita con su auditoría.
- PostgreSQL registró 750 tokens de entrada, 388 de salida y 3140 ms de latencia de Anthropic para esa llamada.

La evaluación de calidad con el conjunto de avisos de P1 sigue pendiente.
