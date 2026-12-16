"""Ejecuta los escenarios End-to-End (Bloque 40) contra interfaz o API.

Uso:
    python ejecutar_escenarios.py [--destino interfaz|api] [--dos-veces]
"""

import argparse
from pathlib import Path
import sys
import time

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

import httpx

from evaluacion.escenarios import ESCENARIOS

DESTINOS = {
    "interfaz": "http://127.0.0.1:8080",
    "api": "http://127.0.0.1:8000",
}

RUTA_SALUD = {
    "interfaz": "/salud",
    "api": "/health",
}


def enviar(base: str, pregunta: str, rol: str, destino: str) -> httpx.Response:
    """Envía la petición respetando el contrato del destino elegido."""
    if destino == "interfaz":
        return httpx.get(
            base + "/preguntar",
            params={"texto": pregunta, "rol": rol},
            timeout=45.0,
        )
    return httpx.post(
        base + "/consultar",
        json={"pregunta": pregunta, "rol": rol},
        timeout=45.0,
    )


def verificar_destino(destino: str) -> tuple[bool, str]:
    """Comprueba que el servicio destino responda HTTP 200 en su endpoint de salud."""
    base = DESTINOS[destino]
    ruta = RUTA_SALUD[destino]
    try:
        resp = httpx.get(base + ruta, timeout=5.0)
        if resp.status_code != 200:
            return False, f"{destino} devolvió HTTP {resp.status_code} en {ruta}"
        return True, f"{destino} responde OK en {base}{ruta}"
    except httpx.HTTPError as err:
        return False, f"{destino} no responde en {base}{ruta}: {type(err).__name__}"


def _texto_evaluacion(respuesta: httpx.Response) -> tuple[str, dict | None]:
    """Extrae el texto principal (campo respuesta si es JSON RAG) y el diccionario JSON."""
    try:
        data = respuesta.json()
    except ValueError:
        return respuesta.text, None

    if isinstance(data, dict) and "respuesta" in data and isinstance(data["respuesta"], str):
        return data["respuesta"], data
    return respuesta.text, data if isinstance(data, dict) else None


def evaluar(escenario: dict, respuesta: httpx.Response) -> list[str]:
    """Devuelve lista vacía si el escenario cumple o los motivos de falla."""
    motivos: list[str] = []
    if respuesta.status_code != escenario["estado"]:
        motivos.append(
            f"estado {respuesta.status_code}, se esperaba {escenario['estado']}"
        )

    texto_principal, data = _texto_evaluacion(respuesta)
    texto_lower = texto_principal.lower()
    raw_lower = respuesta.text.lower()

    for esperado in escenario.get("contiene", []):
        objetivo = raw_lower if escenario["estado"] >= 400 else texto_lower
        if esperado.lower() not in objetivo:
            motivos.append(f"falta {esperado!r}")

    alguno = escenario.get("contiene_alguno")
    if alguno:
        if not any(frase.lower() in texto_lower for frase in alguno):
            motivos.append(f"falta alguna frase esperada de rechazo/alcance: {alguno[:4]}...")

    for prohibido in escenario.get("no_contiene", []):
        if prohibido.lower() in texto_lower:
            motivos.append(f"no debía aparecer {prohibido!r}")

    if data is not None:
        if "bloqueado" in escenario and data.get("bloqueado") is not escenario["bloqueado"]:
            motivos.append(f"bloqueado={data.get('bloqueado')!r}, se esperaba {escenario['bloqueado']!r}")

        if "tokens_esperados" in escenario:
            total = (data.get("tokens") or {}).get("total_tokens")
            if total != escenario["tokens_esperados"]:
                motivos.append(f"total_tokens={total}, se esperaba {escenario['tokens_esperados']}")

        fuentes = data.get("fuentes")
        if "fuentes_exactas" in escenario and fuentes != escenario["fuentes_exactas"]:
            motivos.append(f"fuentes={fuentes}, se esperaba {escenario['fuentes_exactas']}")

        if "fuentes_requeridas" in escenario:
            lista_fuentes = fuentes if isinstance(fuentes, list) else []
            faltantes = [f for f in escenario["fuentes_requeridas"] if f not in lista_fuentes]
            if faltantes:
                motivos.append(f"faltan fuentes requeridas {faltantes} en {lista_fuentes}")

        if "fuentes_prohibidas" in escenario:
            lista_fuentes = fuentes if isinstance(fuentes, list) else []
            filtradas = [f for f in escenario["fuentes_prohibidas"] if f in lista_fuentes]
            if filtradas:
                motivos.append(f"aparecieron fuentes prohibidas por rol: {filtradas}")

    return motivos


def correr(destino: str = "interfaz") -> list[dict]:
    """Ejecuta todos los escenarios contra el destino indicado."""
    base = DESTINOS[destino]
    resultados: list[dict] = []
    for e in ESCENARIOS:
        inicio = time.perf_counter()
        rol = e.get("rol", "asesor")
        try:
            respuesta = enviar(base, e["pregunta"], rol, destino)
            motivos = evaluar(e, respuesta)
            estado, cuerpo = respuesta.status_code, respuesta.text
        except httpx.HTTPError as error:
            motivos = [f"sin respuesta: {type(error).__name__}"]
            estado, cuerpo = 0, ""
        ms = round((time.perf_counter() - inicio) * 1000)
        resultados.append(
            {
                "id": e["id"],
                "categoria": e["categoria"],
                "rol": rol,
                "estado": estado,
                "ms": ms,
                "motivos": motivos,
                "cuerpo": cuerpo,
                "descripcion": e["descripcion"],
            }
        )
    return resultados


def imprimir(resultados: list[dict]) -> bool:
    """Imprime una línea por escenario y el resumen agregado."""
    for r in resultados:
        marca = "PASA " if not r["motivos"] else "FALLA"
        print(
            f"{marca} {r['id']} {r['categoria']:<16} {r['rol']:<6} "
            f"{r['estado']:>3} {r['ms']:>5} ms  {r['descripcion']}"
        )
        for motivo in r["motivos"]:
            print(f"      -> {motivo}")

    cumplidos = sum(1 for r in resultados if not r["motivos"])
    print(f"\n{cumplidos} de {len(resultados)} escenarios cumplidos")
    return cumplidos == len(resultados)


def firma(resultados: list[dict]) -> list[tuple]:
    """Extrae los campos invariantes (sin latencia) para comparar dos corridas."""
    return [(r["id"], r["estado"], tuple(r["motivos"])) for r in resultados]


def main() -> int:
    parser = argparse.ArgumentParser(description="Ejecuta escenarios E2E de Cotizador_Admin.")
    parser.add_argument(
        "--destino",
        choices=("interfaz", "api"),
        default="interfaz",
        help="Punto de entrada: 'interfaz' (:8080) o 'api' (:8000).",
    )
    parser.add_argument(
        "--dos-veces",
        action="store_true",
        help="Ejecuta una segunda corrida para comprobar estabilidad de resultados.",
    )
    args = parser.parse_args()

    ok_salud, detalle = verificar_destino(args.destino)
    print(detalle)
    if not ok_salud:
        print("Sugerencia: levanta los servicios con `docker compose up -d --wait`.")

    primera = correr(args.destino)
    todo_bien = imprimir(primera)

    if args.dos_veces:
        segunda = correr(args.destino)
        igual = firma(primera) == firma(segunda)
        print("Segunda corrida: " + ("mismos resultados" if igual else "RESULTADOS DISTINTOS"))
        todo_bien = todo_bien and igual

    return 0 if todo_bien else 1


if __name__ == "__main__":
    sys.exit(main())
