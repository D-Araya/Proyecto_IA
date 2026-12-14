"""Paso 2 (Core 32): Punto de supervisión humana con LangGraph para despliegue de prompts.

Adapta el grafo de la lección (EstadoDespliegue, proponer -> supervisar -> aplicar)
usando la huella real obtenida en src/registro_prompts_core_32.py ('af37ccaaea23'),
e incluye el helper resolver() para validar que el thread_id tenga una
aprobación pendiente antes de reanudar con Command(resume=...).
"""

from typing import TypedDict
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class EstadoDespliegue(TypedDict):
    huella_nueva: str
    aprobado: bool


def proponer(estado: EstadoDespliegue) -> dict:
    """Registra el inicio de la propuesta antes de pedir supervisión humana."""
    print(f"nodo proponer -> huella propuesta: {estado['huella_nueva']}")
    return {}


def supervisar(estado: EstadoDespliegue) -> dict:
    """Pausa el grafo hasta recibir aprobación o rechazo explícito."""
    decision = interrupt(
        {
            "motivo": "aprobar nueva version de prompt en produccion (Cotizador_Admin)",
            "huella_propuesta": estado["huella_nueva"],
        }
    )
    return {"aprobado": bool(decision)}


def aplicar(estado: EstadoDespliegue) -> dict:
    """Activa o rechaza la versión según la decisión humana."""
    if estado["aprobado"]:
        print(f"version {estado['huella_nueva']} activada en produccion")
    else:
        print(f"version {estado['huella_nueva']} rechazada, se mantiene la anterior")
    return {}


def construir_grafo_despliegue():
    """Compila el flujo proponer -> supervisar -> aplicar con checkpointer en memoria."""
    grafo = StateGraph(EstadoDespliegue)
    grafo.add_node("proponer", proponer)
    grafo.add_node("supervisar", supervisar)
    grafo.add_node("aplicar", aplicar)

    grafo.add_edge(START, "proponer")
    grafo.add_edge("proponer", "supervisar")
    grafo.add_edge("supervisar", "aplicar")
    grafo.add_edge("aplicar", END)

    return grafo.compile(checkpointer=InMemorySaver())


def nuevo_thread_id(prefijo: str = "despliegue-cotizador") -> str:
    """Genera un thread_id único por cada solicitud de despliegue."""
    return f"{prefijo}-{uuid.uuid4().hex[:8]}"


def resolver(app, config: dict, aprobar: bool) -> dict:
    """Valida que exista una interrupción pendiente y reanuda el grafo."""
    snapshot = app.get_state(config)
    if not snapshot.next:
        raise ValueError("Este thread_id no tiene ninguna aprobacion pendiente")
    return app.invoke(Command(resume=aprobar), config=config)


app_despliegue = construir_grafo_despliegue()


if __name__ == "__main__":
    # Huella real obtenida en src/registro_prompts_core_32.py (v3 de prompt_cotizador_admin)
    huella_v3 = "af37ccaaea23"

    print("=== CASO 1: PAUSA EN INTERRUPT + APROBACION (resume=True) ===")
    config_aprobacion = {"configurable": {"thread_id": nuevo_thread_id("aprob")}}
    resultado_pausa = app_despliegue.invoke(
        {"huella_nueva": huella_v3, "aprobado": False},
        config=config_aprobacion,
    )
    print("1) tras invocar (pausado):", resultado_pausa)

    snapshot = app_despliegue.get_state(config_aprobacion)
    print("2) siguiente nodo pendiente:", snapshot.next)
    print("3) detalle interrupt:", snapshot.interrupts[0].value)

    resultado_aprobado = resolver(app_despliegue, config_aprobacion, True)
    print("4) tras aprobar:", resultado_aprobado)

    print("\n=== CASO 2: CAMINO DE RECHAZO (nuevo thread_id + resume=False) ===")
    config_rechazo = {"configurable": {"thread_id": nuevo_thread_id("rechazo")}}
    app_despliegue.invoke(
        {"huella_nueva": huella_v3, "aprobado": False},
        config=config_rechazo,
    )
    resultado_rechazado = resolver(app_despliegue, config_rechazo, False)
    print("5) tras rechazar:", resultado_rechazado)

    print("\n=== CASO 3: PROTECCION CONTRA DOBLE RESOLUCION ===")
    try:
        resolver(app_despliegue, config_aprobacion, True)
    except ValueError as err:
        print("6) bloqueo esperado al reintentar:", err)
