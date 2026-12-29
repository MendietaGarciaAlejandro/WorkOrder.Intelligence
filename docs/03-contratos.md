# 03 — Contratos y datos de WorkOrder Intelligence

## 1. Entrada del aviso

```json
{
  "assetCode": "PH-03",
  "description": "La prensa lleva dos turnos perdiendo presión y hoy ha empezado a hacer un ruido extraño. Hemos reducido el ritmo de producción. No vemos fuga exterior.",
  "reportedAt": "2026-12-29T09:30:00Z"
}
```

La identidad, tenant y planta no se aceptan como campos confiables del body: los deriva el backend de la sesión autenticada.

## 2. Salida de IA propuesta

```json
{
  "assetCode": "PH-03",
  "category": "hydraulic_system",
  "suggestedPriority": "high",
  "productionImpact": "reduced_capacity",
  "symptoms": ["pressure_loss", "abnormal_noise"],
  "observations": ["No visible external leak reported"],
  "missingInformation": ["pressure_reading", "last_maintenance_date"],
  "summary": "Reported progressive pressure loss and abnormal noise"
}
```

Es un ejemplo ilustrativo. No representa un diagnóstico correcto de una prensa real.

## 3. Enums permitidos

- `category`: `hydraulic_system`, `electrical`, `mechanical`, `pneumatic`, `sensor_control`, `unknown`.
- `suggestedPriority`: `low`, `medium`, `high`, `urgent`, `unknown`.
- `productionImpact`: `none_reported`, `reduced_capacity`, `stopped`, `unknown`.

`requiresHumanReview = true` se añade en el backend al construir el DTO de revisión; no forma parte de la salida controlada por el modelo.

## 4. JSON Schema ilustrativo

La estructura exacta debe probarse con la API/modelo seleccionado y ajustarse al subconjunto JSON Schema admitido. Mantener `additionalProperties: false` en cada objeto y todos los campos requeridos; usar `null` cuando un dato pueda faltar.

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "assetCode": { "type": ["string", "null"] },
    "category": {
      "type": "string",
      "enum": ["hydraulic_system", "electrical", "mechanical", "pneumatic", "sensor_control", "unknown"]
    },
    "suggestedPriority": {
      "type": "string",
      "enum": ["low", "medium", "high", "urgent", "unknown"]
    },
    "productionImpact": {
      "type": "string",
      "enum": ["none_reported", "reduced_capacity", "stopped", "unknown"]
    },
    "symptoms": { "type": "array", "items": { "type": "string" } },
    "observations": { "type": "array", "items": { "type": "string" } },
    "missingInformation": { "type": "array", "items": { "type": "string" } },
    "summary": { "type": "string" }
  },
  "required": [
    "assetCode", "category", "suggestedPriority", "productionImpact",
    "symptoms", "observations", "missingInformation", "summary"
  ]
}
```

Validar además longitudes máximas, cantidad máxima de elementos y enums del lado servidor.

## 5. Modelo relacional mínimo

| Entidad | Campos principales |
|---|---|
| Tenant | Id, Name |
| Plant | Id, TenantId, Code, Name |
| Asset | Id, TenantId, PlantId, Code, Name, AssetType, IsActive |
| Incident | Id, TenantId, PlantId, AssetId nullable, OriginalDescription, Status, CreatedAt |
| AiAnalysis | Id, IncidentId, Provider, Model, PromptVersion, Category, SuggestedPriority, ProductionImpact, TokensIn, TokensOut, LatencyMs, CreatedAt |
| WorkOrder | Id, IncidentId, AssetId, Status, Summary, Priority, CreatedAt, ApprovedAt nullable, ApprovedBy nullable |
| AuditEvent | Id, EntityType, EntityId, Action, ActorId, Timestamp, DetailsJson |

Estados sugeridos de orden: `Draft`, `Approved`, `Rejected`. La transición a `Approved` solo se ejecuta mediante una acción autenticada de usuario.
