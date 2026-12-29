# 02 — Arquitectura de WorkOrder Intelligence

## 1. Vista lógica

```mermaid
flowchart TD
    U[Técnico / Blazor] --> API[ASP.NET Core API]
    API --> VAL[Validación de entrada y scope]
    VAL --> AI[Incident Analysis Service]
    AI --> AN[Anthropic Messages API]
    AN --> AI
    AI --> JSON[Deserialización + validación servidor]
    JSON --> ASSET[Asset Repository]
    ASSET --> DB[(PostgreSQL)]
    JSON --> HIST[Maintenance History Service]
    HIST --> DB
    HIST --> DRAFT[Draft Work Order]
    DRAFT --> REVIEW[Revisión humana]
    REVIEW --> AUD[Auditoría]
    AUD --> DB
```

## 2. Componentes

### Blazor UI

- Formulario de incidencia.
- Panel de análisis con campos extraídos y nivel sugerido.
- Señalización de información faltante.
- Vista de antecedentes.
- Revisión editable de borrador.
- Botones explícitos: aprobar y rechazar.

### ASP.NET Core API

- Autenticación/autorización sencilla de demo.
- Validación de longitud y campos.
- Contexto de tenant/planta.
- Orquestación Anthropic.
- Validación de la salida.
- Repositorios de activos, historial y órdenes.
- Auditoría y métricas.

### Anthropic adapter

- `IIncidentAnalysisProvider` abstrae el proveedor.
- `AnthropicIncidentAnalysisProvider` usa `POST /v1/messages`.
- Model ID y API version configurables.
- Usa `output_config.format` con `type: json_schema` para clasificación.
- Captura `usage.input_tokens` y `usage.output_tokens` si aparecen en la respuesta.

### Domain services

- `IncidentTriageService`: reglas deterministas y composición.
- `AssetLookupService`: comprueba que el activo existe y es accesible.
- `WorkOrderDraftService`: compone borrador desde datos validados.
- `ApprovalService`: transiciones permitidas y auditoría.

## 3. Flujo de datos recomendado

1. Persistir aviso original con estado `Received`.
2. Obtener contexto tenant/plant del servidor.
3. Enviar a proveedor texto mínimo: descripción, código de activo si lo aportó el usuario y etiquetas no sensibles necesarias.
4. Recibir structured output.
5. Deserializar y validar de nuevo en el backend.
6. Resolver activo desde DB y comprobar scope; ignorar cualquier tenant/plant sugerido por el LLM.
7. Recuperar historial internamente.
8. Persistir análisis y borrador `Draft`.
9. Revisión humana y transición a `Approved` o `Rejected`.

## 4. Contratos de servicio sugeridos

```csharp
public interface IIncidentAnalysisProvider
{
    Task<IncidentAnalysis> AnalyzeAsync(
        IncidentAnalysisInput input,
        CancellationToken cancellationToken);
}

public interface IAssetRepository
{
    Task<Asset?> FindAuthorizedAsync(
        Guid tenantId,
        Guid plantId,
        string assetCode,
        CancellationToken cancellationToken);
}
```

## 5. Manejo de errores

- `400`: entrada inválida.
- `404`: activo inexistente o no visible para el usuario (evitar revelar otros tenants).
- `422`: salida del proveedor no supera validación de negocio.
- `429`: límite del proveedor; mensaje y reintento controlado si procede.
- `502/503`: proveedor no disponible.
- `504`: timeout.

Los códigos definitivos dependen del diseño final de API; mantener errores coherentes y sin filtrar detalles del proveedor al cliente.

## 6. Idempotencia

Guardar un identificador de análisis y un hash del aviso. Evitar que reintentar una misma solicitud cree varios borradores. La acción de aprobar debe ser idempotente o bloquear transiciones repetidas.
