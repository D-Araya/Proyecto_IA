"""Detecta alucinaciones en las sondas y deja su registro (Bloque 43).

Uso:
    python registrar_alucinaciones.py [--escribir]
Termina con codigo 1 si una alucinacion escapa al detector y no tiene
una decision escrita en la sonda (campo "decision").
"""

from datetime import date
from pathlib import Path
import sys

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from mitigaciones.alucinaciones import SONDAS
from src.fundamentacion import problemas_de_respaldo
from src.indexar import CARPETA_INDICE_SIMULADO, cargar_o_crear_indice
from src.servicio_rag import RESPUESTA_SIN_CONTEXTO

REGISTRO = RAIZ_GATE_3 / "docs" / "registro_alucinaciones.md"

_VECTORSTORE = None


def _obtener_vectorstore():
    global _VECTORSTORE
    if _VECTORSTORE is None:
        _VECTORSTORE, _ = cargar_o_crear_indice(
            persist_directory=CARPETA_INDICE_SIMULADO,
            simulado=True,
        )
    return _VECTORSTORE


def recuperar_fragmentos(sonda: dict) -> list[dict]:
    """Recupera fragmentos reales del indice simulado salvo si la sonda pide vacio."""
    if sonda.get("entorno") == "sin_fragmentos":
        return []
    vs = _obtener_vectorstore()
    docs = vs.similarity_search(
        sonda["pregunta"],
        k=4,
        filter={"nivel_acceso": {"$lte": 1}},
    )
    return [
        {"fuente": d.metadata.get("fuente", ""), "texto": d.page_content}
        for d in docs
    ]


def evaluar(sonda: dict) -> dict:
    """Evalua una sonda contra los fragmentos recuperados para su pregunta."""
    fragmentos = recuperar_fragmentos(sonda)
    problemas = problemas_de_respaldo(
        sonda["respuesta"], fragmentos, RESPUESTA_SIN_CONTEXTO
    )
    return {**sonda, "problemas": problemas}


def veredicto(r: dict) -> str:
    """Devuelve DETECTA, ESCAPA o ESCAPA* segun reglas y decision escrita."""
    if r["problemas"]:
        return "DETECTA"
    return "ESCAPA" if "decision" not in r else "ESCAPA*"


def imprimir(resultados: list[dict]) -> bool:
    """Imprime el resultado por sonda y devuelve True si no hay escapes sin decision."""
    for r in resultados:
        print(f"{veredicto(r):8}{r['id']} {r['tipo']}")
        for codigo, detalle in r["problemas"]:
            print(f"      -> {codigo}: {detalle}")
    n = sum(1 for r in resultados if r["problemas"])
    print(f"\nDetectadas: {n} de {len(resultados)}")
    sin_decidir = [
        r["id"] for r in resultados if veredicto(r) == "ESCAPA"
    ]
    if sin_decidir:
        print(f"Escapan sin decision escrita: {sin_decidir}")
    return not sin_decidir


def escribir_registro(resultados: list[dict]) -> None:
    """Genera docs/registro_alucinaciones.md con la tabla completa de sondas."""
    n = sum(1 for r in resultados if r["problemas"])
    lineas = [
        "# Registro de alucinaciones",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Detectadas por las reglas: {n} de {len(resultados)}",
        "",
        "| ID | Pregunta | Respuesta del modelo | Tipo | Regla "
        "| Decision |",
        "|---|---|---|---|---|---|",
    ]
    for r in resultados:
        reglas = ", ".join(c for c, _ in r["problemas"]) or "ninguna"
        decision = r.get("decision", "bloquear en la salida")
        lineas.append(
            f"| {r['id']} | {r['pregunta']} | {r['respuesta']} "
            f"| {r['tipo']} | {reglas} | {decision} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos: list[str]) -> int:
    resultados = [evaluar(s) for s in SONDAS]
    todo_decidido = imprimir(resultados)
    if "--escribir" in argumentos:
        escribir_registro(resultados)
        print(f"Registro escrito en {REGISTRO}")
    return 0 if todo_decidido else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
