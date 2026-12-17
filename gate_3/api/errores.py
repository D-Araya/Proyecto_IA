"""Manejadores centralizados y molde único de errores JSON para Cotizador_Admin (Bloque 36)."""

import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

try:
    from .contratos import ConsultaFallida, ContratoIncumplido
except ImportError:
    from contratos import ConsultaFallida, ContratoIncumplido

logger = logging.getLogger("gate3_api")

CODIGOS_HTTP: dict[int, str] = {
    400: "solicitud_invalida",
    404: "no_encontrado",
    405: "metodo_no_permitido",
}


def error(estado: int, codigo: str, mensaje: str, **extra) -> JSONResponse:
    """Molde único para todas las respuestas de error de la API."""
    contenido = {"codigo": codigo, "mensaje": mensaje, **extra}
    return JSONResponse(status_code=estado, content=contenido)


async def error_http(request, exc: StarletteHTTPException) -> JSONResponse:
    """Normaliza HTTPException (404, 405, etc.) al molde único JSON."""
    codigo = CODIGOS_HTTP.get(exc.status_code, f"http_{exc.status_code}")
    return error(exc.status_code, codigo, str(exc.detail))


async def entrada_invalida(request, exc: RequestValidationError) -> JSONResponse:
    """Formatea errores 422 de Pydantic sin exponer el valor crudo de entrada (sin PII)."""
    campos = []
    for err in exc.errors():
        partes = [p for p in err["loc"][1:] if isinstance(p, str)]
        campos.append(
            {
                "campo": ".".join(partes) or "cuerpo",
                "problema": err["msg"],
            }
        )
    return error(
        422,
        "entrada_invalida",
        "La peticion no cumple el formato esperado.",
        campos=campos,
    )


async def error_contrato(request, exc: ContratoIncumplido) -> JSONResponse:
    """Devuelve HTTP 502 cuando un componente interno incumple su contrato."""
    logger.error(
        "contrato incumplido en %s %s: %s",
        request.method,
        request.url.path,
        str(exc),
    )
    return error(502, "contrato_incumplido", "Un componente interno devolvio un formato inesperado.")


FALLAS_DE_CONSULTA: dict[str, tuple[int, str, str]] = {
    "servicio_externo": (
        503,
        "servicio_no_disponible",
        "Google Gemini no respondio o rechazo la llamada. Intenta de nuevo en unos segundos.",
    ),
    "interno": (500, "error_interno", "Ocurrio un error inesperado."),
}


async def consulta_fallida(request, exc: ConsultaFallida) -> JSONResponse:
    """503 si falló Gemini y 500 si falló el servicio; incluye trace_id para buscar el log."""
    estado, codigo, mensaje = FALLAS_DE_CONSULTA[exc.origen]
    logger.error(
        "consulta fallida en %s %s: origen=%s trace_id=%s",
        request.method,
        request.url.path,
        exc.origen,
        exc.trace_id,
    )
    return error(estado, codigo, mensaje, trace_id=exc.trace_id)


async def error_interno(request, exc: Exception) -> JSONResponse:
    """Registra el tipo de error internamente y responde mensaje genérico seguro (500)."""
    logger.error(
        "error interno en %s %s: %s",
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return error(500, "error_interno", "Ocurrio un error inesperado.")


def registrar(app) -> None:
    """Registra los manejadores de error unificados en la instancia FastAPI."""
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(ContratoIncumplido, error_contrato)
    app.add_exception_handler(ConsultaFallida, consulta_fallida)
    app.add_exception_handler(Exception, error_interno)
