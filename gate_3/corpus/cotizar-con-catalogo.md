---
documento_id: cotizar-con-catalogo
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations.routes.ts#L433 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Cotizar con catálogo

## Seleccionar el ítem y su unidad

En una cotización propia editable, abre **Agregar Ítem del Catálogo**. Busca un producto por nombre o SKU, o un servicio por nombre o código. Antes de añadirlo, comprueba su descripción y unidad. Por ejemplo, si el servicio ficticio «Inspección» se ofrece por hora, introduce la cantidad de horas solicitadas. El Cotizador valida la cantidad según la unidad del ítem y toma el nombre, la unidad y el costo de su ficha.

Si utilizas una plantilla para cargar partidas, revisa que los ítems y cantidades correspondan a esta oferta. Como asesor, cada partida debe corresponder a un ítem de catálogo. Si falta el producto o servicio adecuado, solicita a Administración que revise el catálogo.

## Precio de lista y precio cotizado

El precio de lista es una referencia para preparar la partida. En el editor puedes trabajar con el precio unitario o con el margen. Comprueba el precio calculado y el descuento de línea antes de guardar. El importe de la oferta también depende de la cantidad y del descuento global que hayas aplicado.

Por ejemplo, si el catálogo muestra un precio de lista de $20.000 y cotizas dos unidades a ese precio con un descuento de línea del 10 %, el subtotal de esa partida es $36.000 antes de cualquier descuento global e impuestos. Para responder cuánto cuesta un ítem hoy, consulta su ficha. Para saber cuánto se ofreció a un cliente, revisa la partida guardada en su cotización.
