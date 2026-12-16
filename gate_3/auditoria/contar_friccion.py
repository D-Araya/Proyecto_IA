"""Cuenta las fricciones del diario por sección del README (Bloque 44).

Uso:
    python auditoria/contar_friccion.py
    python auditoria/contar_friccion.py --readme README.md

Con ``--readme`` comprueba que el README tenga cada sección que el diario pide.
"""

from collections import Counter
from pathlib import Path
import re
import sys
import unicodedata

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
DIARIO = RAIZ_GATE_3 / "docs" / "diario_de_friccion.md"
ENCABEZADO = re.compile(r"^(#{1,3}) +(.+)$")


def normal(texto: str) -> str:
    """Normaliza tildes y mayúsculas para comparar títulos de secciones."""
    base = unicodedata.normalize("NFKD", texto).casefold()
    return "".join(c for c in base if not unicodedata.combining(c))


def secciones(texto: str) -> dict[str, str]:
    """Devuelve ``{titulo_normalizado: cuerpo}`` ignorando encabezados dentro de bloques de código."""
    resultado: dict[str, str] = {}
    titulo_actual: str | None = None
    lineas_actuales: list[str] = []
    en_bloque = False

    for linea in texto.replace("\r\n", "\n").splitlines():
        if linea.lstrip().startswith("```"):
            en_bloque = not en_bloque
            if titulo_actual is not None:
                lineas_actuales.append(linea)
            continue

        if not en_bloque:
            m = ENCABEZADO.match(linea)
            if m:
                if titulo_actual is not None:
                    resultado[titulo_actual] = "\n".join(lineas_actuales)
                titulo_actual = normal(m.group(2).strip())
                lineas_actuales = []
                continue

        if titulo_actual is not None:
            lineas_actuales.append(linea)

    if titulo_actual is not None:
        resultado[titulo_actual] = "\n".join(lineas_actuales)

    return resultado


def leer_diario(ruta: Path = DIARIO) -> list[str]:
    """Devuelve la sección de cada fila numerada de la tabla del diario."""
    filas: list[str] = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas) == 4 and celdas[0].isdigit():
            filas.append(celdas[3])
    return filas


def falta_en(readme: Path, seccion: str) -> bool:
    """Indica si ``seccion`` falta en ``readme`` (Descripción exige >= 3 líneas no vacías)."""
    partes = secciones(readme.read_text(encoding="utf-8"))
    if normal(seccion) == "descripcion":
        primero = next(iter(partes.values()), "")
        return len([l for l in primero.splitlines() if l.strip()]) < 3
    return not any(normal(seccion) in titulo for titulo in partes)


def _resolver_ruta(arg: str) -> Path:
    ruta = Path(arg)
    if ruta.exists() or ruta.is_absolute():
        return ruta
    return RAIZ_GATE_3 / ruta


def main(argumentos: list[str]) -> int:
    filas = leer_diario()
    cuentas = Counter(filas)
    orden = sorted(cuentas.items(), key=lambda x: (-x[1], x[0]))
    for seccion, n in orden:
        print(f"{seccion:<22}{n}")
    print(f"\n{len(filas)} fricciones en {len(cuentas)} secciones")

    if "--readme" not in argumentos:
        return 0

    idx = argumentos.index("--readme")
    if idx + 1 >= len(argumentos):
        print("Falta la ruta tras --readme")
        return 1

    readme = _resolver_ruta(argumentos[idx + 1])
    faltan = [s for s in cuentas if falta_en(readme, s)]
    for s in faltan:
        print(f"FALTA la seccion {s}")
    if faltan:
        return 1

    print(f"{readme.name} tiene las {len(cuentas)} secciones del diario")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
