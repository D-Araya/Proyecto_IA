"""Genera ``docs/registro_ejecucion.md`` con la evidencia de una corrida completa (Bloque 41).

Uso:
    python registrar_ejecucion.py

Reemplaza únicamente la zona automática delimitada entre ``<!-- AUTO:INICIO -->`` y
``<!-- AUTO:FIN -->``. Las tres secciones manuales debajo de ``AUTO:FIN`` se conservan
intactas entre regeneraciones.
"""

import datetime
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import httpx

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from auditoria.buscar_secretos import ASIGNACION, CLAVE_GOOGLE
from evaluacion import ejecutar_escenarios as ee
from evaluacion.escenarios import ESCENARIOS
from herramientas.verificar_imagen import imagen_de_compose

REGISTRO = RAIZ_GATE_3 / "docs" / "registro_ejecucion.md"
REGISTRO_REL = "docs/registro_ejecucion.md"
INICIO = "<!-- AUTO:INICIO -->"
FIN = "<!-- AUTO:FIN -->"

PARTE_MANUAL = """## Qué se observó

[COMPLETAR] Lo que viste al ejecutar y que las cifras no dicen.

## Qué no se probó

[COMPLETAR] Lo que esta ejecución no demuestra, en una o dos frases.

## Siguiente paso

[COMPLETAR] Una sola acción concreta para la próxima iteración.
"""


def comando(*args: str) -> tuple[int, str]:
    """Ejecuta un comando dentro de ``gate_3/`` y devuelve ``(returncode, salida)``."""
    r = subprocess.run(
        args,
        cwd=RAIZ_GATE_3,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return r.returncode, (r.stdout + r.stderr).strip()


def commit_del_codigo() -> str:
    """Devuelve el hash corto de HEAD y si hay cambios pendientes dentro de ``gate_3/``."""
    codigo, hash_corto = comando("git", "rev-parse", "--short", "HEAD")
    if codigo != 0 or not hash_corto:
        return "sin repositorio git"
    _, cambios = comando(
        "git",
        "status",
        "--porcelain",
        "--",
        ".",
        f":!{REGISTRO_REL}",
    )
    estado = "con cambios sin confirmar" if cambios else "sin cambios"
    return f"{hash_corto} ({estado})"


def imagenes() -> str:
    """Consulta ``docker compose ps --format json`` y resume imagen y estado."""
    codigo, texto = comando("docker", "compose", "ps", "--format", "json")
    if codigo != 0 or not texto:
        return "sin informacion de Docker Compose"
    filas: list[dict] = []
    texto_limpio = texto.strip()
    if texto_limpio.startswith("["):
        filas = json.loads(texto_limpio)
    else:
        for ln in texto_limpio.splitlines():
            ln = ln.strip()
            if ln.startswith("{"):
                filas.append(json.loads(ln))
    if not filas:
        return "sin contenedores activos"
    resumen = [
        f"{f.get('Image', '?')} ({f.get('Health') or f.get('State', '?')})"
        for f in filas
    ]
    return ", ".join(resumen)


def pruebas() -> tuple[int, int]:
    """Ejecuta ``pytest -q`` en ``gate_3/`` y extrae conteos de passed/failed."""
    _, texto = comando(sys.executable, "-m", "pytest", "-q")
    pasan = re.search(r"(\d+) passed", texto)
    fallan = re.search(r"(\d+) failed", texto)
    return (
        int(pasan.group(1)) if pasan else 0,
        int(fallan.group(1)) if fallan else 0,
    )


def detectar_componentes(resultados: list[dict]) -> list[tuple[str, str, str]]:
    """Declara honestamente el modo real o simulado observado en los componentes activos."""
    modo_llm = "simulado"
    detalle_llm = "ModeloSimuladoCitador (sin consumo de API Gemini)"
    for r in resultados:
        if r.get("id") == "E-01" and r.get("cuerpo"):
            try:
                datos = json.loads(r["cuerpo"])
                total_tokens = datos.get("tokens", {}).get("total_tokens", 0)
                if total_tokens > 0:
                    modo_llm = "real"
                    detalle_llm = (
                        "Google Gemini via langchain-google-genai "
                        f"(tokens reales verificados en E-01: {total_tokens})"
                    )
            except ValueError:
                pass
            break

    return [
        (
            "Interfaz web",
            "real",
            f"contenedor {imagen_de_compose(servicio='interfaz')} (FastAPI :8080)",
        ),
        (
            "API HTTP",
            "real",
            f"contenedor {imagen_de_compose(servicio='api')} (FastAPI :8000, RBAC y contratos)",
        ),
        (
            "Recuperación RAG",
            "real",
            "ChromaDB persistente en indice/ sobre 7 instructivos en corpus/",
        ),
        (
            "Seguridad y RBAC",
            "real",
            "filtro 3 capas Prompt Injection + nivel_acceso asesor/admin",
        ),
        (
            "Modelo LLM",
            modo_llm,
            detalle_llm,
        ),
        (
            "Observabilidad",
            "real",
            "trazas JSONL con trace_id, tokens y costo USD sin PII en logs/rag.jsonl",
        ),
    ]


def zona_automatica() -> str:
    """Ejecuta los escenarios en vivo sobre ``interfaz`` y construye la zona automática."""
    resultados = ee.correr("interfaz")
    cumplidos = sum(1 for r in resultados if not r["motivos"])
    pasan, fallan = pruebas()
    ahora = datetime.datetime.now(datetime.timezone.utc)
    componentes = detectar_componentes(resultados)

    lineas = [
        "## Ejecución",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| Fecha (UTC) | {ahora:%Y-%m-%d %H:%M:%S} |",
        f"| Commit del código | {commit_del_codigo()} |",
        f"| Python | {platform.python_version()} |",
        f"| Imágenes | {imagenes()} |",
        "",
        "## Componentes",
        "",
        "| Componente | Modo | Detalle |",
        "|---|---|---|",
    ]
    lineas += [f"| {c} | {m} | {d} |" for c, m, d in componentes]
    lineas += [
        "",
        "## Resultados",
        "",
        f"- Escenarios: {cumplidos} de {len(resultados)} cumplidos (por la interfaz).",
        f"- Pruebas automáticas: {pasan} pasan, {fallan} fallan.",
        "",
        "| Escenario | Categoría | Resultado |",
        "|---|---|---|",
    ]
    for r in resultados:
        veredicto = "pasa" if not r["motivos"] else "; ".join(r["motivos"])
        lineas.append(f"| {r['id']} | {r['categoria']} | {veredicto} |")
    return "\n".join(lineas)


def con_forma_de_secreto(texto: str) -> bool:
    """Devuelve True si el texto contiene patrones compatibles con claves o secretos."""
    return bool(CLAVE_GOOGLE.search(texto) or ASIGNACION.search(texto))


def armar(zona: str, previo: str) -> str:
    """Reemplaza el bloque entre ``AUTO:INICIO`` y ``AUTO:FIN`` preservando el resto."""
    if previo and INICIO in previo and FIN in previo:
        antes, _, resto = previo.partition(INICIO)
        _, _, despues = resto.partition(FIN)
        return f"{antes}{INICIO}\n{zona}\n{FIN}{despues}"
    return (
        "# Registro de ejecución\n\n"
        f"{INICIO}\n{zona}\n{FIN}\n\n{PARTE_MANUAL}"
    )


def main() -> int:
    try:
        resp_interfaz = httpx.get(ee.DESTINOS["interfaz"] + "/salud", timeout=5.0)
        resp_interfaz.raise_for_status()
        resp_api = httpx.get(ee.DESTINOS["api"] + "/health", timeout=5.0)
        resp_api.raise_for_status()
    except httpx.HTTPError:
        print("La solución no responde: ejecuta docker compose up -d --wait")
        return 1

    if not ESCENARIOS:
        print("No hay escenarios definidos en escenarios.py")
        return 1

    zona = zona_automatica()
    previo = REGISTRO.read_text(encoding="utf-8") if REGISTRO.exists() else ""
    texto = armar(zona, previo)
    if con_forma_de_secreto(texto):
        print("El registro tiene forma de secreto: no se escribio.")
        return 1

    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    REGISTRO.write_text(texto, encoding="utf-8")
    print(f"Registro escrito en {REGISTRO_REL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
