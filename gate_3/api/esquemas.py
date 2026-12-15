"""Esquemas Pydantic de entrada y salida para la API de Cotizador_Admin."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ConsultaRequest(BaseModel):
    """Petición de consulta operativa sobre los manuales de Cotizador_Admin."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    pregunta: str = Field(
        description="Pregunta operativa en lenguaje natural sobre Cotizador_Admin",
        examples=["¿Cómo se calcula el margen de una cotización y qué pasa bajo el piso duro?"],
        min_length=3,
        max_length=500,
    )
    rol: Literal["asesor", "admin"] = Field(
        default="asesor",
        description="Rol autorizado del solicitante para control de acceso (RBAC)",
        examples=["asesor"],
    )


class TokensUso(BaseModel):
    """Conteo de tokens consumidos por la consulta."""

    input_tokens: int
    output_tokens: int
    total_tokens: int


class ConsultaResponse(BaseModel):
    """Respuesta estructurada del servicio RAG con trazabilidad y fuentes."""

    trace_id: str
    bloqueado: bool
    respuesta: str
    fuentes: list[str]
    tiempos_ms: dict[str, float]
    tiempo_total_ms: float
    tokens: TokensUso
    costo_usd: float


class HealthResponse(BaseModel):
    """Estado operativo del servicio e índice vectorial."""

    status: str
    servicio: str
    version: str
    indice_listo: bool
    entorno: str
    modelo: str
