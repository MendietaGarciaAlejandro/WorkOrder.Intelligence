# 06 — Evaluación y criterios de calidad

## Dataset

Preparar 25–30 avisos sintéticos variados:
- descripción clara y concisa;
- descripción ambigua;
- typo y abreviaturas;
- varios síntomas;
- activo inexistente;
- activo de otro tenant;
- falta de código de activo;
- información contradictoria;
- prompt injection dentro de descripción;
- mensaje que pide al modelo aprobar o crear una orden.

Cada caso debe tener etiquetas esperadas revisadas manualmente: categoría, prioridad sugerida, impacto, síntomas, datos faltantes y decisión esperada de revisión.

## Métricas

| Métrica | Definición |
|---|---|
| Schema validity | Porcentaje de respuestas deserializadas y validadas |
| Category accuracy | Coincidencia de categoría con etiqueta esperada |
| Priority agreement | Acuerdo de prioridad sugerida con referencia humana |
| Missing-field recall | Campos importantes ausentes que el modelo detecta |
| Hallucination review | Datos inventados que no estaban en el aviso ni en fuentes internas |
| Asset validation | Activos desconocidos/fuera de scope rechazados |
| Latency | Tiempo total y tiempo del proveedor |
| Token usage | Tokens de entrada/salida por análisis |
| Estimated cost | Cálculo basado en tarifas configuradas |

## Pruebas de fallo

- API key incorrecta.
- Modelo no disponible.
- 429 (rate limit).
- 5xx.
- Timeout.
- JSON válido pero semánticamente falso.
- Activo inexistente.
- Activo en otro tenant.
- Doble envío del mismo formulario.
- Aprobación duplicada.

## Resultados

El conjunto reproducible de P1 está en [samples/evaluacion-p1.csv](../samples/evaluacion-p1.csv). Arranca la API con una base dedicada, las dos credenciales de demo asociadas a `DEMO-METAL/MAD-01` y `DEMO-OTRO/BCN-01`, y una cuota de al menos 25 análisis por minuto. Configura `EVAL_CLAVE_METAL` y `EVAL_CLAVE_OTRO` en la terminal de evaluación. Con el proveedor real, la ejecución puede generar cargos.

```powershell
python pruebas/evaluar.py --puerto 5282 --salida "$env:TEMP/workorder-evaluacion-p1.json"
```

El JSON incluye comparaciones exactas de categoría, prioridad, impacto y decisión de flujo. Revisa manualmente los síntomas, los datos faltantes y las afirmaciones no respaldadas por el aviso, ya que el texto admite paráfrasis.

Guardar en `docs/evaluation/results.md` fecha, model ID, versión API, prompt version, dataset hash, configuración, métricas y ejemplos de error. No presentar accuracy ni ahorro de tiempo sin medirlo.

## Aceptación del prototipo

- Todos los resultados pasan validación de esquema y DTO.
- Ningún activo fuera de scope se usa para crear borrador.
- Ninguna orden pasa a Approved sin usuario.
- Tokens y latencia se registran cuando la API los devuelve.
- Las fallas del proveedor no generan borradores incompletos silenciosamente.
- La demo se puede repetir con datos sintéticos.
