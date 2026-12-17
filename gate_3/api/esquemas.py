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

    input_tokens: int = Field(description="Tokens enviados en el prompt y contexto")
    output_tokens: int = Field(description="Tokens generados en la respuesta")
    total_tokens: int = Field(description="Suma total de tokens consumidos")


class ConsultaResponse(BaseModel):
    """Respuesta estructurada del servicio RAG con trazabilidad y fuentes."""

    trace_id: str = Field(description="Identificador unico de traza por consulta")
    bloqueado: bool = Field(description="Indica si la consulta fue bloqueada por seguridad")
    respuesta: str = Field(description="Texto de respuesta o mensaje controlado del sistema")
    fuentes: list[str] = Field(description="Lista de archivos fuente de corpus/ que respaldan la respuesta")
    tiempos_ms: dict[str, float] = Field(description="Latencia en milisegundos desglosada por etapa")
    tiempo_total_ms: float = Field(description="Tiempo total de procesamiento en milisegundos")
    tokens: TokensUso = Field(description="Desglose de tokens consumidos en la consulta")
    costo_usd: float = Field(description="Costo estimado en USD de la invocacion al modelo")


class HealthResponse(BaseModel):
    """Estado operativo del servicio e índice vectorial."""

    status: str = Field(description="Estado general del servicio (ok si responde)")
    servicio: str = Field(description="Nombre identificador de la API")
    version: str = Field(description="Version declarada del servicio FastAPI")
    indice_listo: bool = Field(description="Indica si existe un indice vectorial persistido en disco")
    entorno: str = Field(description="Valor de la variable ENTORNO (desarrollo o produccion)")
    modelo: str = Field(description="Estado de clave API: configurado o sin clave")


class CampoError(BaseModel):
    """Detalle puntual de un campo inválido en errores 422."""

    campo: str = Field(description="Nombre del campo que incumplio la validacion")
    problema: str = Field(description="Motivo de validacion reportado por Pydantic")


class ErrorRespuesta(BaseModel):
    """Molde único para todas las respuestas de error HTTP de la API."""

    codigo: str = Field(description="Codigo estable del error (entrada_invalida, no_encontrado, etc.)")
    mensaje: str = Field(description="Descripcion legible del error sin exponer secretos ni PII")
    campos: list[CampoError] | None = Field(
        default=None,
        description="Lista opcional de campos invalidos (presente en errores 422)",
    )
    trace_id: str | None = Field(
        default=None,
        description="Identificador de la consulta en logs/rag.jsonl (presente en errores 500 y 503 de /consultar)",
    )
