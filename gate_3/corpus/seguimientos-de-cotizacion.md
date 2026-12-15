---
documento_id: seguimientos-de-cotizacion
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations/lifecycle.routes.ts#L245 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Seguimientos de cotización

## Programar la próxima acción

En una cotización propia, usa **Programar próxima acción** para guardar la fecha y la nota de un compromiso, por ejemplo una llamada para revisar una propuesta. Al guardar, la tarea queda programada para tu seguimiento.

## Enviar un recordatorio

Pulsa **Recordatorio** para enviar un aviso sobre la cotización. Antes de pulsarlo, revisa la nota de seguimiento: puede llegar al cliente. Por ejemplo, «Confirmar la fecha de visita» le indica qué debe confirmar. Consulta el estado del aviso en **Bandeja de Salida (Outbox)**. Si necesitas confirmar la visita, comprueba la respuesta del cliente.

## Revisar y completar un compromiso

La vista de seguimiento muestra las próximas acciones de tus cotizaciones programadas para hoy y las atrasadas. Si esperabas encontrar una tarea, comprueba la fecha y el estado de la oferta. Una tarea futura aún no corresponde a esa vista, y las cotizaciones aceptadas o rechazadas quedan fuera de la lista de pendientes.

Si cambia el día acordado, reprograma la acción con la nueva fecha y actualiza la nota. Una vez realizada la llamada o consulta, pulsa **Realizado** y después **Confirmar Realizado**. El Cotizador quita la fecha pendiente y registra la realización en el historial. El estado comercial de la cotización se conserva.
