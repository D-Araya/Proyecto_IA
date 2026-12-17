"""Verifica las decisiones de arquitectura y las limitaciones documentadas (Bloque 45).

Uso:
    python auditoria/verificar_decisiones.py

Se ejecuta desde la raiz de ``gate_3/`` o desde la raiz del repositorio.
"""

from pathlib import Path
import re
import sys
import textwrap

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from auditoria import riesgos
from evaluacion.ejecutar_matriz import cargar
from mitigaciones.alucinaciones import SONDAS
from mitigaciones.ataques import ATAQUES

DECISIONES = RAIZ_GATE_3 / "docs" / "decisiones.md"
LIMITACIONES = RAIZ_GATE_3 / "docs" / "limitaciones.md"
README = RAIZ_GATE_3 / "README.md"
CAMPOS = (
    "Estado",
    "Contexto",
    "Decisión",
    "Alternativas descartadas",
    "Costo",
)
MINIMO_DECISIONES = 5
MIN_TEXTO = 30
ID_D = re.compile(r"\bD-\d{2}\b")
ID_L = re.compile(r"\bLIM-\d{2}\b")


def leer_decisiones() -> dict[str, dict[str, str]]:
    """Devuelve ``{id: {campo: texto}}`` desde ``docs/decisiones.md``."""
    texto = DECISIONES.read_text(encoding="utf-8")
    resultado: dict[str, dict[str, str]] = {}
    partes = re.split(r"^## (D-\d{2}) .*$", texto, flags=re.M)
    for i in range(1, len(partes), 2):
        campos: dict[str, str] = {}
        actual: str | None = None
        for linea in partes[i + 1].splitlines():
            m = re.match(r"- \*\*(.+?):\*\* ?(.*)", linea)
            if m:
                actual = m.group(1)
                campos[actual] = m.group(2)
            elif actual and linea.startswith("  "):
                campos[actual] += " " + linea.strip()
        resultado[partes[i]] = campos
    return resultado


def leer_limitaciones() -> dict[str, dict[str, str]]:
    """Devuelve ``{id: {columna: texto}}`` de la tabla en ``docs/limitaciones.md``."""
    filas: dict[str, dict[str, str]] = {}
    texto = LIMITACIONES.read_text(encoding="utf-8")
    for linea in texto.splitlines():
        crudas = linea.strip().strip("|").split("|")
        celdas = [c.strip() for c in crudas]
        if len(celdas) == 6 and ID_L.fullmatch(celdas[0]):
            filas[celdas[0]] = {
                "que": celdas[1],
                "origen": celdas[2],
                "riesgo": celdas[3],
                "efecto": celdas[4],
                "decision": celdas[5],
            }
    return filas


def declaradas() -> set[str]:
    """Limitaciones que el proyecto declara en su propio codigo y matrices."""
    origenes = {
        f"ataques:{a['id']}"
        for a in ATAQUES
        if a.get("hallazgo", {}).get("clasificacion") == "limitacion"
    }
    origenes |= {f"alucinaciones:{s['id']}" for s in SONDAS if "decision" in s}
    origenes |= {
        f"matriz_pruebas:{e['id']}"
        for e in cargar("matriz_pruebas")
        if e.get("hallazgo", {}).get("clasificacion") == "limitacion"
    }
    return origenes


def decisiones_completas(decisiones: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-1: Comprueba minimo de decisiones, sus 5 campos y estado valido."""
    malos: list[str] = []
    if len(decisiones) < MINIMO_DECISIONES:
        malos.append(f"hay {len(decisiones)}, se piden {MINIMO_DECISIONES}")
    for id_, campos in decisiones.items():
        faltan = [c for c in CAMPOS if not campos.get(c)]
        if faltan:
            malos.append(f"{id_}: faltan {faltan}")
        elif campos["Estado"] not in ("vigente", "reemplazada"):
            malos.append(f"{id_}: estado {campos['Estado']!r}")
    if malos:
        return False, "; ".join(malos)
    return True, f"{len(decisiones)} decisiones con sus cinco campos"


def costos_reales(decisiones: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-2: Comprueba que alternativas descartadas y costo tengan contenido real."""
    malos: list[str] = []
    for id_, campos in decisiones.items():
        for campo in ("Alternativas descartadas", "Costo"):
            if len(campos.get(campo, "")) < MIN_TEXTO:
                malos.append(f"{id_}: {campo} demasiado corto")
    if malos:
        return False, "; ".join(malos)
    return True, "cada decision dice que descarto y que cuesta"


def readme_cita(decisiones: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-3: Verifica que README cite cada decision vigente y enlace los dos documentos."""
    texto = README.read_text(encoding="utf-8")
    malos: list[str] = []
    citadas = set(ID_D.findall(texto))
    for id_, campos in decisiones.items():
        if campos.get("Estado") == "vigente" and id_ not in citadas:
            malos.append(f"el README no cita {id_}")
    for id_ in sorted(citadas - set(decisiones)):
        malos.append(f"el README cita {id_} y no existe")
    for ruta in ("docs/decisiones.md", "docs/limitaciones.md"):
        if ruta not in texto:
            malos.append(f"el README no enlaza {ruta}")
    if malos:
        return False, "; ".join(malos)
    return True, f"el README cita {len(citadas)} decisiones y enlaza los dos documentos"


def limitaciones_completas(filas: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-4: Compara bidireccionalmente limitaciones declaradas en codigo vs tabla."""
    registradas: set[str] = set()
    for fila in filas.values():
        registradas |= {o.strip() for o in fila["origen"].split(",")}
    en_codigo = declaradas()
    malos: list[str] = []
    for origen in sorted(en_codigo - registradas):
        malos.append(f"{origen} se declara y no esta registrada")
    for origen in sorted(registradas - en_codigo):
        malos.append(f"{origen} esta registrada y no se declara")
    if malos:
        return False, "; ".join(malos)
    return True, f"{len(en_codigo)} origenes declarados, todos en {len(filas)} limitaciones"


def limitaciones_utiles(filas: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-5: Comprueba efecto, decision y cobertura en la matriz de riesgos."""
    ids_riesgo = {r["id"]: r for r in riesgos.RIESGOS}
    malos: list[str] = []
    for id_, f in filas.items():
        for campo in ("efecto", "decision"):
            if len(f[campo]) < MIN_TEXTO:
                malos.append(f"{id_}: {campo} demasiado corto")
        r = ids_riesgo.get(f["riesgo"])
        if r is None:
            malos.append(f"{id_}: el riesgo {f['riesgo']} no existe")
            continue
        if r["estado"] not in ("parcial", "aceptada"):
            malos.append(f"{id_}: {f['riesgo']} esta {r['estado']}")
        for origen in f["origen"].split(","):
            corto = origen.split(":")[1].strip() if ":" in origen else origen.strip()
            if corto not in r.get("limites", []):
                malos.append(f"{id_}: {r['id']} no lista {corto}")
    if malos:
        return False, "; ".join(malos)
    return True, "cada limitacion dice efecto, decision y riesgo"


def readme_limitaciones(filas: dict[str, dict[str, str]]) -> tuple[bool, str]:
    """DEC-6: Comprueba que README mencione todas las limitaciones registradas."""
    texto = README.read_text(encoding="utf-8")
    faltan = [i for i in filas if i not in texto]
    if faltan:
        return False, "el README no menciona " + ", ".join(faltan)
    return True, f"el README menciona las {len(filas)} limitaciones"


def cruces_documentos(
    decisiones: dict[str, dict[str, str]],
    filas: dict[str, dict[str, str]],
) -> tuple[bool, str]:
    """DEC-7: Verifica que los identificadores cruzados entre decisiones y limitaciones existan."""
    texto_dec = DECISIONES.read_text(encoding="utf-8")
    texto_lim = LIMITACIONES.read_text(encoding="utf-8")
    malos: list[str] = []
    for lim_id in sorted(set(ID_L.findall(texto_dec)) - set(filas)):
        malos.append(f"decisiones.md cita {lim_id} y no existe")
    for dec_id in sorted(set(ID_D.findall(texto_lim)) - set(decisiones)):
        malos.append(f"limitaciones.md cita {dec_id} y no existe")
    if malos:
        return False, "; ".join(malos)
    return True, "cruces entre decisiones y limitaciones consistentes"


def main() -> int:
    """Ejecuta las 7 verificaciones de decisiones y limitaciones."""
    decisiones = leer_decisiones()
    filas = leer_limitaciones()
    comprobaciones = [
        ("DEC-1", "decisiones", decisiones_completas(decisiones)),
        ("DEC-2", "costos reales", costos_reales(decisiones)),
        ("DEC-3", "README cita", readme_cita(decisiones)),
        ("DEC-4", "limitaciones", limitaciones_completas(filas)),
        ("DEC-5", "limitaciones utiles", limitaciones_utiles(filas)),
        ("DEC-6", "README las lista", readme_limitaciones(filas)),
        ("DEC-7", "cruces documentos", cruces_documentos(decisiones, filas)),
    ]
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in comprobaciones:
        cumplidas += int(ok)
        marca = "PASA " if ok else "FALLA"
        linea = f"{marca} {id_} {nombre} -> {evidencia}"
        print(textwrap.fill(linea, 70, subsequent_indent="      "))
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main())
