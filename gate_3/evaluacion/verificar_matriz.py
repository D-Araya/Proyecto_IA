"""Verifica la Matriz de Pruebas y su registro de ejecucion (Bloque 42).

Uso:
    python verificar_matriz.py [--matriz matriz_pruebas]
Se ejecuta desde gate_3/ o desde la raiz del repositorio.
"""

from pathlib import Path
import re
import sys
import textwrap

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from evaluacion.ejecutar_matriz import (
    CLASIFICACIONES,
    abrir_cliente,
    cargar,
    ejecutar,
    huella,
    registro_de,
    valor,
)

TIPOS = {"valido", "invalido", "borde"}
MINIMO = 4
CAMPOS = ("id", "tipo", "escenario", "peticion", "esperado", "cubre")
FICHA = RAIZ_GATE_3 / "docs" / "ficha_diseno_funcional.md"
CODIGO = re.compile(r"\b(?:RF|RNF|CA)-\d{2}\b")
IMPRESCINDIBLE = re.compile(r"^Imprescindible: (.*)$", re.M)
HUELLA = re.compile(r"Huella de la matriz: ([0-9a-f]{12})")
MIN_DECISION = 20


def estructura(matriz: list[dict]) -> tuple[bool, str]:
    """MAT-1: Comprueba campos requeridos, IDs unicos, minimo 4 y los 3 tipos."""
    problemas, vistos = [], set()
    for e in matriz:
        falta = [c for c in CAMPOS if c not in e]
        if falta:
            problemas.append(f"{e.get('id', '?')}: faltan {falta}")
            continue
        if e["id"] in vistos:
            problemas.append(f"{e['id']}: id repetido")
        vistos.add(e["id"])
        if e["tipo"] not in TIPOS:
            problemas.append(f"{e['id']}: tipo {e['tipo']!r}")
    if len(matriz) < MINIMO:
        problemas.append(f"hay {len(matriz)}, se piden {MINIMO}")
    tipos = {e["tipo"] for e in matriz if "tipo" in e}
    if not TIPOS <= tipos:
        problemas.append(f"faltan tipos {sorted(TIPOS - tipos)}")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(matriz)} escenarios, los tres tipos"


def esperado_verificable(matriz: list[dict]) -> tuple[bool, str]:
    """MAT-2: Exige que cada esperado incluya estado y al menos contenido o fuentes."""
    malos = []
    for e in matriz:
        x = e["esperado"]
        if "estado" not in x:
            malos.append(f"{e['id']}: sin estado")
        elif not (x.get("contiene") or x.get("no_contiene") or "fuentes" in x):
            malos.append(f"{e['id']}: solo comprueba el estado")
    if malos:
        return False, "; ".join(malos)
    return True, "estado y contenido en cada esperado"


def trazabilidad(matriz: list[dict]) -> tuple[bool, str]:
    """MAT-3: Verifica que cada escenario cubra codigos reales y todos los imprescindibles."""
    try:
        ficha = FICHA.read_text(encoding="utf-8")
    except OSError:
        return False, f"no existe {FICHA}"
    codigos = set(CODIGO.findall(ficha))
    usados, malos = set(), []
    for e in matriz:
        if not e["cubre"]:
            malos.append(f"{e['id']}: no cubre nada")
        for c in e["cubre"]:
            usados.add(c)
            if c not in codigos:
                malos.append(f"{e['id']}: {c} no esta en la ficha")
    m_imp = IMPRESCINDIBLE.search(ficha)
    if not m_imp:
        return False, "la ficha no declara linea 'Imprescindible:'"
    exigidos = set(CODIGO.findall(m_imp.group(1)))
    sin = sorted(exigidos - usados)
    if sin:
        malos.append(f"imprescindibles sin escenario: {sin}")
    if malos:
        return False, "; ".join(malos)
    return True, f"{len(usados)} requisitos, con los imprescindibles"


def registro_vigente(matriz: list[dict], ruta: Path) -> tuple[bool, str]:
    """MAT-4: Compara la huella del registro Markdown con la de la matriz actual."""
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:
        return False, f"no existe {ruta}"
    m = HUELLA.search(texto)
    if not m:
        return False, "el registro no trae huella"
    if m.group(1) != huella(matriz):
        return False, (
            f"huella {m.group(1)}, la matriz es {huella(matriz)}"
        )
    return True, f"registro de la matriz {m.group(1)}"


def clasificadas(resultados: list[dict]) -> tuple[bool, str]:
    """MAT-5: Solo acepta FALLA si esta clasificada como limitacion con decision escrita."""
    malos = []
    for r in resultados:
        if r["resultado"] == "PASA":
            continue
        h = r["hallazgo"]
        if not h or h.get("clasificacion") not in CLASIFICACIONES:
            malos.append(f"{r['id']}: falla sin clasificar")
        elif h["clasificacion"] != "limitacion":
            malos.append(f"{r['id']}: {h['clasificacion']} abierta")
        elif len(h.get("decision", "")) < MIN_DECISION:
            malos.append(f"{r['id']}: decision demasiado corta")
    if malos:
        return False, "; ".join(malos)
    n = sum(r["resultado"] == "FALLA" for r in resultados)
    if n == 0:
        return True, "ninguna falla"
    return True, f"{n} limitacion(es) declarada(s)"


def sin_errores_5xx(resultados: list[dict]) -> tuple[bool, str]:
    """MAT-6: Exige que ningun escenario provoque HTTP >= 500."""
    malos = [r["id"] for r in resultados if r["estado"] >= 500]
    if malos:
        return False, f"respuestas 5xx en {malos}"
    return True, "ningun escenario provoca un 5xx"


def main(argumentos: list[str]) -> int:
    """Ejecuta las seis comprobaciones MAT-1..MAT-6 sobre matriz y registro."""
    nombre = valor(argumentos, "--matriz", "matriz_pruebas")
    matriz = cargar(nombre)
    resultados = ejecutar(abrir_cliente(), matriz)
    comprobaciones = [
        ("MAT-1", "estructura", estructura(matriz)),
        ("MAT-2", "esperado claro", esperado_verificable(matriz)),
        ("MAT-3", "trazabilidad", trazabilidad(matriz)),
        (
            "MAT-4",
            "registro vigente",
            registro_vigente(matriz, registro_de(nombre)),
        ),
        ("MAT-5", "fallas clasificadas", clasificadas(resultados)),
        ("MAT-6", "sin errores 5xx", sin_errores_5xx(resultados)),
    ]
    cumplidas = 0
    for id_, nombre_, (ok, evidencia) in comprobaciones:
        cumplidas += ok
        marca = "PASA " if ok else "FALLA"
        linea = f"{marca} {id_} {nombre_} -> {evidencia}"
        print(textwrap.fill(linea, 70, subsequent_indent="      "))
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
