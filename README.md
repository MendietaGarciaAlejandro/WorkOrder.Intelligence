# WorkOrder Intelligence

**Triaje de avisos de mantenimiento y preparación asistida de órdenes de trabajo mediante API de Anthropic Claude.**

La aplicación transforma una descripción libre de una incidencia en datos estructurados, valida los datos contra el catálogo de activos, consulta historial mediante el backend y prepara un borrador de orden de trabajo. Una persona revisa, modifica y aprueba el borrador.

## Interfaz

Registro de avisos y consulta de incidencias guardadas:

![Registro de un aviso de mantenimiento](docs/capturas/workorder-registro.png)

Análisis de un aviso ficticio con Claude y revisión del borrador:

![Análisis de un aviso y revisión de una orden de trabajo](docs/capturas/workorder-analisis.png)

## Objetivo del MVP

Demostrar que un LLM externo puede extraer y clasificar información empresarial con Structured Outputs, mientras ASP.NET Core conserva el control de validación, autorización, persistencia, auditoría y aprobación.

## Stack propuesto

- .NET 10 / ASP.NET Core.
- Blazor.
- EF Core + Npgsql + PostgreSQL.
- Anthropic Messages API mediante `HttpClient` tipado.
- Structured Outputs (`output_config.format` con JSON Schema).
- Pruebas de integración con Python y PostgreSQL.

El identificador del modelo Claude debe ser configuración (`Anthropic__Model`) y comprobarse contra los modelos disponibles para la cuenta al implementar. No fijar en código un modelo de ejemplo de documentación.

## Base de datos local

Este proyecto incluye un PostgreSQL independiente, publicado solo en `127.0.0.1:5434`. Requiere Docker Desktop con el motor Linux activo. Desde el directorio `WorkOrder.Intelligence`:

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up -d postgres
docker compose ps
```

Cambia la contraseña de ejemplo antes de arrancar. La base `workorder_intelligence` se crea en el primer inicio del volumen. Para detener el contenedor sin borrar los datos, usa `docker compose down`. El volumen es independiente del PostgreSQL compartido anterior en el puerto 5432; sus datos no se migran automáticamente.

## Inicio de la aplicación

Con el SDK de .NET 10 instalado, desde este directorio configura los secretos locales. Cambia las contraseñas y usa un modelo disponible en tu cuenta de Anthropic:

```powershell
dotnet user-secrets set --project WorkOrder.Api "ConnectionStrings:WorkOrder" "Host=localhost;Port=5434;Database=workorder_intelligence;Username=industrial_ai;Password=TU_PASSWORD_POSTGRES"
dotnet user-secrets set --project WorkOrder.Api "Anthropic:ApiKey" "TU_CLAVE_ANTHROPIC"
dotnet user-secrets set --project WorkOrder.Api "Anthropic:Model" "TU_MODELO"
dotnet user-secrets set --project WorkOrder.Api "Anthropic:ApiVersion" "2026-10-21"
dotnet user-secrets set --project WorkOrder.Api "Demo:Usuarios:responsable:Clave" "UNA_CLAVE_LOCAL_LARGA_Y_UNICA"
dotnet user-secrets set --project WorkOrder.Api "Demo:Usuarios:responsable:Tenant" "DEMO-METAL"
dotnet user-secrets set --project WorkOrder.Api "Demo:Usuarios:responsable:Planta" "MAD-01"
dotnet user-secrets set --project WorkOrder.Api "Demo:Usuarios:responsable:Rol" "Responsable"
dotnet user-secrets set --project WorkOrder.Web "Api:ClaveDemo" "UNA_CLAVE_LOCAL_LARGA_Y_UNICA"
```

En la primera ejecución de una base vacía, activa la creación del esquema y los activos ficticios para la terminal de la API. `EnsureCreated` no migra esquemas existentes; no lo uses como mecanismo de actualización de una base con datos.

```powershell
$env:Demo__InicializarBaseDatos = "true"
dotnet run --project WorkOrder.Api --launch-profile http
```

En otra terminal:

```powershell
dotnet run --project WorkOrder.Web --launch-profile http
```

La interfaz está en `http://localhost:5296` y la comprobación básica de la API en `http://localhost:5282/api/estado`. Esta comprobación no verifica la disponibilidad de la base de datos. Para revisar una orden, edita y guarda sus datos antes de aprobarla o rechazarla.

Las claves de demo identifican al usuario y su tenant, planta y rol mediante configuración del servidor; la interfaz utiliza una sola identidad de demo compartida. Es un mecanismo exclusivamente local: no proporciona inicio de sesión individual ni protege frente a otros usuarios con acceso a la interfaz. No publiques estos servicios ni los utilices con datos reales. Para múltiples usuarios o producción se necesita autenticación y autorización individuales.

## Pruebas de integración

Compila primero la solución y proporciona una base PostgreSQL **dedicada a pruebas**. El script inicia la API y simula Anthropic en el equipo local; crea tablas y datos en esa base y no los elimina. No utiliza una clave real ni realiza llamadas facturables.

```powershell
dotnet build WorkOrder.Intelligence.slnx
$env:CADENA_PRUEBAS = "Host=localhost;Port=PUERTO;Database=BASE_DE_PRUEBAS;Username=USUARIO;Password=PASSWORD"
python pruebas/integracion.py
```

El script necesita que los puertos locales 55828 y 55829 estén libres. Cubre registro, validación, aislamiento, respuesta inválida, borrador, edición, aprobación y rechazo. La compatibilidad con el modelo y la cuenta reales de Anthropic requiere una prueba adicional con credenciales reales.

## Configuración orientativa

```text
ConnectionStrings__WorkOrder=Host=localhost;Port=5434;Database=workorder_intelligence;Username=industrial_ai;Password=<local-secret>
Anthropic__ApiKey=<secret>
Anthropic__Model=<modelo-disponible-en-tu-cuenta>
Anthropic__ApiVersion=2026-10-21
Anthropic__MaxTokens=1200
Anthropic__TimeoutSeconds=45
Anthropic__AnalisisPorMinuto=10
Anthropic__Habilitado=true
Anthropic__HerramientasHabilitadas=false
Pricing__InputUsdPerMillion=<precio-vigente>
Pricing__OutputUsdPerMillion=<precio-vigente>
```

La versión de API y el modelo son configurables: verificar los valores vigentes en la documentación oficial al empezar. No guardar la API key en Git ni en el navegador.

`Anthropic__TimeoutSeconds` fija el plazo total de la llamada, incluido el posible reintento. La API reintenta una vez ante un 429 o un 5xx y respeta `Retry-After` cuando cabe en ese plazo. Si el proveedor agota el plazo, la API devuelve un 504.

La cuota local cuenta solicitudes de análisis por tenant y por ventana de un minuto en cada instancia de la API. El límite configurable de salida admite hasta 4096 tokens por llamada y los avisos admiten hasta 4000 caracteres. Pon `Anthropic__Habilitado=false` para desactivar las llamadas. La consulta del aviso devuelve el modelo, la versión del prompt, los tokens, la latencia y el coste estimado. El coste requiere ambas tarifas en USD por millón de tokens y el uso informado por el proveedor.

Activa `Anthropic__HerramientasHabilitadas=true` en la terminal de la API para la demo de P2. Registra un aviso ficticio con un código explícito, por ejemplo `PH-03`. Claude puede consultar el catálogo y el historial de ese activo en hasta dos rondas de herramientas. Cada intercambio admite como máximo un reintento y el análisis completo comparte el plazo configurado. La interfaz muestra el nombre y el resultado mínimo de cada consulta. Las consultas son de solo lectura y las órdenes siguen requiriendo aprobación humana.

## Flujo principal

1. Técnico registra aviso libre.
2. Backend valida entrada y obtiene tenant/planta del usuario.
3. Backend llama a Claude con un JSON Schema para extraer y clasificar.
4. Backend deserializa y valida el resultado.
5. Backend verifica que el activo existe y pertenece al scope autorizado.
6. Backend recupera historial de mantenimiento desde PostgreSQL.
7. Se crea un borrador de orden de trabajo.
8. Responsable revisa, corrige, aprueba o rechaza.
9. Backend registra auditoría, tokens y latencia cuando están disponibles.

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
- [Generación y uso de datos sintéticos](samples/README.md)

## Límites deliberados

No diagnostica definitivamente una avería, no decide intervenciones de seguridad, no asigna automáticamente técnicos, no compra repuestos, no escribe directamente en un GMAO real y no aprueba órdenes sin intervención humana.
