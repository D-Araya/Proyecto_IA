"""Sigue el README de gate_3 al pie de la letra sobre un clon limpio (Bloque 44).

Uso:
    python auditoria/probar_en_frio.py

Se ejecuta desde ``gate_3/`` o desde la raíz del repositorio, con todo
guardado en git: solo lo que está en un commit llega al clon.
"""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.request

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from auditoria.verificar_readme import cuerpo_de

WINDOWS = os.name == "nt"
PUERTO = 8000
PREGUNTA = "Como se calcula el margen de una cotizacion?"


def lineas_de_codigo(texto: str, clave: str, contiene: str | None = None) -> list[str]:
    """Lineas del primer bloque de codigo en la seccion ``clave`` que coincida."""
    cuerpo = cuerpo_de(texto, clave)
    for bloque in cuerpo.split("```")[1::2]:
        lineas = [l.strip() for l in bloque.splitlines()[1:]]
        lineas = [l for l in lineas if l and not l.startswith("#")]
        if contiene is None or any(contiene in l for l in lineas):
            return lineas
    return []


def ejecutar(orden: str, carpeta: Path, entorno: dict[str, str]) -> tuple[int, str]:
    """Ejecuta un comando shell en ``carpeta`` con salida UTF-8."""
    r = subprocess.run(
        orden,
        shell=True,
        cwd=carpeta,
        env=entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    texto = r.stdout + r.stderr
    salida = [l for l in texto.splitlines() if l.strip()]
    return r.returncode, (salida[-1][:110] if salida else "")


def carpeta_scripts(venv: Path) -> Path:
    """Donde el entorno virtual deja pip, pytest y uvicorn."""
    return venv / ("Scripts" if WINDOWS else "bin")


def detener(proceso: subprocess.Popen) -> None:
    """Cierra el servicio y todo lo que arranco para dejarlo en marcha."""
    if WINDOWS:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
            capture_output=True,
        )
    else:
        proceso.terminate()
    proceso.wait()


def puerto_libre() -> bool:
    """Comprueba que el puerto local del servicio no este ocupado."""
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PUERTO)) != 0


def pedir(ruta: str, cuerpo: dict | None = None) -> dict:
    """Envia una peticion HTTP JSON al servicio local en ``PUERTO``."""
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}{ruta}",
        data=datos,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=15) as r:
        return json.load(r)


def esperar_salud() -> dict | None:
    """Espera hasta 20 segundos a que ``GET /health`` responda."""
    for _ in range(40):
        try:
            return pedir("/health")
        except OSError:
            time.sleep(0.5)
    return None


def paso(resultados: list, id_: str, nombre: str, ok: bool, evidencia: str) -> bool:
    """Registra e imprime el resultado de un paso de la prueba en frio."""
    resultados.append((id_, nombre, ok, evidencia))
    marca = "PASA " if ok else "FALLA"
    linea = f"{marca} {id_} {nombre} -> {evidencia}"
    print(textwrap.fill(linea, 70, subsequent_indent="      "))
    return ok


def _raiz_git() -> Path:
    r = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=RAIZ_GATE_3,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.returncode == 0 and r.stdout.strip():
        return Path(r.stdout.strip())
    return RAIZ_GATE_3


def recorrido(resultados: list) -> None:
    """Ejecuta los 5 pasos de la prueba en frio sobre un clon limpio."""
    origen = _raiz_git()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        clon = Path(tmp) / "proyecto"
        r = subprocess.run(
            ["git", "clone", "--quiet", str(origen), str(clon)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if r.returncode != 0:
            paso(
                resultados,
                "FRIO-1",
                "clon limpio",
                False,
                (r.stderr or r.stdout or f"git clone termino con {r.returncode}").strip().splitlines()[-1],
            )
            return

        proyecto = clon / "gate_3" if (clon / "gate_3" / "README.md").exists() else clon
        archivos = subprocess.run(
            ["git", "ls-files"],
            cwd=proyecto,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout.split()

        if not paso(
            resultados,
            "FRIO-1",
            "clon limpio",
            bool(archivos),
            f"{len(archivos)} archivos llegan desde git",
        ):
            return

        texto = (proyecto / "README.md").read_text(encoding="utf-8")
        entorno = dict(os.environ)
        scripts = carpeta_scripts(proyecto / ".venv")
        entorno["PATH"] = f"{scripts}{os.pathsep}" + entorno["PATH"]
        entorno.pop("PYTHONPATH", None)
        entorno.pop("VIRTUAL_ENV", None)
        entorno["PYTHONUTF8"] = "1"
        entorno["RAG_SIMULADO"] = "true"

        pasos_inst = [
            l
            for l in lineas_de_codigo(texto, "instalacion")
            if not l.startswith(("source", ".venv\\"))
        ]
        if not pasos_inst:
            paso(
                resultados,
                "FRIO-2",
                "instalacion",
                False,
                "el README no trae comandos de instalacion",
            )
            return

        for orden in pasos_inst:
            codigo, ultima = ejecutar(orden, proyecto, entorno)
            if codigo != 0:
                paso(
                    resultados,
                    "FRIO-2",
                    "instalacion",
                    False,
                    f"{orden!r} termina con {codigo}: {ultima}",
                )
                return

        paso(
            resultados,
            "FRIO-2",
            "instalacion",
            True,
            f"{len(pasos_inst)} comandos del README terminaron bien",
        )

        codigo, ultima = ejecutar("python -m pytest -q", proyecto, entorno)
        if not paso(resultados, "FRIO-3", "pruebas", codigo == 0, ultima):
            return

        arranque = lineas_de_codigo(texto, "arrancar", "uvicorn")
        if not arranque:
            paso(
                resultados,
                "FRIO-4",
                "arranque",
                False,
                "el README no dice como arrancar sin Docker",
            )
            return

        if not puerto_libre():
            paso(
                resultados,
                "FRIO-4",
                "arranque",
                False,
                f"el puerto {PUERTO} esta ocupado; detiene lo que lo usa",
            )
            return

        orden = arranque[0] if WINDOWS else "exec " + arranque[0]
        servidor = subprocess.Popen(
            orden,
            shell=True,
            cwd=proyecto,
            env=entorno,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            salud = esperar_salud()
            paso(
                resultados,
                "FRIO-4",
                "arranque",
                salud is not None and salud.get("status") == "ok",
                f"/health responde {salud}" if salud else "el servicio no respondio en 20 segundos",
            )
            if salud:
                resp = pedir("/consultar", {"pregunta": PREGUNTA, "rol": "asesor"})
                fuentes = resp.get("fuentes", [])
                ok = bool(fuentes) and all(f.endswith(".md") for f in fuentes) and not resp.get("bloqueado", True)
                paso(resultados, "FRIO-5", "consulta", ok, f"fuentes: {fuentes}")
        finally:
            detener(servidor)


def main() -> int:
    resultados: list = []
    recorrido(resultados)
    cumplidas = sum(int(ok) for _, _, ok, _ in resultados)
    print(f"\n{cumplidas} de {len(resultados)} pasos cumplidos")
    return 0 if all(ok for _, _, ok, _ in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
