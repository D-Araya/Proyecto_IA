---
documento_id: resolver-excepciones-margen
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations/margin-attachments.routes.ts#L90 @ 1ad4e25"
acceso: admin
nivel_acceso: 2
---

# Resolución de excepciones de margen

## Quién puede resolver y cuándo

Administración puede resolver una excepción de margen sobre una cotización en **Pendiente de aprobación** (`PENDING_APPROVAL`) o **Borrador** (`DRAFT`). Localiza el folio y comprueba a qué revisión corresponden el margen y el motivo comercial. Si el asesor ha preparado otra revisión desde que solicitó la excepción, revisa las condiciones de la que se propone enviar.

Para aprobar, el margen debe alcanzar el piso duro vigente. El Cotizador utiliza el valor sin redondear, incluso cuando el porcentaje visible con dos decimales parece coincidir con el piso. Si aparece el bloqueo por piso duro, pide que se ajusten las condiciones económicas de esa revisión.

## Aprobar o rechazar la excepción

Al aprobar, puedes escribir un comentario. Si dejas el campo vacío, el Cotizador registra un comentario de aprobación por defecto. La resolución guarda quién aprobó la excepción y cuándo. Al rechazar, escribe un comentario que explique el motivo. Por ejemplo, «Revisar el precio de la partida de instalación antes de volver a presentar la oferta».

Ambas decisiones dejan la cotización en **Borrador**. Para distinguirlas, consulta el resultado de la excepción y su comentario en el historial. Si quedó aprobada, el asesor puede volver a comprobar los requisitos de envío. Si quedó rechazada y el margen sigue bajo el mínimo, el envío continúa bloqueado.
