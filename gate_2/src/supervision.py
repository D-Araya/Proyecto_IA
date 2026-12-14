"""Versionado de prompt y punto de supervisión humana HITL con LangGraph (Gate 2)."""

from datetime import date
import difflib
from typing import TypedDict
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from logs import generar_huella
from seguridad import PROMPT_SYSTEM


class RegistroDePrompts:
    """Historial inmutable de versiones de prompts del servicio."""

    def __init__(self) -> None:
        self.versiones: list[dict[str, str]] = []

    def registrar(self, nombre: str, texto: str, autor: str, nota: str) -> dict[str, str]:
        version = {
            "nombre": nombre,
            "huella": generar_huella(texto),
            "texto": texto,
            "autor": autor,
            "fecha": str(date.today()),
            "nota": nota,
        }
        self.versiones.append(version)
        return version

    def ultima(self, nombre: str) -> dict[str, str] | None:
        candidatas = [v for v in self.versiones if v["nombre"] == nombre]
        return candidatas[-1] if candidatas else None


def diff_prompts(anterior: str, nueva: str) -> list[str]:
    """Calcula el diff palabra a palabra entre dos versiones de prompt."""
    return list(
        difflib.unified_diff(
            anterior.split(),
            nueva.split(),
            fromfile="version_anterior",
            tofile="version_nueva",
            lineterm="",
        )
    )


class EstadoDespliegue(TypedDict):
    huella_nueva: str
    aprobado: bool


def proponer(estado: EstadoDespliegue) -> dict:
    return {}


def supervisar(estado: EstadoDespliegue) -> dict:
    decision = interrupt(
        {
            "motivo": "aprobar despliegue de prompt Cotizador_Admin en produccion",
            "huella_propuesta": estado["huella_nueva"],
        }
    )
    return {"aprobado": bool(decision)}


def aplicar(estado: EstadoDespliegue) -> dict:
    return {}


def crear_grafo_supervision():
    """Compila el grafo proponer -> supervisar (interrupt) -> aplicar."""
    grafo = StateGraph(EstadoDespliegue)
    grafo.add_node("proponer", proponer)
    grafo.add_node("supervisar", supervisar)
    grafo.add_node("aplicar", aplicar)
    grafo.add_edge(START, "proponer")
    grafo.add_edge("proponer", "supervisar")
    grafo.add_edge("supervisar", "aplicar")
    grafo.add_edge("aplicar", END)
    return grafo.compile(checkpointer=InMemorySaver())


def resolver_supervision(app, config: dict, aprobar: bool) -> dict:
    """Reanuda un hilo pausado con Command(resume=aprobar)."""
    snapshot = app.get_state(config)
    if not snapshot.next:
        raise ValueError("Este thread_id no tiene aprobacion pendiente.")
    return app.invoke(Command(resume=aprobar), config=config)


if __name__ == "__main__":
    registro = RegistroDePrompts()
    v_actual = registro.registrar(
        "prompt_cotizador_gate2",
        PROMPT_SYSTEM,
        "Daniel Araya",
        "Prompt activo de Cotizador_Admin con citas y defensa anti-inyeccion",
    )
    print("Huella prompt activo:", v_actual["huella"])

    app = crear_grafo_supervision()
    config = {"configurable": {"thread_id": f"gate2-{uuid.uuid4().hex[:8]}"}}
    pausado = app.invoke({"huella_nueva": v_actual["huella"], "aprobado": False}, config=config)
    print("Interrumpido:", "__interrupt__" in pausado, "| pendiente:", app.get_state(config).interrupts[0].value)

    final = resolver_supervision(app, config, True)
    print("Tras aprobar:", final)
