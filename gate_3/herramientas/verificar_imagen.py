"""Verificador del contenedor Docker en ejecución para Cotizador_Admin (Bloque 37)."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import time

import httpx

RUTA_GATE_3 = Path(__file__).resolve().parents[1]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from api.cliente_externo import CASOS, evaluar_respuesta, resumir_evidencia
RUTA_COMPOSE = RUTA_GATE_3 / "compose.yml"
NOMBRE_CONTENEDOR = "verificacion-cotizador-gate3"
PUERTO_HOST = 8099
BASE_URL = f"http://127.0.0.1:{PUERTO_HOST}"
CASOS_SIN_API_KEY = {"V-01", "V-05", "S-01", "I-01", "I-02", "I-03", "I-04", "I-05", "I-06"}


def docker(*args: str) -> tuple[int, str]:
    """Ejecuta un comando de Docker y devuelve (codigo_salida, salida_combinada)."""
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def arrancar(imagen: str, con_env: bool) -> None:
    """Arranca el contenedor en segundo plano en el puerto 8099."""
    cmd = ["run", "-d", "--name", NOMBRE_CONTENEDOR, "-p", f"{PUERTO_HOST}:8000"]
    if con_env:
        ruta_env = RUTA_GATE_3 / ".env"
        ruta_indice = RUTA_GATE_3 / "indice"
        if not ruta_env.exists():
            raise FileNotFoundError(f"No existe {ruta_env} para --con-env")
        cmd.extend(["--env-file", str(ruta_env)])
        if ruta_indice.exists():
            cmd.extend(["-v", f"{ruta_indice}:/app/indice:ro"])
    cmd.append(imagen)
    codigo, salida = docker(*cmd)
    if codigo != 0:
        raise RuntimeError(f"Error al iniciar contenedor: {salida}")


def esperar_salud(url: str, segundos: int = 25) -> bool:
    """Espera hasta que GET /health responda HTTP 200."""
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with httpx.Client(trust_env=False, timeout=2.0) as cliente:
                if cliente.get(url).status_code == 200:
                    return True
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    return False


def existe_imagen(imagen: str) -> tuple[bool, str]:
    """IMG-1: Confirma que la imagen Docker existe localmente."""
    codigo, _ = docker("image", "inspect", imagen)
    if codigo != 0:
        return False, f"no existe la imagen {imagen}"
    return True, f"imagen {imagen}"


def responde_salud() -> tuple[bool, str]:
    """IMG-2: Confirma que GET /health responde 200 en el puerto mapeado."""
    ok = esperar_salud(f"{BASE_URL}/health")
    return ok, f"GET /health en {BASE_URL}"


def usuario_comun() -> tuple[bool, str]:
    """IMG-3: Verifica que el contenedor no corre como root (uid != 0)."""
    _, uid = docker("exec", NOMBRE_CONTENEDOR, "id", "-u")
    return uid.isdigit() and uid != "0", f"uid del proceso: {uid}"


def sin_claves() -> tuple[bool, str]:
    """IMG-4: Verifica que /app dentro de la imagen no contenga .env ni .git."""
    _, listado = docker("exec", NOMBRE_CONTENEDOR, "ls", "-a", "/app")
    archivos = listado.split()
    ok = ".env" not in archivos and ".git" not in archivos
    return ok, f"contenido de /app: {archivos}"


def casos_pasan(con_env: bool) -> tuple[bool, str]:
    """IMG-5: Ejecuta la batería de casos HTTP contra el contenedor vivo."""
    seleccion = CASOS if con_env else [c for c in CASOS if c["id"] in CASOS_SIN_API_KEY]
    fallos_totales: list[str] = []
    with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=30.0) as cliente:
        for caso in seleccion:
            kwargs = {"json": caso["json"]} if "json" in caso else {}
            resp = cliente.request(caso["metodo"], caso["ruta"], **kwargs)
            fallos = evaluar_respuesta(caso, resp)
            if fallos:
                fallos_totales.append(f"{caso['id']}: {'; '.join(fallos)}")
            else:
                print(f"  [OK] {caso['id']} -> {resumir_evidencia(resp)}")
    bien = len(seleccion) - len(fallos_totales)
    modo = "todos (con .env externo)" if con_env else "sin secretos (V-01, V-05, S-01, I-01..I-06)"
    detalle = f"{bien} de {len(seleccion)} casos [{modo}]"
    if fallos_totales:
        detalle += f" | fallos: {fallos_totales}"
    return bien == len(seleccion), detalle


def con_salud() -> tuple[bool, str]:
    """IMG-6: Espera a que Docker reporte el estado del HEALTHCHECK como healthy."""
    plantilla = "{{if .State.Health}}{{.State.Health.Status}}{{else}}sin healthcheck{{end}}"
    estado = "desconocido"
    for _ in range(25):
        _, estado = docker("inspect", "-f", plantilla, NOMBRE_CONTENEDOR)
        if estado in ("healthy", "sin healthcheck"):
            break
        time.sleep(1)
    return estado == "healthy", f"estado de salud: {estado}"


def ejecutar(imagen: str, con_env: bool = False) -> bool:
    """Ejecuta las 6 comprobaciones IMG-1..IMG-6 y limpia el contenedor al finalizar."""
    comprobaciones = [
        ("IMG-1", "la imagen existe", lambda: existe_imagen(imagen)),
        ("IMG-2", "el contenedor responde en /health", responde_salud),
        ("IMG-3", "no corre como administrador", usuario_comun),
        ("IMG-4", "sin claves ni git dentro", sin_claves),
        ("IMG-5", "los casos HTTP pasan", lambda: casos_pasan(con_env)),
        ("IMG-6", "el contenedor se declara sano", con_salud),
    ]
    cumplidas = 0
    try:
        docker("rm", "-f", NOMBRE_CONTENEDOR)
        for i, (id_, descripcion, prueba) in enumerate(comprobaciones):
            if i == 1:
                arrancar(imagen, con_env)
            try:
                ok, evidencia = prueba()
            except Exception as error:
                ok, evidencia = False, f"error: {error!r}"
            estado = "PASA " if ok else "FALLA"
            print(f"{estado} {id_} {descripcion} -> {evidencia}")
            cumplidas += 1 if ok else 0
            if i == 0 and not ok:
                break
    finally:
        docker("rm", "-f", NOMBRE_CONTENEDOR)
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return cumplidas == total


def imagen_de_compose(ruta: Path = RUTA_COMPOSE, servicio: str = "api") -> str:
    """Etiqueta ``image:`` de un servicio de ``compose.yml`` (por omisión, ``api``).

    Es la imagen que construye ``docker compose up --build``. Se lee del archivo en vez
    de fijarla a mano porque una etiqueta escrita a mano quedó desfasada (``0.1`` contra
    ``0.2``) y el verificador fallaba sin argumentos. ``auditoria/registrar_ejecucion.py``
    usa esta misma función para nombrar las imágenes en el registro.
    """
    texto = ruta.read_text(encoding="utf-8")
    bloque = re.search(rf"^  {re.escape(servicio)}:\n((?:(?:    .*)?\n)*)", texto, re.M)
    imagen = bloque and re.search(r"^    image:\s*(\S+)\s*$", bloque.group(1), re.M)
    if not imagen:
        raise ValueError(f"{ruta} no declara image: para el servicio {servicio}")
    return imagen.group(1)


def argumentos(lista: list[str] | None = None) -> argparse.Namespace:
    """Lee la línea de comandos; sin imagen, usa la del servicio api de compose.yml."""
    parser = argparse.ArgumentParser(description="Verifica imagen Docker de Cotizador_Admin")
    parser.add_argument(
        "imagen",
        nargs="?",
        help="Imagen a verificar. Por omisión, la del servicio api en compose.yml.",
    )
    parser.add_argument(
        "--con-env",
        action="store_true",
        help="Monta .env e indice/ desde fuera para ejecutar también V-02..V-04 con Gemini",
    )
    args = parser.parse_args(lista)
    args.imagen = args.imagen or imagen_de_compose()
    return args


if __name__ == "__main__":
    args = argumentos()
    sys.exit(0 if ejecutar(args.imagen, con_env=args.con_env) else 1)
