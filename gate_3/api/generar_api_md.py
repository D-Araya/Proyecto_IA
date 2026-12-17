"""Genera docs/api.md ejecutando cada ejemplo real contra la API FastAPI (Bloque 45).

Uso:
    python api/generar_api_md.py              # escribe docs/api.md
    python api/generar_api_md.py --comprobar  # falla si docs/api.md esta desactualizado

Se ejecuta desde la raiz de ``gate_3/``.
"""

import contextlib
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest import mock

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from fastapi.testclient import TestClient

from api.ejemplos_api import EJEMPLOS
import api.main as modulo_main
from api.main import app

SALIDA = RAIZ_GATE_3 / "docs" / "api.md"
BASE = "http://127.0.0.1:8000"
CORRECTA = "Respuesta correcta."
BASE_ENTORNO = {
    "RAG_SIMULADO": "true",
    "ENTORNO": "desarrollo",
    "GEMINI_API_KEY": None,
    "GOOGLE_API_KEY": None,
}
CATALOGO_ERRORES = [
    ("404", "no_encontrado", "La ruta solicitada no existe en la API.", "Verifica la URL contra esta referencia o `/docs`."),
    ("405", "metodo_no_permitido", "El metodo HTTP no corresponde a la ruta.", "Usa `GET` en `/health` o `/salud` y `POST` en `/consultar`."),
    ("422", "entrada_invalida", "El JSON no cumple las reglas de `ConsultaRequest`.", "Revisa la lista `campos` y corrige los campos indicados."),
    ("500", "error_interno", "Fallo inesperado dentro del servidor; en `/consultar` trae `trace_id`.", "Busca el `trace_id` en `logs/rag.jsonl` y reproduce con `herramientas/diagnostico.py`."),
    ("502", "contrato_incumplido", "Un componente interno devolvio un formato invalido.", "Inspecciona el logger `gate3_api` y valida `api/contratos.py`."),
    ("503", "servicio_no_disponible", "Google Gemini no respondio a tiempo o rechazo la llamada (red, cuota o clave).", "Reintenta en unos segundos; busca el `trace_id` en `logs/rag.jsonl` (evento `error_pipeline`, campo `tipo_error`)."),
]


@contextlib.contextmanager
def con_entorno(entorno: dict[str, str | None]):
    """Fija variables de entorno para ejecutar un ejemplo y las restaura al salir."""
    antes = {n: os.environ.get(n) for n in entorno}
    for nombre, valor in entorno.items():
        if valor is None:
            os.environ.pop(nombre, None)
        else:
            os.environ[nombre] = valor
    try:
        yield
    finally:
        for nombre, valor in antes.items():
            if valor is None:
                os.environ.pop(nombre, None)
            else:
                os.environ[nombre] = valor


@contextlib.contextmanager
def con_indice(en_disco: bool | None):
    """Fija si ``/health`` ve un indice en disco, sin mirar el ``indice/`` real.

    ``indice/`` no esta en git: sin esto, ``indice_listo`` saldria ``true`` en un
    equipo que ya indexo y ``false`` en un clon limpio, y ``--comprobar`` fallaria
    en el clon. Con ``None`` no cambia nada.
    """
    if en_disco is None:
        yield
        return
    with tempfile.TemporaryDirectory() as carpeta:
        if en_disco:
            (Path(carpeta) / "chroma.sqlite3").write_bytes(b"")
        with mock.patch.object(modulo_main, "CARPETA_INDICE", Path(carpeta)):
            yield


def regla(esquema: dict) -> str:
    """Resume las restricciones de un campo OpenAPI en una frase corta."""
    partes = []
    if "minLength" in esquema and "maxLength" in esquema:
        minimo, maximo = esquema["minLength"], esquema["maxLength"]
        partes.append(f"{minimo} a {maximo} caracteres")
    elif "minLength" in esquema:
        partes.append(f"minimo {esquema['minLength']} caracteres")
    if "enum" in esquema:
        valores = ", ".join(f"`{v}`" for v in esquema["enum"])
        partes.append(f"valores: {valores}")
    if "pattern" in esquema:
        partes.append(f"formato `{esquema['pattern']}`")
    if "default" in esquema:
        partes.append(f"por omision `{esquema['default']}`")
    return ", ".join(partes) or "sin restriccion"


def esquema_de(spec: dict, ref: str) -> dict:
    """Resuelve una referencia ``#/components/schemas/...`` dentro del contrato OpenAPI."""
    return spec["components"]["schemas"][ref.rsplit("/", 1)[1]]


def curl(ej: dict) -> str:
    """Construye el comando curl equivalente al ejemplo (compatible con bash/curl.exe)."""
    orden = f"curl -s {BASE}{ej['ruta']}"
    if "json" in ej:
        cuerpo = json.dumps(ej["json"], ensure_ascii=False)
        orden = (
            f"curl -s -X {ej['metodo']} {BASE}{ej['ruta']} \\\n"
            '  -H "Content-Type: application/json" \\\n'
            f"  -d '{cuerpo}'"
        )
    return orden


def python_de(ej: dict) -> str:
    """Construye un comando de una linea en Python con httpx (apto para PowerShell)."""
    url = f"{BASE}{ej['ruta']}"
    if "json" in ej:
        llamada = f"httpx.request('{ej['metodo']}', '{url}', json={ej['json']!r})"
    else:
        llamada = f"httpx.request('{ej['metodo']}', '{url}')"
    return f'python -c "import httpx; r = {llamada}; print(r.status_code, r.json())"'


def condicion(ej: dict) -> str | None:
    """Describe las variables de entorno especiales del ejemplo, si fueron declaradas."""
    entorno = ej.get("entorno", {})
    partes = [
        f"sin `{n}`" if v is None else f"con `{n}={v}`"
        for n, v in entorno.items()
    ]
    if ej.get("indice_en_disco") is not None:
        partes.append(("con" if ej["indice_en_disco"] else "sin") + " un indice construido en `indice/`")
    if not partes:
        return None
    return f"Se obtiene ejecutando el servicio {' y '.join(partes)}."


def normalizar_respuesta(cuerpo):
    """Estabiliza unicamente campos efimeros (trace_id y latencias) sin ocultar estructura."""
    if not isinstance(cuerpo, dict):
        return cuerpo
    copia = dict(cuerpo)
    if "trace_id" in copia:
        copia["trace_id"] = "trace-ejemplo"
    if isinstance(copia.get("tiempos_ms"), dict):
        copia["tiempos_ms"] = {k: 0.0 for k in copia["tiempos_ms"]}
    if "tiempo_total_ms" in copia:
        copia["tiempo_total_ms"] = 0.0
    return copia


def ejecutar(cliente: TestClient, ej: dict) -> tuple[int, dict]:
    """Ejecuta un ejemplo contra el cliente FastAPI en memoria bajo entorno controlado."""
    entorno = {**BASE_ENTORNO, **ej.get("entorno", {})}
    with con_entorno(entorno), con_indice(ej.get("indice_en_disco")):
        r = cliente.request(ej["metodo"], ej["ruta"], json=ej.get("json"))
    return r.status_code, normalizar_respuesta(r.json())


def ruta_de(ejemplo_ruta: str) -> str:
    """Asocia una ruta concreta de ejemplo a su plantilla OpenAPI cuando aplica."""
    return ejemplo_ruta


def seccion_ejemplo(cliente: TestClient, ej: dict) -> list[str]:
    """Construye la subseccion Markdown de un ejemplo con su respuesta ejecutada."""
    estado, cuerpo = ejecutar(cliente, ej)
    texto = json.dumps(cuerpo, ensure_ascii=False, indent=2)
    lineas = [f"#### {ej['id']}. {ej['titulo']}", ""]
    if ej.get("explicacion"):
        lineas += [ej["explicacion"], ""]
    nota_entorno = condicion(ej)
    if nota_entorno:
        lineas += [f"*{nota_entorno}*", ""]
    lineas += [
        "```bash",
        curl(ej),
        "```",
        "",
        "En Windows PowerShell (o con Python `httpx`):",
        "",
        "```powershell",
        python_de(ej),
        "```",
        "",
        f"Respuesta: estado **{estado}**.",
        "",
        "```json",
        texto,
        "```",
        "",
    ]
    return lineas


def seccion_operacion(cliente: TestClient, spec: dict, metodo: str, ruta: str, op: dict) -> list[str]:
    """Construye la documentacion de una operacion combinando OpenAPI y ejemplos reales."""
    titulo = f"## {metodo.upper()} {ruta}"
    lineas = [titulo, "", op["summary"] + ".", ""]
    if op.get("description"):
        lineas += [op["description"], ""]

    for p in op.get("parameters", []):
        lineas += [
            "**Parametro de ruta**",
            "",
            "| Nombre | Regla | Descripcion |",
            "|--------|-------|-------------|",
            f"| `{p['name']}` | {regla(p['schema'])} | {p.get('description', '')} |",
            "",
        ]

    if "requestBody" in op:
        ref = op["requestBody"]["content"]["application/json"]
        campos = esquema_de(spec, ref["schema"]["$ref"])["properties"]
        lineas += [
            "**Cuerpo (JSON)**",
            "",
            "| Campo | Regla | Descripcion |",
            "|-------|-------|-------------|",
        ]
        for nombre, e in campos.items():
            lineas.append(f"| `{nombre}` | {regla(e)} | {e.get('description', '')} |")
        lineas.append("")

    resp_200 = op["responses"].get("200", {}).get("content", {}).get("application/json", {})
    ref_200 = resp_200.get("schema", {}).get("$ref")
    if ref_200:
        campos_200 = esquema_de(spec, ref_200).get("properties", {})
        if campos_200:
            lineas += [
                "**Campos de la respuesta (200)**",
                "",
                "| Campo | Descripcion |",
                "|-------|-------------|",
            ]
            for nombre, e in campos_200.items():
                desc = e.get("description") or e.get("title", "")
                lineas.append(f"| `{nombre}` | {desc} |")
            lineas.append("")

        if "tokens" in campos_200 and "TokensUso" in spec["components"]["schemas"]:
            tokens_props = spec["components"]["schemas"]["TokensUso"].get("properties", {})
            lineas += [
                "**Subobjeto `tokens` (`TokensUso`)**",
                "",
                "| Campo | Descripcion |",
                "|-------|-------------|",
            ]
            for nombre, e in tokens_props.items():
                desc = e.get("description") or e.get("title", "")
                lineas.append(f"| `{nombre}` | {desc} |")
            lineas.append("")

    lineas += ["**Respuestas**", "", "| Estado | Significado |", "|--------|-------------|"]
    for codigo, r in op["responses"].items():
        texto = CORRECTA if codigo == "200" else r["description"]
        lineas.append(f"| {codigo} | {texto} |")

    lineas += ["", "**Ejemplos**", ""]
    for ej in EJEMPLOS:
        if ej["metodo"] == metodo.upper() and ruta_de(ej["ruta"]) == ruta:
            lineas += seccion_ejemplo(cliente, ej)
    return lineas


def seccion_otros_errores(cliente: TestClient, spec: dict) -> list[str]:
    """Documenta ejemplos reales de errores HTTP transversales (404, 405)."""
    declaradas = {
        (metodo.upper(), ruta)
        for ruta, metodos in spec["paths"].items()
        for metodo in metodos
    }
    extras = [
        ej
        for ej in EJEMPLOS
        if (ej["metodo"], ruta_de(ej["ruta"])) not in declaradas
    ]
    if not extras:
        return []
    lineas = [
        "## Otros errores HTTP transversales",
        "",
        "Respuestas del manejador global (`api/errores.py`) ante rutas o metodos no declarados:",
        "",
    ]
    for ej in extras:
        lineas += seccion_ejemplo(cliente, ej)
    return lineas


def seccion_errores(spec: dict) -> list[str]:
    """Documenta el formato uniforme de errores desde el esquema OpenAPI."""
    campos = esquema_de(spec, "#/components/schemas/ErrorRespuesta")
    lineas = [
        "## Formato de los errores",
        "",
        "Todos los errores de la API devuelven la misma estructura JSON definida en "
        "`api/errores.py` (`ErrorRespuesta`). Nunca se repite el valor crudo de la "
        "entrada ni datos personales (PII).",
        "",
        "| Campo | Descripcion |",
        "|-------|-------------|",
    ]
    for nombre, e in campos["properties"].items():
        lineas.append(f"| `{nombre}` | {e.get('description', '')} |")

    lineas += [
        "",
        "### Catalogo de codigos de error",
        "",
        "| HTTP | `codigo` | Significado | Que hacer |",
        "|------|----------|-------------|-----------|",
    ]
    for http_code, codigo, sig, accion in CATALOGO_ERRORES:
        lineas.append(f"| {http_code} | `{codigo}` | {sig} | {accion} |")
    return lineas + [""]


def seccion_introduccion(spec: dict) -> list[str]:
    """Genera una guia inicial practica para quien consume la API por primera vez."""
    info = spec.get("info", {})
    return [
        "# Referencia de la API",
        "",
        "Generado por `api/generar_api_md.py`: el contrato (rutas, campos, reglas y "
        "esquema de errores) proviene directamente de OpenAPI (`api/main.py` y "
        "`api/esquemas.py`), y cada ejemplo se ejecuta en memoria contra la aplicacion "
        "con `RAG_SIMULADO=true` (solo se normalizan `trace_id` y latencias para "
        "mantener verificable el documento). **No editar este archivo a mano.**",
        "",
        f"- **Servicio:** {info.get('title', 'API')} (`v{info.get('version', '0.1.0')}`)",
        f"- **Direccion base local:** `{BASE}` (documentacion interactiva en `{BASE}/docs` y `{BASE}/redoc`)",
        "- **Actualizacion y verificacion:** `python api/generar_api_md.py --comprobar`",
        "",
        "## Como leer esta referencia y ejecutar las peticiones",
        "",
        "1. **Modos de ejecucion (`RAG_SIMULADO`):** en modo simulado (`RAG_SIMULADO=true`) "
        "la API responde sin red ni clave usando `DeterministicFakeEmbedding` y "
        "`ModeloSimuladoCitador` sobre `indice_simulado/`. En modo real (`RAG_SIMULADO=false`) "
        "requiere `GEMINI_API_KEY` o `GOOGLE_API_KEY` en `.env`.",
        "2. **Roles RBAC disponibles (`asesor` y `admin`):** `asesor` (nivel 1, por omision) "
        "consulta 6 instructivos operativos; `admin` (nivel 2) habilita ademas "
        "`corpus/resolver-excepciones-margen.md`.",
        "3. **Uso en Windows PowerShell:** en PowerShell `curl` es un alias de "
        "`Invoke-WebRequest` y no interpreta JSON entre comillas simples como `bash`. "
        "Usa `curl.exe` o copia directamente el comando de una linea en **Python (`httpx`)** "
        "incluido en cada ejemplo.",
        "4. **Casos HTTP 200 especiales:** un ataque de *Prompt Injection* bloqueado (`E-05`) "
        "retorna HTTP **200** con `bloqueado: true`, `fuentes: []` y `total_tokens: 0`; no es "
        "un fallo de red sino el corte seguro en capa de entrada (`src/seguridad.py`).",
        "",
    ]


def sin_ejemplos(spec: dict) -> list[str]:
    """Operaciones declaradas en OpenAPI que ningun ejemplo ilustra."""
    cubiertas = {(ej["metodo"], ruta_de(ej["ruta"])) for ej in EJEMPLOS}
    return [
        f"{metodo.upper()} {ruta}"
        for ruta, metodos in spec["paths"].items()
        for metodo in metodos
        if (metodo.upper(), ruta) not in cubiertas
    ]


def documento() -> str:
    """Construye el texto completo de ``docs/api.md`` ejecutando los ejemplos."""
    cliente = TestClient(app, raise_server_exceptions=False)
    spec = app.openapi()
    lineas = seccion_introduccion(spec)
    for ruta, metodos in spec["paths"].items():
        for metodo, op in metodos.items():
            lineas += seccion_operacion(cliente, spec, metodo, ruta, op)
    lineas += seccion_otros_errores(cliente, spec)
    lineas += seccion_errores(spec)
    return "\n".join(lineas)


def main(argumentos: list[str]) -> int:
    """Punto de entrada CLI: genera ``docs/api.md`` o comprueba si esta al dia."""
    faltan = sin_ejemplos(app.openapi())
    if faltan:
        print("sin ejemplos: " + ", ".join(faltan))
        return 1

    texto = documento()
    if "--comprobar" in argumentos:
        if not SALIDA.is_file():
            print(f"{SALIDA} no existe: ejecuta python api/generar_api_md.py")
            return 1
        actual = SALIDA.read_text(encoding="utf-8")
        if actual != texto:
            print(f"{SALIDA} esta desactualizado: ejecuta python api/generar_api_md.py")
            return 1
        print(f"{SALIDA} esta al dia con el servicio")
        return 0

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(texto, encoding="utf-8")
    print(f"escrito {SALIDA}: {len(EJEMPLOS)} ejemplos ejecutados")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
