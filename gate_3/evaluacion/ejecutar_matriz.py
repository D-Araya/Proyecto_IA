"""Ejecuta una Matriz de Pruebas y deja el resultado en un registro (Bloque 42).

Uso:
    python ejecutar_matriz.py [--matriz matriz_pruebas]
                              [--url http://127.0.0.1:8000]
                              [--escribir]

Sin --url, usa la aplicacion en memoria con RAG_SIMULADO=true: no necesita servicio ni red.
"""

from datetime import date
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

CLASIFICACIONES = ("defecto", "expectativa", "limitacion", "entorno")


def cargar(nombre: str = "evaluacion.matriz_pruebas"):
    """Importa el modulo que define MATRIZ."""
    modulo = nombre
    if "." not in modulo:
        try:
            importlib.import_module(modulo)
        except ModuleNotFoundError:
            modulo = f"evaluacion.{modulo}"
    if modulo in sys.modules:
        return importlib.reload(sys.modules[modulo]).MATRIZ
    return importlib.import_module(modulo).MATRIZ


def registro_de(nombre: str) -> Path:
    """Devuelve la ruta del registro Markdown dentro de gate_3/docs/."""
    return RAIZ_GATE_3 / "docs" / f"{nombre.split('.')[-1]}.md"


def abrir_cliente(url: str | None = None):
    """Devuelve un cliente con .request(), en memoria o por red."""
    if url:
        import httpx

        return httpx.Client(base_url=url, timeout=10)

    os.environ["RAG_SIMULADO"] = "true"
    from fastapi.testclient import TestClient
    from api.main import app

    return TestClient(app)


def motivos_de_falla(esperado: dict, respuesta) -> list[str]:
    """Devuelve por que no se cumple lo esperado (vacia: cumple)."""
    motivos = []
    if respuesta.status_code != esperado["estado"]:
        motivos.append(
            f"estado {respuesta.status_code}, "
            f"se esperaba {esperado['estado']}"
        )
    for texto in esperado.get("contiene", []):
        if texto not in respuesta.text:
            motivos.append(f"falta {texto!r}")
    for texto in esperado.get("no_contiene", []):
        if texto in respuesta.text:
            motivos.append(f"no debia aparecer {texto!r}")
    if "fuentes" in esperado:
        try:
            fuentes = respuesta.json().get("fuentes")
        except ValueError:
            fuentes = None
        if fuentes != esperado["fuentes"]:
            motivos.append(
                f"fuentes {fuentes}, "
                f"se esperaba {esperado['fuentes']}"
            )
    return motivos


def ejecutar(cliente, matriz: list[dict]) -> list[dict]:
    """Ejecuta cada escenario y devuelve su resultado."""
    resultados = []
    for e in matriz:
        p = e["peticion"]
        inicio = time.perf_counter()
        try:
            r = cliente.request(
                p["metodo"], p["ruta"], json=p.get("json")
            )
            motivos = motivos_de_falla(e["esperado"], r)
            estado = r.status_code
        except Exception as error:  # fallo el entorno, no el servicio
            motivos = [f"sin respuesta: {type(error).__name__}"]
            estado = 0
        ms = round((time.perf_counter() - inicio) * 1000)
        resultados.append(
            {
                "id": e["id"],
                "tipo": e["tipo"],
                "estado": estado,
                "ms": ms,
                "resultado": "PASA" if not motivos else "FALLA",
                "motivos": motivos,
                "hallazgo": e.get("hallazgo"),
            }
        )
    return resultados


def huella(matriz: list[dict]) -> str:
    """Identifica la matriz: cambia si cambia cualquier escenario."""
    texto = json.dumps(matriz, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def resumen(resultados: list[dict]) -> tuple[int, int]:
    """Devuelve (cantidad_pasan, total)."""
    pasan = sum(1 for r in resultados if r["resultado"] == "PASA")
    return pasan, len(resultados)


def imprimir(resultados: list[dict]) -> None:
    """Imprime en consola el resumen por escenario y los motivos de falla."""
    for r in resultados:
        print(
            f"{r['resultado']:5} {r['id']} {r['tipo']:8} "
            f"{r['estado']:3} {r['ms']:4} ms"
        )
        for motivo in r["motivos"]:
            print(f"      -> {motivo}")
    pasan, total = resumen(resultados)
    print(f"\nEscenarios: {pasan} de {total} cumplidos")


def describir_peticion(p: dict) -> str:
    """Resume metodo, ruta y cuerpo JSON para la tabla Markdown."""
    cuerpo = ""
    if "json" in p:
        cuerpo = " " + json.dumps(p["json"], ensure_ascii=False)
    texto = f"{p['metodo']} {p['ruta']}{cuerpo}"
    return texto if len(texto) <= 60 else texto[:57] + "..."


def describir_esperado(e: dict) -> str:
    """Resume el resultado esperado para la tabla Markdown."""
    partes = [str(e["estado"])]
    for texto in e.get("contiene", []):
        partes.append(f"contiene {texto!r}")
    for texto in e.get("no_contiene", []):
        partes.append(f"no_contiene {texto!r}")
    if "fuentes" in e:
        partes.append(f"fuentes {e['fuentes']}")
    return "; ".join(partes)


def escribir_registro(resultados: list[dict], matriz: list[dict], ruta: Path) -> None:
    """Escribe el registro Markdown con fecha, huella y tabla de escenarios."""
    pasan, total = resumen(resultados)
    por_id = {e["id"]: e for e in matriz}
    lineas = [
        "# Matriz de Pruebas",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Huella de la matriz: {huella(matriz)}",
        f"Escenarios: {pasan} de {total} cumplidos",
        "",
        "| ID | Tipo | Escenario | Peticion | Esperado | Cubre "
        "| Resultado | Hallazgo |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        e = por_id[r["id"]]
        h = r["hallazgo"]
        hallazgo = ""
        if h:
            hallazgo = f"{h['clasificacion']}: {h['decision']}"
        lineas.append(
            f"| {r['id']} | {r['tipo']} | {e['escenario']} "
            f"| `{describir_peticion(e['peticion'])}` "
            f"| {describir_esperado(e['esperado'])} "
            f"| {', '.join(e['cubre'])} "
            f"| {r['resultado']} | {hallazgo} |"
        )
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def valor(argumentos: list[str], opcion: str, por_omision: str | None = None) -> str | None:
    """Extrae el valor asociado a una opcion CLI o retorna por_omision."""
    if opcion in argumentos:
        return argumentos[argumentos.index(opcion) + 1]
    return por_omision


def main(argumentos: list[str]) -> int:
    """Punto de entrada CLI del ejecutor de Matriz de Pruebas."""
    nombre = valor(argumentos, "--matriz", "matriz_pruebas")
    matriz = cargar(nombre)
    cliente = abrir_cliente(valor(argumentos, "--url"))
    resultados = ejecutar(cliente, matriz)
    imprimir(resultados)
    if "--escribir" in argumentos:
        ruta = registro_de(nombre)
        escribir_registro(resultados, matriz, ruta)
        print(f"Registro escrito en {ruta}")
    pasan, total = resumen(resultados)
    return 0 if pasan == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
