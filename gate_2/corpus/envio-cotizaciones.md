---
documento_id: envio-cotizaciones
tipo_documento: procedimiento
version: "1.0.0"
vigente_desde: "2026-12-12"
fuente: "src/server/routes/quotations/lifecycle.routes.ts#L62 @ 1ad4e25"
acceso: asesor
nivel_acceso: 1
---

# Envío de cotizaciones

Guía interna para revisar qué le falta a una cotización antes de enviarla al cliente. Si eres asesor, úsala para revisar tus propias cotizaciones. El Cotizador comprueba la titularidad y decide si la revisión puede enviarse.

## Revisión vigente y estado de la cotización

1. Abre el folio de la **revisión vigente**. Si esa versión fue reemplazada, recarga la vista y revisa la última versión a la que tienes acceso. El envío de una revisión superada se bloquea.
2. Comprueba que el estado sea **Borrador** (`DRAFT`). Si está **Pendiente de aprobación** (`PENDING_APPROVAL`), el envío queda bloqueado mientras siga en ese estado. Para una cotización ya emitida que necesita cambios, revisa si corresponde preparar una nueva revisión.
3. Si la pantalla informa que alguien editó la cotización o cambió su estado, recarga antes de seguir. Revisa los datos de la versión que quedó guardada.

Al crear una nueva revisión, el Cotizador la deja en borrador y reinicia su aprobación de margen. Si R1 tenía una excepción aprobada y trabajas en R2, verifica el margen y la aprobación **de R2**.

## Partidas y revisión antes del envío

La cotización debe tener **al menos una partida de producto o servicio guardada**. Si falta, agrégala y comprueba que se guardó. En **Vista Previa y Envío de la Cotización**, revisa destinatario, cantidades, precios, condiciones y plazo de validez. El asistente de cotización guarda el texto y las condiciones antes de pedir el envío. Si ese guardado falla, corrige el problema que muestra la aplicación antes de continuar.

## Piso duro, mínimo de margen y excepción

El **piso duro** es el mínimo que impide enviar o solicitar una excepción cuando la cotización queda por debajo. El **mínimo de margen** es el umbral a partir del cual el envío puede continuar sin una excepción de margen, si se cumplen los demás controles. Usa los valores vigentes y el resultado de validación del Cotizador para esa revisión.

| Resultado para la revisión consultada | Qué hacer |
| --- | --- |
| Margen por debajo del piso duro | Ajusta los términos económicos y vuelve a revisar el resultado calculado. El Cotizador bloquea el envío y la solicitud de excepción. |
| Margen igual o superior al piso duro, pero por debajo del mínimo | Comprueba si esa revisión tiene una excepción aprobada. Si falta y la revisión admite una solicitud, ingresa el motivo y envíala a aprobación. |
| Margen igual o superior al mínimo | La regla de margen no exige una excepción. Comprueba igualmente el estado de borrador, la revisión y las partidas antes de enviar. |

El bloqueo por estado se aplica incluso si la cotización tiene partidas o el margen que ves parece suficiente. El Cotizador compara el margen sin redondear y lo muestra con dos decimales. Si el valor que ves coincide con el umbral, revisa el mensaje de validación para saber si la cotización cumple.

## Cómo solicitar una excepción de margen

Si el margen alcanza el piso duro, queda por debajo del mínimo y el Cotizador informa que falta la excepción, ingresa un motivo comercial para la **revisión que intentas enviar**. Puedes registrar el motivo sobre tus cotizaciones en borrador, pendiente de aprobación o con cambios solicitados (`CHANGES_REQUESTED`). Guardar las partidas puede dejar la cotización pendiente por margen. Si el motivo ya está registrado y la solicitud sigue pendiente, consulta su estado. Para enviar después de un ajuste, comprueba que estás en la revisión vigente y que quedó en borrador.

La solicitud registrada deja la cotización pendiente de aprobación. Administración resuelve la excepción.

## Qué hacer cuando se resuelve la excepción

Al aprobar o rechazar la excepción, la cotización vuelve a **Borrador**. Revisa el resultado de margen de esa misma revisión.

- **Aprobada.** Comprueba que la aprobación corresponda a la revisión vigente y vuelve a verificar los requisitos antes de enviar.
- **Rechazada.** El Cotizador registra un comentario de rechazo. Si necesitas aclararlo, consulta con Administración. Ajusta las condiciones y revisa de nuevo el margen. Si sigue bajo el mínimo, el envío requiere una excepción aprobada.

## Confirmación de envío y entrega

Una vez que revises la vista previa y la cotización cumpla los controles, confirma **Enviar Cotización al Cliente** en el Cotizador. El flujo de envío marca la cotización como **Enviada** (`SENT`) y registra el aviso en la bandeja de salida. Si necesitas comprobar el despacho, revisa el estado del aviso correspondiente. La confirmación de recepción por parte del cliente requiere evidencia adicional.
