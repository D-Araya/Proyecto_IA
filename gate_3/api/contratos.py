"""Contratos de integración entre componentes del servicio RAG (Bloque 39)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError


class ContratoIncumplido(Exception):
    """Se lanza cuando la salida de un componente no cumple el molde esperado."""


class ConsultaFallida(Exception):
    """El pipeline terminó en error controlado; ``origen`` dice si fue Gemini o un fallo propio."""

    def __init__(self, origen: str, trace_id: str):
        super().__init__(f"consulta {trace_id} fallida por error {origen}")
        self.origen = origen
        self.trace_id = trace_id


class MetadataDocumentoContrato(BaseModel):
    """Metadata mínima exigida a cada fragmento recuperado para citas y RBAC."""

    model_config = ConfigDict(extra="allow")

    fuente: str = Field(min_length=1)
    nivel_acceso: int = Field(ge=1, le=2)


class DocumentoContrato(BaseModel):
    """Molde compatible con langchain_core.documents.Document y diccionarios."""

    model_config = ConfigDict(from_attributes=True, extra="ignore")

    page_content: str = Field(min_length=1)
    metadata: MetadataDocumentoContrato


class AIMessageContrato(BaseModel):
    """Molde mínimo para la respuesta devuelta por el modelo de chat."""

    model_config = ConfigDict(from_attributes=True, extra="ignore")

    content: str | list[Any]


class TokensContrato(BaseModel):
    """Conteo de tokens esperado en la respuesta del pipeline RAG."""

    model_config = ConfigDict(extra="forbid")

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class ResultadoRAGContrato(BaseModel):
    """Contrato estricto entre src/servicio_rag.py y api/main.py."""

    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(min_length=1)
    bloqueado: bool
    respuesta: str = Field(min_length=1)
    fuentes: list[str]
    tiempos_ms: dict[str, float]
    tiempo_total_ms: float = Field(ge=0)
    tokens: TokensContrato
    costo_usd: float = Field(ge=0)
    auditoria: list[dict[str, Any]]
    error: Literal["servicio_externo", "interno"] | None = None


def exigir(tipo: Any, valor: Any, componente: str) -> None:
    """Valida que `valor` cumpla `tipo` o lanza ContratoIncumplido legible."""
    try:
        TypeAdapter(tipo).validate_python(valor)
    except ValidationError as error:
        problemas = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'valor'}: {err['msg']}"
            for err in error.errors()
        )
        raise ContratoIncumplido(
            f"{componente} no cumple con el contrato: {problemas}"
        ) from None
