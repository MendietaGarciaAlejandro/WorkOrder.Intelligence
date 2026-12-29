# 04 — Orquestación de IA, Structured Outputs y Tool Use

## 1. Messages API

Usar Anthropic Messages API (`POST /v1/messages`) desde backend. La API key se obtiene de variables de entorno/User Secrets. Configurar modelo y versión de API; no fijar un ID de modelo que pueda quedar obsoleto.

Para Structured Outputs, configurar `output_config.format` con `type: "json_schema"` y un schema compatible. En la documentación actual, JSON outputs y strict tool use son funciones relacionadas pero distintas; validar la estructura recibida en el backend de todas formas.

## 2. Prompt de análisis

El modelo recibe:
- descripción original del aviso;
- código de activo introducido, si existe;
- instrucciones de extracción y clasificación;
- definiciones de enums;
- schema JSON.

No se envía el catálogo completo de clientes ni historiales innecesarios. Los datos se enriquecen en el backend después del análisis.

## 3. Patrón MVP (más seguro y sencillo)

1. Llamar a Claude para clasificación estructurada.
2. Validar respuesta con DTO y reglas de negocio.
3. Resolver activo e historial por servicios internos.
4. Construir borrador.
5. Pedir aprobación humana.

Este patrón no necesita que el modelo ejecute herramientas. Es suficiente para un MVP útil.

## 4. Tool Use — extensión P2

Con `Anthropic__HerramientasHabilitadas=true` y un código de activo explícito, Claude dispone de dos consultas de solo lectura:

- `get_asset_details(asset_code)` — consulta un activo dentro del tenant/plant autenticado.
- `get_recent_work_orders(asset_code)` — devuelve la fecha y el estado de hasta cinco órdenes recientes del activo autorizado.

Requisitos:

- Definir `input_schema` estricto y `strict: true` cuando el modelo/API elegidos lo soporten.
- `additionalProperties: false`.
- Validar `tool_use.name` contra allowlist del servidor.
- Volver a validar argumentos en C#.
- Tenant y plant se inyectan desde contexto del servidor, nunca desde argumentos del LLM.
- Limitar iteraciones del tool loop (por ejemplo, máximo 2 rondas).
- Limitar filas y campos devueltos.
- Las herramientas son de solo lectura.
- No exponer `execute_sql`, `create_work_order`, `approve_work_order`, shell ni herramientas genéricas.

El catálogo devuelve solo código y nombre. El backend comprueba que el argumento coincide con el código del aviso y que existe en el tenant y la planta autenticados. Admite dos rondas de hasta dos consultas cada una. La API y la interfaz muestran el resultado mínimo que recibió el modelo. Consulta el [protocolo de herramientas de Claude](https://platform.claude.com/docs/en/agents-and-tools/tool-use/how-tool-use-works).

## 5. Structured Outputs no significa verdad

Un JSON que cumple schema puede contener clasificación errónea. Por ello:

- validar existencia del activo;
- validar pertenencia tenant/plant;
- no tratar `suggestedPriority` como decisión aprobada;
- mostrar campos inciertos y datos faltantes;
- mantener el texto original;
- revisión humana obligatoria.

## 6. Tokens y costes

Persistir tokens de entrada/salida de la respuesta cuando estén disponibles. La estimación de coste se calcula con tarifas configuradas externamente:

`estimated_cost = input_tokens / 1_000_000 * input_rate + output_tokens / 1_000_000 * output_rate`

La tarifa se debe actualizar según la lista de precios vigente del modelo y la cuenta. Esta cifra es estimación, no factura definitiva; puede haber caché, redondeos u otros conceptos.

## 7. Resiliencia

- Timeout configurable.
- Cancelar la llamada si el usuario abandona y la operación no debe continuar.
- Reintentar solo fallos transitorios (429/5xx/timeouts) con backoff y máximo pequeño; no reintentar errores 4xx de validación.
- Respetar `Retry-After` si se proporciona.
- Registrar request ID del proveedor si está disponible.
- No guardar payload sensible completo en logs.
