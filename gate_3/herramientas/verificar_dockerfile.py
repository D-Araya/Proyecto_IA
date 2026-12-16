"""Validador estático de las 7 reglas de seguridad y caché del Dockerfile (Bloque 37)."""

from pathlib import Path
import re
import sys

SECRETOS = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
IGNORAR_MINIMO = (".env", ".git", ".venv")


def leer(ruta: Path) -> str | None:
    """Lee un archivo UTF-8 o devuelve None si no existe."""
    try:
        return ruta.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def instrucciones(texto: str) -> list[tuple[str, str]]:
    """Devuelve [(INSTRUCCION, argumentos)] uniendo continuaciones y omitiendo comentarios."""
    unido = texto.replace("\\\r\n", " ").replace("\\\n", " ")
    resultado: list[tuple[str, str]] = []
    for linea in unido.splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#"):
            nombre, _, resto = linea.partition(" ")
            resultado.append((nombre.upper(), resto.strip()))
    return resultado


def base_fija(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-1: La imagen base debe fijar una etiqueta explícita distinta de latest."""
    desde = [r for n, r in ins if n == "FROM"]
    if not desde:
        return False, "no hay instrucción FROM"
    imagen = desde[0].split()[0]
    etiqueta = imagen.partition(":")[2]
    if not etiqueta or etiqueta == "latest":
        return False, f"{imagen} no fija una versión"
    return True, f"imagen base {imagen}"


def dependencias_antes(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-2: COPY requirements -> RUN pip install antes de copiar el código."""
    pos: dict[str, int | None] = {"req": None, "pip": None, "codigo": None}
    for i, (nombre, resto) in enumerate(ins):
        if nombre == "COPY" and "requirements" in resto:
            clave = "req"
        elif nombre == "RUN" and "pip install" in resto:
            clave = "pip"
        elif nombre == "COPY":
            clave = "codigo"
        else:
            continue
        if pos[clave] is None:
            pos[clave] = i
    if pos["pip"] is None:
        return False, "no hay RUN pip install"
    if pos["codigo"] is not None and pos["codigo"] < pos["pip"]:
        return False, "se copia el código antes de instalar librerías"
    if pos["req"] is None or pos["req"] > pos["pip"]:
        return False, "requirements.txt no se copia antes de pip"
    return True, "requirements.txt, pip install y después el código"


def escucha_afuera(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-3: CMD o ENTRYPOINT debe escuchar en 0.0.0.0."""
    for nombre, resto in ins:
        if nombre in ("CMD", "ENTRYPOINT") and "0.0.0.0" in resto:
            return True, "el comando escucha en 0.0.0.0"
    return False, "ningún CMD escucha en 0.0.0.0"


def usuario_comun(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-4: El proceso final no debe ejecutarse como root."""
    usuarios = [r.split()[0] for n, r in ins if n == "USER"]
    if not usuarios:
        return False, "no hay USER: corre como root"
    if usuarios[-1] in ("root", "0"):
        return False, "el último USER es root"
    return True, f"corre como {usuarios[-1]}"


def sin_secretos(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-5: Ningún ENV ni ARG debe declarar nombres de secretos."""
    nombres: list[str] = []
    for nombre, resto in ins:
        if nombre in ("ENV", "ARG"):
            for asignacion in resto.split():
                clave = re.split(r"[= ]", asignacion, maxsplit=1)[0]
                if SECRETOS.search(clave):
                    nombres.append(clave)
    if nombres:
        return False, f"nombres sospechosos: {nombres}"
    return True, "ningún ENV ni ARG con nombre de secreto"


def ignora_lo_sensible(_ins: list[tuple[str, str]], base_dir: Path) -> tuple[bool, str]:
    """DF-6: .dockerignore debe existir y excluir .env, .git y .venv."""
    texto = leer(base_dir / ".dockerignore")
    if texto is None:
        return False, "no existe .dockerignore"
    lineas = {ln.strip() for ln in texto.splitlines()}
    faltan = [e for e in IGNORAR_MINIMO if e not in lineas]
    if faltan:
        return False, f"el .dockerignore no excluye {faltan}"
    return True, "excluye .env, .git y .venv"


def con_salud(ins: list[tuple[str, str]], _base_dir: Path) -> tuple[bool, str]:
    """DF-7: El Dockerfile debe declarar una instrucción HEALTHCHECK."""
    ok = any(n == "HEALTHCHECK" for n, _ in ins)
    return ok, "HEALTHCHECK declarado" if ok else "falta HEALTHCHECK"


COMPROBACIONES = [
    ("DF-1", "imagen base con versión fija", base_fija),
    ("DF-2", "dependencias antes del código", dependencias_antes),
    ("DF-3", "el servicio escucha hacia afuera", escucha_afuera),
    ("DF-4", "usuario sin privilegios", usuario_comun),
    ("DF-5", "sin secretos en la imagen", sin_secretos),
    ("DF-6", ".dockerignore con lo sensible", ignora_lo_sensible),
    ("DF-7", "comprobación de salud", con_salud),
]


def ejecutar(ruta: Path) -> bool:
    """Evalúa las 7 reglas sobre el Dockerfile indicado e imprime un reporte."""
    texto = leer(ruta)
    if texto is None:
        print(f"No se encontró {ruta}.")
        return False
    ins = instrucciones(texto)
    base_dir = ruta.resolve().parent
    cumplidas = 0
    for id_, descripcion, prueba in COMPROBACIONES:
        ok, evidencia = prueba(ins, base_dir)
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    print(f"\n{cumplidas} de {len(COMPROBACIONES)} reglas cumplidas")
    return cumplidas == len(COMPROBACIONES)


if __name__ == "__main__":
    ruta_arg = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "Dockerfile"
    )
    sys.exit(0 if ejecutar(ruta_arg) else 1)
