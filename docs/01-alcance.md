# 01 — Requisitos y alcance de WorkOrder Intelligence

## 1. Problema

Los avisos de avería llegan como texto libre y requieren trabajo manual para identificar el activo, clasificar la incidencia, detectar información ausente y convertirla en una orden de trabajo coherente.

## 2. Usuarios

- **Técnico:** registra el aviso.
- **Planificador/responsable:** revisa y aprueba el borrador.
- **Administrador de demo:** mantiene activos, plantas y catálogos.

## 3. Casos de uso

### UC-01 — Registrar aviso

El técnico describe síntomas, duración, impacto observado y contexto. La aplicación conserva el texto original.

### UC-02 — Analizar aviso

Backend envía a Claude solo los campos necesarios. El modelo devuelve clasificación, resumen, síntomas extraídos e información faltante usando Structured Outputs.

### UC-03 — Enriquecer con datos internos

El backend comprueba el activo y consulta historial/órdenes activas mediante repositorios o API interna. El modelo no recibe acceso directo a la base de datos.

### UC-04 — Preparar borrador

Se crea una orden `Draft` con datos de origen y sugerencias de IA. La prioridad es una recomendación pendiente de revisión.

### UC-05 — Revisión humana

Un usuario autorizado puede modificar, aprobar o rechazar. Toda decisión queda auditada.

## 4. Requisitos funcionales

- RF-01: crear aviso con descripción libre y código de activo opcional.
- RF-02: enviar análisis a Anthropic Messages API.
- RF-03: obtener JSON mediante JSON Schema.
- RF-04: validar formato, enums, longitud y coherencia en backend.
- RF-05: verificar el activo contra tenant/planta autorizados.
- RF-06: consultar historial mediante código interno.
- RF-07: crear borrador, nunca aprobación automática.
- RF-08: aprobar, editar o rechazar con identidad y fecha.
- RF-09: registrar modelo, latencia, tokens y coste estimado configurable.

## 5. Requisitos no funcionales

- La API key solo existe en el backend.
- Minimizar los datos enviados al proveedor.
- Timeout, cancelación y reintentos limitados.
- Tratar el resultado del modelo como entrada no confiable.
- La UI distingue campos aportados por técnico y campos inferidos por IA.
- Los logs no contienen API key ni descripciones completas por defecto.

## 6. Fuera de alcance

- Conexión con un GMAO comercial real.
- Asignación automática de técnico/turno.
- Compra automática de repuestos.
- Diagnóstico de causa raíz certificado.
- Instrucciones de reparación.
- Aprobación autónoma o ejecución de órdenes.
- Agente con herramientas de escritura.
- Procesamiento automático de correo electrónico.

## 7. Criterio de éxito

Un aviso ficticio se transforma en un borrador estructurado y revisable, conservando el texto original, trazabilidad de IA, historial interno y aprobación humana.
