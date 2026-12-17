"""Qué responde ``POST /consultar`` cuando falla Google Gemini o el propio servicio.

Antes, cualquier excepción del pipeline terminaba en ``502 contrato_incumplido``:
el resultado de error traía un campo que ``ResultadoRAGContrato`` no aceptaba.
Ahora:

- falla de Gemini (tiempo agotado, red, rechazo de la API, en el chat o en los
  embeddings) -> ``503 servicio_no_disponible`` con ``trace_id``;
- falla propia del servicio -> ``500 error_interno`` con ``trace_id``;
- un contrato interno roto sigue siendo ``502`` (``test_parciales.py``).

Las excepciones que se lanzan son las clases reales del SDK de Google, de
LangChain y de httpx. No usan red ni Gemini: el índice es ``indice_simulado/``.
"""

import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from google.genai.errors import ClientError, ServerError
import httpx
from langchain_google_genai._common import GoogleGenerativeAIError
from langchain_google_genai.chat_models import GoogleRateLimitError
import pytest

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from api.main import app
import src.servicio_rag as servicio_rag

PREGUNTA = {"pregunta": "Como se calcula el margen de una cotizacion?", "rol": "asesor"}
SECRETO_DEL_ERROR = "detalle-interno-que-no-debe-salir"


def lineas(ruta: Path) -> list[dict]:
    """Eventos JSON escritos en el log temporal de la prueba."""
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]


class ModeloQueFalla:
    """Doble del modelo: su ``invoke`` lanza la excepción indicada."""

    def __init__(self, excepcion: BaseException):
        self.excepcion = excepcion

    def invoke(self, *args, **kwargs):
        raise self.excepcion


class VectorStoreQueFalla:
    """Doble de Chroma cuya búsqueda falla al pedir el embedding de la pregunta."""

    def __init__(self, excepcion: BaseException):
        self.excepcion = excepcion

    def similarity_search(self, *args, **kwargs):
        raise self.excepcion


def timeout_envuelto() -> RuntimeError:
    """Un error genérico cuya causa (``raise ... from``) es un tiempo agotado de httpx."""
    try:
        raise httpx.ReadTimeout(SECRETO_DEL_ERROR)
    except httpx.ReadTimeout as causa:
        try:
            raise RuntimeError(SECRETO_DEL_ERROR) from causa
        except RuntimeError as envuelto:
            return envuelto


FALLAS_DE_GEMINI = {
    "tiempo_agotado": httpx.ReadTimeout(SECRETO_DEL_ERROR),
    "sin_conexion": httpx.ConnectError(SECRETO_DEL_ERROR),
    "servidor_google_503": ServerError(503, {"error": {"code": 503, "message": SECRETO_DEL_ERROR}}),
    "clave_rechazada_400": ClientError(400, {"error": {"code": 400, "message": SECRETO_DEL_ERROR}}),
    "cuota_langchain": GoogleRateLimitError(SECRETO_DEL_ERROR),
    "timeout_envuelto": timeout_envuelto(),
}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("RAG_SIMULADO", "true")
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("excepcion", FALLAS_DE_GEMINI.values(), ids=FALLAS_DE_GEMINI.keys())
def test_falla_de_gemini_al_generar_responde_503(cliente, monkeypatch, registro_jsonl, excepcion):
    monkeypatch.setattr(servicio_rag, "obtener_modelo", lambda simulado=False: ModeloQueFalla(excepcion))

    r = cliente.post("/consultar", json=PREGUNTA)

    assert r.status_code == 503
    cuerpo = r.json()
    assert cuerpo["codigo"] == "servicio_no_disponible"
    assert cuerpo["trace_id"].startswith("trace-")
    assert SECRETO_DEL_ERROR not in r.text

    eventos = lineas(registro_jsonl)
    del_trace = [e for e in eventos if e.get("trace_id") == cuerpo["trace_id"]]
    errores = [e for e in del_trace if e["evento"] == "error_pipeline"]
    cierres = [e for e in del_trace if e["evento"] == "consulta_completada"]
    assert [e["origen"] for e in errores] == ["servicio_externo"]
    assert [e["estado"] for e in cierres] == ["error"]
    assert "generacion" in cierres[0]["tiempos_ms"]
    assert SECRETO_DEL_ERROR not in registro_jsonl.read_text(encoding="utf-8")


def test_falla_de_embeddings_al_recuperar_tambien_responde_503(cliente, monkeypatch, registro_jsonl):
    """La pregunta se convierte en vector con gemini-embedding-001: también es Gemini."""
    roto = VectorStoreQueFalla(GoogleGenerativeAIError(SECRETO_DEL_ERROR))
    monkeypatch.setattr(servicio_rag, "cargar_o_crear_indice", lambda **kw: (roto, "indice_reutilizado"))

    r = cliente.post("/consultar", json=PREGUNTA)

    assert r.status_code == 503
    assert r.json()["codigo"] == "servicio_no_disponible"
    cierre = [e for e in lineas(registro_jsonl) if e["evento"] == "consulta_completada"]
    assert [c["estado"] for c in cierre] == ["error"]
    assert "generacion" not in cierre[0]["tiempos_ms"]


def test_falla_propia_del_servicio_responde_500_con_trace_id(cliente, monkeypatch, registro_jsonl):
    """Un error de programación no es culpa de Gemini: 500, no 503 ni 502."""
    monkeypatch.setattr(
        servicio_rag,
        "obtener_modelo",
        lambda simulado=False: ModeloQueFalla(KeyError(SECRETO_DEL_ERROR)),
    )

    r = cliente.post("/consultar", json=PREGUNTA)

    assert r.status_code == 500
    cuerpo = r.json()
    assert cuerpo["codigo"] == "error_interno"
    assert cuerpo["trace_id"].startswith("trace-")
    assert SECRETO_DEL_ERROR not in r.text
    errores = [e for e in lineas(registro_jsonl) if e["evento"] == "error_pipeline"]
    assert [(e["origen"], e["tipo_error"]) for e in errores] == [("interno", "KeyError")]


def test_consulta_normal_sigue_respondiendo_200_sin_campo_error(cliente):
    r = cliente.post("/consultar", json=PREGUNTA)

    assert r.status_code == 200
    assert "error" not in r.json()


@pytest.mark.parametrize(
    "excepcion, origen",
    [
        (httpx.ReadTimeout("x"), "servicio_externo"),
        (TimeoutError("x"), "servicio_externo"),
        (ServerError(500, {"error": {"code": 500}}), "servicio_externo"),
        (timeout_envuelto(), "servicio_externo"),
        (ValueError("x"), "interno"),
        (RuntimeError("x"), "interno"),
    ],
    ids=["httpx", "timeout", "sdk_google", "causa_httpx", "valor", "runtime"],
)
def test_origen_del_error(excepcion, origen):
    assert servicio_rag.origen_del_error(excepcion) == origen
