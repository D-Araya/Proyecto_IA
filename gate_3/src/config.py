"""Lectura perezosa y segura de variables de entorno para Cotizador_Admin (Bloque 38)."""

import os

from dotenv import load_dotenv

try:
    from .indexar import RUTA_GATE_3
except ImportError:
    from indexar import RUTA_GATE_3

load_dotenv(RUTA_GATE_3 / ".env")


def entorno() -> str:
    """Devuelve el entorno de ejecución actual sin exigir configuración previa."""
    return os.environ.get("ENTORNO", "desarrollo").strip() or "desarrollo"


def nombre_modelo() -> str:
    """Devuelve el nombre del modelo Gemini configurado o el valor por defecto."""
    return os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip() or "gemini-3.1-flash-lite"


def modo_simulado() -> bool:
    """Indica si el servicio debe operar con el modelo local simulado."""
    return os.environ.get("RAG_SIMULADO", "false").strip().lower() == "true"


def clave_api() -> str:
    """Obtiene la clave de API configurada sin exponerla fuera del servidor."""
    return (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )


def estado_modelo() -> str:
    """Reporta si hay una clave configurada sin revelar su valor."""
    return "configurado" if clave_api() else "sin clave"
