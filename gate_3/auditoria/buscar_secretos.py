"""Detector de secretos y asignaciones sensibles para Cotizador_Admin (Bloque 41).

Exporta las expresiones regulares ``CLAVE_GOOGLE`` y ``ASIGNACION`` utilizadas por
``registrar_ejecucion.py`` y ``verificar_registro.py``, y puede ejecutarse como
script para revisar los archivos versionables de ``gate_3/``.

Uso:
    python buscar_secretos.py
"""

from pathlib import Path
import re
import sys

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]

CLAVE_GOOGLE = re.compile(r"AIza[0-9A-Za-z_-]{20,}")
ASIGNACION = re.compile(
    r"\b[A-Z0-9_]*(?:API_KEY|KEY|TOKEN|SECRET|PASSWORD)\s*=\s*"
    r"(?!\[|\(|\{|re\.|os\.|None\b|True\b|False\b)[^\s,;]+"
)

CARPETAS_EXCLUIDAS = {
    ".git",
    ".pytest_cache",
    ".venv",
    "__pycache__",
    "indice",
    "indice_simulado",
    "logs",
    "v",
    "venv",
}
ARCHIVOS_EXCLUIDOS = {".env", ".env.example", "buscar_secretos.py"}
EXTENSIONES_TEXTO = {
    ".md",
    ".py",
    ".txt",
    ".yml",
    ".yaml",
    ".json",
    ".toml",
    ".ini",
    ".cfg",
    ".sh",
    ".ps1",
}


def buscar_en_texto(texto: str) -> list[str]:
    """Devuelve descripciones breves de coincidencias sensibles en ``texto``."""
    hallazgos: list[str] = []
    if CLAVE_GOOGLE.search(texto):
        hallazgos.append("patron CLAVE_GOOGLE (AIza...)")
    for m in ASIGNACION.finditer(texto):
        nombre_var = m.group(0).split("=", 1)[0].strip()
        hallazgos.append(f"asignacion sensible ({nombre_var}=...)")
    return hallazgos


def escanear_proyecto(raiz: Path = RAIZ_GATE_3) -> list[tuple[str, list[str]]]:
    """Recorre archivos de texto de ``raiz`` omitiendo secretos locales y binarios."""
    reporte: list[tuple[str, list[str]]] = []
    for ruta in sorted(raiz.rglob("*")):
        if not ruta.is_file():
            continue
        rel = ruta.relative_to(raiz)
        if any(parte in CARPETAS_EXCLUIDAS for parte in rel.parts):
            continue
        if ruta.name in ARCHIVOS_EXCLUIDOS:
            continue
        if ruta.suffix.lower() not in EXTENSIONES_TEXTO and not ruta.name.startswith("Dockerfile"):
            continue
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hallazgos = buscar_en_texto(contenido)
        if hallazgos:
            reporte.append((rel.as_posix(), hallazgos))
    return reporte


def main() -> int:
    hallazgos = escanear_proyecto()
    if not hallazgos:
        print("OK sin secretos detectados en gate_3/")
        return 0
    for ruta, motivos in hallazgos:
        print(f"ALERTA {ruta}: {', '.join(motivos)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
