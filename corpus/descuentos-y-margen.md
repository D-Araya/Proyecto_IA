---
documento_id: descuentos-y-margen
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/shared-kernel/pricing/computeTotals.ts#L67 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Descuentos y margen de una cotización propia

## Cómo se combinan el descuento de línea y el global

En una cotización propia editable, el Cotizador redondea el precio base hacia arriba al peso. Aplica el descuento de línea a ese precio y vuelve a redondear hacia arriba el precio unitario resultante. Multiplica ese importe por la cantidad y suma los subtotales de las partidas. Sobre esa suma aplica el descuento global. Revisa el neto resultante antes del IVA.

Por ejemplo, en una oferta ficticia de una sola unidad a $10.000, un descuento de línea del 10 % deja la partida en $9.000. Si añades un descuento global del 10 %, el neto queda en $8.100. Para comprobar el efecto en tu propuesta, revisa ambos campos y el subtotal guardado.

## Cómo se calcula el margen

Para una venta neta positiva, el margen de la cotización es la diferencia entre la venta neta después de descuentos y el costo de las partidas, dividida por esa venta neta y multiplicada por cien. La pantalla muestra dos decimales. El Cotizador compara el valor sin redondear con el piso duro y el mínimo vigentes. Si el porcentaje visible parece coincidir con un umbral, sigue el resultado de validación de esa revisión.

## Qué hacer bajo el piso duro

Si el Cotizador indica que el margen de tu revisión está bajo el piso duro, el envío y la solicitud de excepción quedan bloqueados. Ajusta el precio o los descuentos y vuelve a consultar la validación.

## Qué hacer entre el piso y el mínimo

Si el margen alcanza el piso duro pero queda bajo el mínimo, puedes ajustar tu oferta o solicitar una excepción con motivo para esa revisión. El Cotizador usa el margen sin redondear aunque la pantalla muestre el mismo porcentaje que el mínimo. Cuando el margen alcanza el mínimo, comprueba los demás requisitos del envío.
