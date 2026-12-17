"""Punto de entrada FastAPI para Cotizador_Admin (Bloque 35 / Gate 3)."""

from pathlib import Path
import sys

from fastapi import FastAPI

RUTA_GATE_3 = Path(__file__).resolve().parent.parent
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

try:
    from .contratos import ConsultaFallida, ResultadoRAGContrato, exigir
    from .errores import registrar
    from .esquemas import (
        ConsultaRequest,
        ConsultaResponse,
        ErrorRespuesta,
        HealthResponse,
        TokensUso,
    )
except ImportError:
    from contratos import ConsultaFallida, ResultadoRAGContrato, exigir
    from errores import registrar
    from esquemas import (
        ConsultaRequest,
        ConsultaResponse,
        ErrorRespuesta,
        HealthResponse,
        TokensUso,
    )

from src.config import entorno, estado_modelo, modo_simulado
from src.indexar import CARPETA_INDICE
from src.servicio_rag import responder_consulta

app = FastAPI(
    title="Cotizador_Admin RAG API",
    description=(
        "Servicio HTTP para consultar instructivos operativos de Cotizador_Admin "
        "(M&L Ingeniería Naval SpA) con citas verificables, defensa contra Prompt Injection, "
        "control de acceso asesor/admin y trazabilidad JSONL sin PII."
    ),
    version="0.1.0",
)

registrar(app)

ERRORES_CONSULTA = {
    422: {"model": ErrorRespuesta, "description": "Entrada invalida."},
    500: {"model": ErrorRespuesta, "description": "Fallo interno del servicio; trae trace_id para buscarlo en el log."},
    502: {"model": ErrorRespuesta, "description": "Un componente interno incumplio su contrato."},
    503: {"model": ErrorRespuesta, "description": "Google Gemini no respondio o rechazo la llamada; trae trace_id."},
}


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["sistema"],
    summary="Verificar estado del servicio",
)
def health() -> HealthResponse:
    """Confirma que la API responde y reporta estado del índice y configuración sin secretos."""
    indice_listo = CARPETA_INDICE.exists() and any(CARPETA_INDICE.iterdir())
    return HealthResponse(
        status="ok",
        servicio="Cotizador_Admin RAG API",
        version=app.version,
        indice_listo=indice_listo,
        entorno=entorno(),
        modelo=estado_modelo(),
    )


@app.get(
    "/salud",
    response_model=HealthResponse,
    tags=["sistema"],
    summary="Verificar estado del servicio (alias en español de /health)",
)
def salud() -> HealthResponse:
    """Alias de `GET /health` con el nombre que pide la rúbrica (R7); devuelve lo mismo.

    `/health` se mantiene como ruta principal porque la usan el `HEALTHCHECK` del
    `Dockerfile` y la condición `service_healthy` de `compose.yml`.
    """
    return health()


@app.post(
    "/consultar",
    response_model=ConsultaResponse,
    responses=ERRORES_CONSULTA,
    tags=["consultas"],
    summary="Consultar instructivos de Cotizador_Admin",
)
def consultar(datos: ConsultaRequest) -> ConsultaResponse:
    """Ejecuta el pipeline RAG seguro según el rol solicitado y retorna citas y métricas."""
    resultado = responder_consulta(
        pregunta=datos.pregunta,
        rol=datos.rol,
        simulado=modo_simulado(),
    )
    exigir(ResultadoRAGContrato, resultado, "servicio_rag.responder_consulta")
    if resultado.get("error"):
        raise ConsultaFallida(resultado["error"], resultado["trace_id"])
    tokens = resultado["tokens"]
    return ConsultaResponse(
        trace_id=resultado["trace_id"],
        bloqueado=resultado["bloqueado"],
        respuesta=resultado["respuesta"],
        fuentes=resultado["fuentes"],
        tiempos_ms=resultado["tiempos_ms"],
        tiempo_total_ms=resultado["tiempo_total_ms"],
        tokens=TokensUso(**tokens),
        costo_usd=resultado["costo_usd"],
    )
