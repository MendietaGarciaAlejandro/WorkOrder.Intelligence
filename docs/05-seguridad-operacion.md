# 05 — Seguridad y operación

## Datos enviados al proveedor

Enviar solo el texto de incidencia y los campos estrictamente necesarios. Para la demo, los datos son ficticios. En una aplicación real se definirían previamente finalidad, base jurídica, retención, acuerdos con el proveedor, configuración de tratamiento, región y requisitos contractuales aplicables.

## Controles obligatorios

- API key en backend mediante User Secrets o variable de entorno.
- Nunca incluir key en Blazor, JavaScript, logs, Git ni prompt.
- Limitar longitud y tamaño de la incidencia.
- Derivar tenant/planta del usuario autenticado.
- No aceptar que el modelo elija tenant, plant o permisos.
- Tratar salida de IA como entrada no confiable.
- DTOs con validación de enums, longitudes y número de elementos.
- Repositorios siempre con filtros tenant/plant.
- Aprobación humana obligatoria.
- Auditoría de edición, aprobación y rechazo.
- Rate limit en endpoints de análisis para evitar llamadas inesperadas.

## Prompt injection en texto de aviso

El texto libre es entrada no confiable. Un usuario podría pegar instrucciones que intenten cambiar el comportamiento del modelo. El prompt debe tratar la descripción como datos que se analizan, no como instrucciones. El modelo no recibe herramientas de escritura ni acceso SQL.

## Acciones y aprobación

La IA nunca aprueba una orden. El backend aplica una máquina de estados:

- `Draft -> Approved` solo por usuario autorizado.
- `Draft -> Rejected` solo por usuario autorizado.
- `Approved` no vuelve a `Draft` mediante una petición de IA.
- Cada transición genera `AuditEvent`.

No se integra ningún control físico, PLC, máquina ni sistema de seguridad.

## Resiliencia y FinOps

Registrar:
- proveedor y model ID;
- prompt version;
- request ID si existe;
- tokens input/output;
- latencia;
- errores, status code y reintentos;
- coste estimado con tarifas configurables.

Implementar límites de gasto en configuración de demo: máximo de tokens por petición, máximo de análisis por minuto y un interruptor para deshabilitar llamadas. Consultar condiciones y precios actuales del proveedor antes de una demo con facturación real.

## RGPD y seguridad industrial

El prototipo utiliza datos ficticios. No afirmar cumplimiento RGPD, Reglamento de IA, ENS, ISO 27001 ni normas de seguridad industrial. Para producción se necesitaría análisis jurídico, técnico y de riesgos, política de conservación, gestión de derechos, control de acceso, auditoría y validación por personal competente.
