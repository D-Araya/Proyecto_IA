"""Observabilidad, trazabilidad con trace_id, redacción SHA-256, latencia y costo (Gate 2)."""

from contextlib import contextmanager
import contextvars
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
import time
import uuid

from langchain_core.messages import AIMessage

RUTA_GATE_2 = Path(__file__).resolve().parent.parent
CARPETA_LOGS = RUTA_GATE_2 / "logs"
ARCHIVO_LOG_JSONL = CARPETA_LOGS / "rag_gate2.jsonl"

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
    """Serializa cada registro de logging como una línea JSON con trace_id."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "evento": record.getMessage(),
            "trace_id": trace_id_var.get(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload.update(extra_data)
        return json.dumps(payload, ensure_ascii=False)


def configurar_logger(
    nombre: str = "gate2_rag",
    ruta_archivo: Path = ARCHIVO_LOG_JSONL,
    emitir_consola: bool = True,
) -> logging.Logger:
    """Configura logger JSON estructurado en archivo .jsonl (y consola opcional)."""
    ruta_archivo.parent.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger(nombre)
    log.setLevel(logging.INFO)
    log.handlers = []

    archivo_handler = RotatingFileHandler(
        str(ruta_archivo),
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    archivo_handler.setFormatter(JsonFormatter())
    log.addHandler(archivo_handler)

    if emitir_consola:
        consola_handler = logging.StreamHandler(sys.stdout)
        consola_handler.setFormatter(JsonFormatter())
        log.addHandler(consola_handler)

    # Mantiene propagación para que caplog en pytest audite los registros sin texto crudo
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
