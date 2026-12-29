# WorkOrder Intelligence

**Triaje de avisos de mantenimiento y preparación asistida de órdenes de trabajo mediante API de Anthropic Claude.**

La aplicación transforma una descripción libre de una incidencia en datos estructurados, valida los datos contra el catálogo de activos, consulta historial mediante el backend y prepara un borrador de orden de trabajo. Una persona revisa, modifica y aprueba el borrador.

## Objetivo del MVP

Demostrar que un LLM externo puede extraer y clasificar información empresarial con Structured Outputs, mientras ASP.NET Core conserva el control de validación, autorización, persistencia, auditoría y aprobación.

## Stack propuesto

- .NET 10 / ASP.NET Core.
- Blazor.
- EF Core + Npgsql + PostgreSQL.
- Anthropic Messages API mediante `HttpClient` tipado.
- Structured Outputs (`output_config.format` con JSON Schema).
- xUnit y pruebas de integración.

El identificador del modelo Claude debe ser configuración (`Anthropic__Model`) y comprobarse contra los modelos disponibles para la cuenta al implementar. No fijar en código un modelo de ejemplo de documentación.

## Configuración orientativa

```text
ConnectionStrings__WorkOrder=Host=localhost;Port=5432;Database=workorder_intelligence;Username=workorder;Password=<local-secret>
Anthropic__ApiKey=<secret>
Anthropic__Model=<modelo-disponible-en-tu-cuenta>
Anthropic__ApiVersion=2026-10-21
Anthropic__MaxTokens=1200
Anthropic__TimeoutSeconds=45
Pricing__InputUsdPerMillion=<precio-vigente>
Pricing__OutputUsdPerMillion=<precio-vigente>
```

La versión de API y el modelo son configurables: verificar los valores vigentes en la documentación oficial al empezar. No guardar la API key en Git ni en el navegador.

## Flujo principal

1. Técnico registra aviso libre.
2. Backend valida entrada y obtiene tenant/planta del usuario.
3. Backend llama a Claude con un JSON Schema para extraer y clasificar.
4. Backend deserializa y valida el resultado.
5. Backend verifica que el activo existe y pertenece al scope autorizado.
6. Backend recupera historial de mantenimiento desde PostgreSQL.
7. Se crea un borrador de orden de trabajo.
8. Responsable revisa, corrige, aprueba o rechaza.
9. Backend registra auditoría, tokens y latencia.

## Criterios de aceptación

- Un aviso en texto libre genera una clasificación estructurada.
- El JSON se valida en servidor; no se confía solo en el schema del proveedor.
- Un activo desconocido o de otro tenant no se acepta.
- Ninguna orden se aprueba automáticamente.
- El proveedor solo recibe los datos necesarios y ficticios.
- La UI presenta al usuario los datos extraídos, incertidumbres y campos ausentes.
- Se registran input/output tokens cuando la respuesta los proporciona.
- Errores 429, 5xx y timeout se manejan de forma controlada.

## Documentación

- [Requisitos y alcance](docs/01-alcance.md)
- [Arquitectura](docs/02-arquitectura.md)
- [Contratos y JSON Schema](docs/03-contratos.md)
- [Orquestación de IA y Tool Use](docs/04-orquestacion-ia.md)
- [Seguridad y operación](docs/05-seguridad-operacion.md)
- [Evaluación](docs/06-evaluacion.md)
- [Plan de implementación](docs/07-plan-implementacion.md)
- [System prompt](docs/prompts/system-prompt.md)
- [Incidencias sintéticas](samples/incidents.json)

## Límites deliberados

No diagnostica definitivamente una avería, no decide intervenciones de seguridad, no asigna automáticamente técnicos, no compra repuestos, no escribe directamente en un GMAO real y no aprueba órdenes sin intervención humana.
