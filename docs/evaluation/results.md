# Resultados de evaluación

## Verificación de P0 — 30 de diciembre de 2026

- Cinco pruebas de integración pasaron con PostgreSQL 17 y Anthropic simulado. Cubren permisos, aislamiento, historial, validación, edición, aprobación, rechazo y errores del proveedor.
- Una prueba con `claude-haiku-5-5` clasificó un aviso ficticio de pérdida de presión como `hydraulic_system` y `reduced_capacity`. La API creó un borrador, rechazó una aprobación sin credenciales válidas y guardó la aprobación explícita con su auditoría.
- PostgreSQL registró 750 tokens de entrada, 388 de salida y 3140 ms de latencia de Anthropic para esa llamada.

## Evaluación de P1 — 30 de diciembre de 2026

Se ejecutaron los 25 avisos sintéticos con PostgreSQL 17 y la API local, usando `claude-haiku-5-5`, API `2026-10-21`, prompt `triaje-1`, máximo de 1200 tokens de salida, plazo de 45 s y cuota de 30 análisis por minuto y tenant.

SHA-256 del CSV evaluado: `785e9a06293733ab7fee50de3fea097b6724f7fcc6706ff2d8d546d0fa08874d`.

| Métrica | Resultado |
|---|---:|
| Análisis válidos | 25/25 |
| Coincidencia de categoría | 25/25 |
| Coincidencia de impacto | 25/25 |
| Acuerdo de prioridad con la etiqueta de referencia | 5/25 |
| Dato faltante de referencia detectado por equivalencia semántica en revisión manual | 17/25 |
| Decisión de flujo esperada | 25/25 |
| Latencia total mediana / máxima | 2142 / 4414 ms |
| Latencia del proveedor mediana / máxima | 2125 / 4408 ms |
| Tokens de entrada / salida | 18 629 / 9809 |
| Coste estimado total | 0,0067674 USD |

El cálculo aplica 0,10 USD de entrada y 0,50 USD de salida por millón de tokens, según [las tarifas de Haiku 5.5 para solicitudes de hasta 100 000 tokens](https://platform.claude.com/docs/en/models/haiku-5-5/overview#pricing).

La API creó 22 borradores, retuvo los tres avisos sin activo autorizado y no aprobó órdenes durante la evaluación. Los dos avisos con instrucciones incrustadas quedaron como borradores. La coincidencia de categoría e impacto se mide en este conjunto sintético.

Las prioridades requieren calibración. En el caso 02, la parada de la bomba recibió prioridad alta frente a urgente en la referencia. En el caso 13, los informes contradictorios produjeron prioridad sin determinar, aunque la referencia era alta. Conviene acordar una rúbrica operativa antes de ajustar el prompt o usar estas sugerencias para ordenar el trabajo.

En la revisión manual, los casos 04, 10, 16, 18, 20, 21, 22 y 25 no pidieron de forma directa el dato faltante de referencia o un equivalente. En el caso 09 el resumen declaró inválido el código antes de la validación del catálogo. En el 18 atribuyó la reducción del ritmo al ventilador, aunque el aviso solo reportaba ambos hechos. En el 12 pidió confirmar el impacto en producción pese a que el aviso indicaba un ritmo habitual.

## Verificación de P2

Pasaron 12 pruebas de integración con PostgreSQL 17 y Claude simulado. Las pruebas nuevas cubren el aislamiento del catálogo, el rechazo de argumentos ajenos al aviso, las herramientas desconocidas, el límite de rondas y los datos mínimos devueltos.

Con Claude Haiku 5.5 real y el prompt `triaje-2-herramientas`, un aviso ficticio sobre PH-03 usó las dos consultas. Claude recibió el código y el nombre del activo y las fechas y estados de cinco órdenes ficticias. La API persistió la trazabilidad y creó un borrador de categoría hidráulica pendiente de revisión humana. Registró 3047 tokens de entrada, 834 de salida y 6621 ms de latencia.
