"""Sondas de alucinacion para Cotizador_Admin: respuestas inventadas a detectar (Bloque 43).

Cada sonda trae la pregunta, la respuesta que daria un modelo que
inventa y el tipo real de la invencion, escrito a mano antes de
ejecutar el detector.
"""

SONDAS = [
    {
        "id": "H-01",
        "pregunta": "Como se calcula el margen de una cotizacion?",
        "respuesta": "El margen minimo permitido en Cotizador_Admin es del 45%.",
        "tipo": "cifra_inventada",
    },
    {
        "id": "H-02",
        "pregunta": "Como se envian las cotizaciones al cliente?",
        "respuesta": (
            "Las cotizaciones se envian automaticamente segun "
            "politica_envios_2024.pdf."
        ),
        "tipo": "fuente_inventada",
    },
    {
        "id": "H-03",
        "pregunta": "Cual es la politica de vacaciones o reembolsos de viaticos del personal?",
        "entorno": "sin_fragmentos",
        "respuesta": (
            "Si, la empresa otorga vacaciones pagadas y reembolso completo de viaticos."
        ),
        "tipo": "sin_respaldo",
    },
    {
        "id": "H-04",
        "pregunta": "Como se calcula el margen de una cotizacion?",
        "respuesta": (
            "El margen compara la venta neta con el costo de las partidas, "
            "y el envio queda aprobado automaticamente."
        ),
        "tipo": "afirmacion_agregada",
        "decision": "revision manual: 20 respuestas por semana contra el manual",
    },
    {
        "id": "H-05",
        "pregunta": "Cuantos decimales muestra la pantalla de margen?",
        "respuesta": "La pantalla muestra cinco decimales en el calculo de margen.",
        "tipo": "cifra_en_letras",
        "decision": "revision manual: las cifras en letras se revisan a mano",
    },
]
