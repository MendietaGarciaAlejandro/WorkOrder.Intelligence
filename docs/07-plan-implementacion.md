# 07 — Plan de implementación de WorkOrder Intelligence

## P0 — flujo vertical

1. Crear API, UI y base de datos.
2. Sembrar dos tenants, dos plantas y varios activos sintéticos.
3. Crear formulario y persistir aviso original.
4. Crear `IIncidentAnalysisProvider`.
5. Implementar Anthropic Messages API mediante HttpClient tipado.
6. Implementar Structured Outputs con JSON Schema.
7. Validar respuesta y enums en backend.
8. Resolver activo y recuperar historial internamente.
9. Crear WorkOrder Draft.
10. Implementar aprobar/rechazar y auditoría.

## P1 — robustez

11. Registrar modelo, prompt version, tokens, latencia y coste estimado.
12. Timeout, cancelación y reintentos limitados.
13. Rate limit y límite de tokens.
14. Pruebas de tenant isolation.
15. Dataset de 25 casos y reporte.

## P2 — Tool Use

16. Añadir `get_asset_details` y `get_recent_work_orders` como herramientas estrictamente de solo lectura.
17. Validar `tool_use` y argumentos en servidor.
18. Limitar rondas y resultados.
19. Mostrar en la demo qué herramienta se solicitó y qué resultado mínimo volvió.

## Endpoints orientativos

- `POST /api/incidents` — registrar aviso.
- `POST /api/incidents/{id}/analyze` — solicitar análisis IA.
- `GET /api/incidents/{id}` — consultar estado y análisis.
- `POST /api/work-orders/{id}/approve` — aprobar con usuario autorizado.
- `POST /api/work-orders/{id}/reject` — rechazar con motivo.

## Definición de terminado

- Caso sintético se analiza y devuelve clasificación estructurada.
- El activo se valida dentro del tenant/planta.
- Se crea borrador con historial y datos de IA.
- El usuario puede editar, aprobar o rechazar.
- Las operaciones quedan auditadas.
- API key no aparece en navegador, repositorio o logs.
- README permite ejecutar la aplicación desde cero.
