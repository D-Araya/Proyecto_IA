"""Observabilidad, trazabilidad con trace_id, redacción SHA-256, latencia y costo (Gate 3)."""

from contextlib import contextmanager
import contextvars
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sys
import time
import uuid

from langchain_core.messages import AIMessage

RUTA_GATE_3 = Path(__file__).resolve().parent.parent
CARPETA_LOGS = RUTA_GATE_3 / "logs"
# Un archivo por escritor (D-10, docs/incidentes_log_rag_jsonl.md): el contenedor ``api``
# escribe en ``rag.jsonl`` porque ``compose.yml`` y el ``Dockerfile`` fijan RAG_LOG_ARCHIVO.
# Cada proceso que corre en el equipo, sin esa variable, escribe en su propio archivo dentro
# de ``logs/local/``. Si dos escritores compartieran archivo, uno podría escribir encima del
# otro (el contenedor) o borrarle el respaldo al rotar (dos procesos del equipo).
VARIABLE_ARCHIVO_LOG = "RAG_LOG_ARCHIVO"
ARCHIVO_LOG_CONTENEDOR = CARPETA_LOGS / "rag.jsonl"
CARPETA_LOGS_LOCAL = CARPETA_LOGS / "local"
_ARCHIVOS_LOCALES: dict[int, Path] = {}


def nombre_del_script(argv0: str | None = None) -> str:
    """Nombre corto del programa en ejecución, apto para un nombre de archivo.

    ``python mitigaciones/verificar_mitigaciones.py`` da ``verificar_mitigaciones``;
    ``python -m pytest`` da ``pytest``; ``python -c ...`` o una consola interactiva dan ``python``.
    """
    if argv0 is None:
        argv0 = sys.argv[0] if sys.argv else ""
    if argv0 in ("", "-", "-c"):
        return "python"
    ruta = Path(argv0)
    nombre = ruta.parent.name if ruta.stem == "__main__" else ruta.stem
    nombre = re.sub(r"[^A-Za-z0-9_-]+", "_", nombre).strip("_-")
    return nombre or "python"


def archivo_local_del_proceso() -> Path:
    """``logs/local/<script>-<fecha UTC>-<pid>.jsonl``, fijo durante toda la vida del proceso.

    Se guarda por ``pid``: un proceso hijo creado con ``fork`` hereda este módulo, pero
    tiene otro ``pid`` y por eso recibe su propio archivo.
    """
    pid = os.getpid()
    if pid not in _ARCHIVOS_LOCALES:
        sello = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        _ARCHIVOS_LOCALES[pid] = CARPETA_LOGS_LOCAL / f"{nombre_del_script()}-{sello}-{pid}.jsonl"
    return _ARCHIVOS_LOCALES[pid]


def archivo_log_por_defecto() -> Path:
    """Ruta del log: la de RAG_LOG_ARCHIVO si tiene valor; si no, el archivo propio del proceso."""
    valor = (os.environ.get("RAG_LOG_ARCHIVO") or "").strip()
    return Path(valor) if valor else archivo_local_del_proceso()


ARCHIVO_LOG_JSONL = archivo_log_por_defecto()

trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "trace_id",
    default=None,
)


def nuevo_trace_id(prefijo: str = "trace") -> str:
    """Genera un identificador único para correlacionar todas las etapas de una consulta."""
    return f"{prefijo}-{uuid.uuid4().hex[:8]}"


def generar_huella(texto: str) -> str:
    """Devuelve SHA-256 truncado a 12 caracteres para auditar sin exponer texto o PII."""
    return hashlib.sha256((texto or "").encode("utf-8")).hexdigest()[:12]


class JsonFormatter(logging.Formatter):
    """Serializa cada registro de logging como una línea JSON con trace_id.

    ``ts`` va siempre en UTC y termina en ``Z``, en el contenedor y en el equipo:
    antes cada lado usaba su hora local y la misma hora real aparecía como 18:25 o 15:25.
    """

    converter = time.gmtime

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "evento": record.getMessage(),
            "trace_id": trace_id_var.get(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload.update(extra_data)
        return json.dumps(payload, ensure_ascii=False)


def configurar_logger(
    nombre: str = "gate3_rag",
    ruta_archivo: Path | None = None,
    emitir_consola: bool = True,
) -> logging.Logger:
    """Configura logger JSON estructurado en archivo .jsonl (y consola opcional).

    Sin ``ruta_archivo``, usa ``archivo_log_por_defecto()``.
    """
    ruta_archivo = Path(ruta_archivo) if ruta_archivo else archivo_log_por_defecto()
    ruta_archivo.parent.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger(nombre)
    log.setLevel(logging.INFO)
    log.handlers = []

    archivo_handler = RotatingFileHandler(
        str(ruta_archivo),
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
        delay=True,  # el archivo se crea al escribir la primera línea, no al importar
    )
    archivo_handler.setFormatter(JsonFormatter())
    log.addHandler(archivo_handler)

    if emitir_consola:
        consola_handler = logging.StreamHandler(sys.stdout)
        consola_handler.setFormatter(JsonFormatter())
        log.addHandler(consola_handler)

    log.propagate = True
    return log


logger = configurar_logger()


def registrar_evento(
    auditoria: list[dict],
    evento: str,
    nivel: int = logging.INFO,
    **campos,
) -> dict:
    """Registra un evento estructurado sin contenido sensible y lo añade a la traza."""
    registro = {"evento": evento, "trace_id": trace_id_var.get(), **campos}
    logger.log(nivel, evento, extra={"extra_data": campos})
    auditoria.append(registro)
    return registro


@contextmanager
def medir_etapa(tiempos_ms: dict[str, float], etapa: str):
    """Mide en milisegundos el tiempo de ejecución de una etapa del pipeline."""
    inicio = time.perf_counter()
    try:
        yield
    finally:
        tiempos_ms[etapa] = round((time.perf_counter() - inicio) * 1000, 2)


def calcular_costo_usd(
    tokens_entrada: int,
    tokens_salida: int,
    tarifa_entrada_x1m: float = 0.25,
    tarifa_salida_x1m: float = 1.50,
) -> float:
    """Calcula el costo estimado en USD (tarifas base Gemini 3.1 Flash Lite)."""
    costo_in = (max(tokens_entrada, 0) / 1_000_000) * tarifa_entrada_x1m
    costo_out = (max(tokens_salida, 0) / 1_000_000) * tarifa_salida_x1m
    return round(costo_in + costo_out, 6)


def extraer_uso_tokens(respuesta: AIMessage) -> dict[str, int]:
    """Extrae tokens reales (o simulados) desde AIMessage.usage_metadata."""
    uso = getattr(respuesta, "usage_metadata", None) or {}
    input_tokens = int(uso.get("input_tokens") or 0)
    output_tokens = int(uso.get("output_tokens") or 0)
    total_tokens = int(uso.get("total_tokens") or (input_tokens + output_tokens))
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
    }
