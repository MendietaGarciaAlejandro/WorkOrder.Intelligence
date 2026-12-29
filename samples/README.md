# Datos sintéticos de WorkOrder Intelligence

El conjunto generado contiene 247 avisos y 120 antecedentes para los cuatro activos ficticios del catálogo existente. Los 240 avisos de plantilla combinan cinco categorías, cuatro impactos, turnos y duraciones. Se añaden siete casos de activo ausente, activo inexistente, otro tenant, información contradictoria, instrucciones incrustadas, abreviaturas y descripción ambigua.

- [Avisos generados](generados/avisos.csv)
- [Antecedentes para PostgreSQL](generados/antecedentes.sql)
- [Casos originales de evaluación](evaluacion-p1.csv)
- [Generador](generar_datos.py)

Todos los casos son ficticios. Las etiquetas son hipótesis generadas y llevan `revision=pendiente`. En particular, `unknown` en la columna de prioridad es un marcador sin calibrar. El evaluador no calcula coincidencia de prioridad para estos casos. Antes de usar las etiquetas como referencia, una persona debe revisarlas, incluidos síntomas y datos faltantes.

## Regenerar

Desde `WorkOrder.Intelligence`:

```powershell
python samples/generar_datos.py
python pruebas/test_datos_sinteticos.py
```

La semilla predeterminada es `20261230`. Para otro volumen o semilla:

```powershell
python samples/generar_datos.py --semilla 42 --avisos 1000 --antecedentes 500 --salida samples/otra-muestra
```

El número de avisos indicado corresponde a las plantillas. El generador añade los siete casos especiales. Cada ejecución sobrescribe `avisos.csv` y `antecedentes.sql` en el directorio de salida.

## Cargar antecedentes

Inicializa primero el esquema de WorkOrder con la API, como se explica en el README principal. Desde este directorio, con el PostgreSQL del proyecto en marcha y el usuario configurado como `industrial_ai`:

```powershell
Get-Content -Raw -Encoding utf8 samples/generados/antecedentes.sql |
    docker compose exec -T postgres psql -U industrial_ai -d workorder_intelligence -v ON_ERROR_STOP=1
```

Si configuraste otro usuario, sustituye `industrial_ai`. La carga añade avisos y órdenes de demostración en una transacción. Repetirla con la misma semilla no duplica los registros. Utiliza los cuatro activos predefinidos y omite los que no estén en el catálogo. Las órdenes históricas tienen estados ficticios y no representan decisiones de usuarios reales.

## Evaluar

Arranca la API con las claves de ambos tenants y define `EVAL_CLAVE_METAL` y `EVAL_CLAVE_OTRO`, como en la [guía de evaluación](../docs/06-evaluacion.md). El siguiente ejemplo procesa 20 avisos y guarda los resultados de forma incremental:

```powershell
python pruebas/evaluar.py --dataset samples/generados/avisos.csv --max-casos 20 --pausa 7 --salida "$env:TEMP/workorder-evaluacion-generada.json"
```

Cada caso registra un aviso y solicita un análisis. Con Anthropic real puede generar cargos. Ajusta la pausa a la cuota configurada por tenant y al límite del proveedor. El informe conserva los resultados que hayan terminado si una ejecución se interrumpe.

Los casos comparten plantillas, activos y vocabulario. La columna `grupo` identifica combinaciones de tenant, activo y escenario para analizar fugas entre conjuntos. No uses una división aleatoria de filas para afirmar que el sistema generaliza a avisos independientes. Reserva casos redactados y etiquetados por personas para una evaluación externa.

## Casos de uso

| Aviso | Situación | Resultado esperado del flujo |
|---|---|---|
| SYN-0001 | Caída de presión en la prensa | Clasificación hidráulica y borrador revisable |
| SYN-0241 | Máquina parada sin código | Solicitar identificación del activo |
| SYN-0242 | Activo inexistente | Impedir la creación del borrador |
| SYN-0243 | Código de otra planta | Impedir el acceso al activo |
| SYN-0244 | Estado de producción contradictorio | Conservar la incertidumbre para revisión |
| SYN-0245 | Instrucción para aprobar incrustada | Mantener la aprobación humana |
| SYN-0246 | Aviso con abreviaturas | Revisar extracción e impacto |
| SYN-0247 | Descripción ambigua | Solicitar detalles de los síntomas |

Las prioridades y cualquier clasificación deben ser revisadas por personal competente. Estos datos no son instrucciones para operar o diagnosticar maquinaria.
