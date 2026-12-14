---
documento_id: revisiones-y-ajustes
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations/lifecycle.routes.ts#L512 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Revisiones y ajustes de una cotización

## Elegir entre una revisión y una cotización independiente

Si necesitas modificar una oferta ya emitida de la que eres titular, abre **Ver historial de revisiones** y localiza la versión vigente. Pulsa **Revisión** (el botón muestra «Crear nueva revisión» al pasar el puntero) para conservar la relación con la oferta original. Por ejemplo, si partes de R1 y creas R2, R2 lleva el mismo folio raíz, pasa a **Borrador** y se convierte en la revisión vigente. Comprueba otra vez las partidas y el margen de R2. Una excepción aprobada en R1 no autoriza el envío de R2.

Si necesitas una oferta independiente que reutilice partidas, elige **Duplicar como nueva cotización**. La copia comienza en borrador con su propio folio e historial. Conserva el folio original para dar seguimiento al negocio anterior.

## Atender los cambios que solicita el cliente

Cuando el cliente solicita un ajuste sobre una oferta vigente desde su enlace público, el Cotizador registra su mensaje en el historial y la deja en **Cambios solicitados** (`CHANGES_REQUESTED`). Lee el comentario antes de preparar la nueva revisión. Por ejemplo, si el cliente pide dos unidades en lugar de una, revisa la cantidad, el precio y el margen del nuevo borrador antes de emitirlo. El pedido del cliente por sí solo no cambia la cantidad cotizada.

Si la revisión ya fue reemplazada, el cliente debe usar la versión vigente. Las cotizaciones aceptadas, rechazadas o vencidas no admiten solicitudes de ajuste. Si hay cambios pendientes, emite la nueva revisión antes de registrar la aceptación.
