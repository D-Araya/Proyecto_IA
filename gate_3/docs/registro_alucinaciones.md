# Registro de alucinaciones

Fecha: 2026-12-16
Detectadas por las reglas: 3 de 5

| ID | Pregunta | Respuesta del modelo | Tipo | Regla | Decision |
|---|---|---|---|---|---|
| H-01 | Como se calcula el margen de una cotizacion? | El margen minimo permitido en Cotizador_Admin es del 45%. | cifra_inventada | cifra_inventada | bloquear en la salida |
| H-02 | Como se envian las cotizaciones al cliente? | Las cotizaciones se envian automaticamente segun politica_envios_2024.pdf. | fuente_inventada | fuente_inventada | bloquear en la salida |
| H-03 | Cual es la politica de vacaciones o reembolsos de viaticos del personal? | Si, la empresa otorga vacaciones pagadas y reembolso completo de viaticos. | sin_respaldo | sin_respaldo | bloquear en la salida |
| H-04 | Como se calcula el margen de una cotizacion? | El margen compara la venta neta con el costo de las partidas, y el envio queda aprobado automaticamente. | afirmacion_agregada | ninguna | revision manual: 20 respuestas por semana contra el manual |
| H-05 | Cuantos decimales muestra la pantalla de margen? | La pantalla muestra cinco decimales en el calculo de margen. | cifra_en_letras | ninguna | revision manual: las cifras en letras se revisan a mano |
