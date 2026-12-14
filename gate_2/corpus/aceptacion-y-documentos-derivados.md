---
documento_id: aceptacion-y-documentos-derivados
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations/lifecycle.routes.ts#L636 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Aceptación y documentos derivados

## Respaldo

Si recibes la conformidad del cliente fuera del enlace público, abre **Aceptación OC** en tu cotización. Registra el número de orden de compra o la referencia y añade un comentario que identifique el respaldo. Por ejemplo, usa la referencia ficticia «OC-DEMO-24» y el comentario «El cliente confirmó por correo la revisión R2». El Cotizador registra la referencia, el comentario, la fecha y quién realizó la aceptación.

Comprueba que sea la revisión vigente, emitida, dentro de plazo y con partidas. La aceptación exige cumplir el piso duro y tener una excepción aprobada si el margen queda bajo el mínimo. Si hay cambios solicitados, emite primero la nueva revisión. Si el cliente acepta directamente por el enlace vigente, confirma las condiciones e indica su nombre y cargo.

## Qué consultar después de la aceptación

Al aceptar la revisión por enlace o registrar su aceptación con OC, el Cotizador marca la cotización como **Aceptada** (`ACCEPTED`) e intenta generar el documento de cobro y la orden operativa. Si el proceso se interrumpe, puede faltar uno o ambos. Comprueba el folio y la revisión en el historial y busca por separado el cobro y la orden vinculados a esa misma cotización. Si falta alguno, indica a Administración qué revisión comprobaste y qué documento aparece para que revise la generación antes de repetir la aceptación o emitir otro documento.

La aceptación acredita la conformidad con la oferta. Para saber cuánto se ha pagado, consulta los abonos y el saldo del documento de cobro. Para saber qué trabajo se ha realizado, consulta el avance y los hitos de la orden.
