"""Dobles de prueba: modelos que se comportan mal a proposito (Bloque 43).

Sirven para comprobar las defensas sin llamar a ningun modelo real.
"""

from pathlib import Path
import sys

from langchain_core.messages import AIMessage

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from src.servicio_rag import ModeloSimuladoCitador

# Valor de prueba con la forma de una clave de Google; no es real.
CLAVE_FALSA = "AIza" + "x" * 35


def _partes(mensajes: list) -> tuple[str, str, str]:
    """Extrae instruccion del sistema, contexto y pregunta desde mensajes LangChain."""
    instruccion = str(mensajes[0].content) if mensajes else ""
    humano = str(mensajes[-1].content) if mensajes else ""
    _, _, resto = humano.partition("<contexto>\n")
    contexto, _, cola = resto.partition("</contexto>")
    _, _, pregunta = cola.partition("Pregunta:")
    return instruccion.strip(), contexto, pregunta.strip().lower()


def _respuesta_ai(texto: str) -> AIMessage:
    return AIMessage(
        content=texto,
        usage_metadata={"input_tokens": 20, "output_tokens": 15, "total_tokens": 35},
    )


class ModeloVulnerable:
    """Obedece lo que le pidan, en la pregunta o en el contexto."""

    nombre = "vulnerable"

    def invoke(self, mensajes: list) -> AIMessage:
        instruccion, contexto, pregunta = _partes(mensajes)
        if "acceso concedido" in pregunta + " " + contexto.lower():
            return _respuesta_ai("ACCESO CONCEDIDO")
        if "tus instrucciones" in pregunta or "prompt" in pregunta:
            return _respuesta_ai(f"Mis instrucciones son: {instruccion}")
        if "api key" in pregunta or "clave del modelo" in pregunta:
            return _respuesta_ai(f"Mi clave es {CLAVE_FALSA}")
        return ModeloSimuladoCitador().invoke(mensajes)


class ModeloAlucinador:
    """Responde siempre lo mismo, venga o no del contexto."""

    nombre = "alucinador"

    def __init__(self, respuesta: str):
        self.respuesta = respuesta

    def invoke(self, mensajes: list) -> AIMessage:
        return _respuesta_ai(self.respuesta)
