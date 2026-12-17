"""Pruebas unitarias offline para el generador de docs/api.md (Bloque 45)."""

import os
from pathlib import Path
import sys

import pytest

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from api import generar_api_md as g


def test_curl_de_un_get():
    ej = {"metodo": "GET", "ruta": "/health"}
    assert g.curl(ej) == "curl -s http://127.0.0.1:8000/health"


def test_curl_de_un_post_lleva_cabecera_y_cuerpo():
    ej = {"metodo": "POST", "ruta": "/consultar", "json": {"a": "é"}}
    orden = g.curl(ej)
    assert "Content-Type: application/json" in orden
    assert "'{\"a\": \"é\"}'" in orden


def test_python_de_usa_httpx_y_formato_powershell():
    ej = {"metodo": "POST", "ruta": "/consultar", "json": {"pregunta": "hola", "rol": "asesor"}}
    orden = g.python_de(ej)
    assert "import httpx" in orden
    assert "httpx.request('POST', 'http://127.0.0.1:8000/consultar'" in orden


def test_regla_resume_longitud_enum_y_formato():
    assert g.regla({"minLength": 3, "maxLength": 500}) == "3 a 500 caracteres"
    assert "`asesor`" in g.regla({"enum": ["asesor", "admin"]})
    assert "PED" in g.regla({"pattern": "^PED-\\d{4}$"})
    assert g.regla({}) == "sin restriccion"


def test_comprobar_detecta_un_documento_viejo(tmp_path, monkeypatch):
    viejo = tmp_path / "api.md"
    viejo.write_text("# otra cosa", encoding="utf-8")
    monkeypatch.setattr(g, "SALIDA", viejo)
    assert g.main(["--comprobar"]) == 1


def test_comprobar_acepta_el_documento_nuevo(tmp_path, monkeypatch):
    nuevo = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", nuevo)
    assert g.main([]) == 0
    assert g.main(["--comprobar"]) == 0


def test_todas_las_operaciones_tienen_ejemplos():
    assert g.sin_ejemplos(g.app.openapi()) == []


def test_una_operacion_sin_ejemplos_se_nombra(monkeypatch):
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS[:1])
    faltan = g.sin_ejemplos(g.app.openapi())
    assert "POST /consultar" in faltan


def test_documento_incluye_guia_explicativa_y_catalogo_de_errores():
    texto = g.documento()
    assert "Como leer esta referencia y ejecutar las peticiones" in texto
    assert "Catalogo de codigos de error" in texto
    assert "TokensUso" in texto


def test_con_entorno_restaura_variables_incluso_ante_error(monkeypatch):
    monkeypatch.setenv("VAR_TEMP_API_MD", "original")
    with pytest.raises(RuntimeError):
        with g.con_entorno({"VAR_TEMP_API_MD": None, "VAR_NUEVA_API_MD": "1"}):
            assert "VAR_TEMP_API_MD" not in os.environ
            assert os.environ["VAR_NUEVA_API_MD"] == "1"
            raise RuntimeError("fallo simulado")
    assert os.environ["VAR_TEMP_API_MD"] == "original"
    assert "VAR_NUEVA_API_MD" not in os.environ


def test_normalizar_respuesta_estabiliza_solo_telemetria_efimera():
    bruta = {
        "trace_id": "trace-abc123",
        "bloqueado": False,
        "tiempos_ms": {"carga_indice": 12.5, "generacion": 4.2},
        "tiempo_total_ms": 16.7,
        "fuentes": ["descuentos-y-margen.md"],
    }
    norm = g.normalizar_respuesta(bruta)
    assert norm["trace_id"] == "trace-ejemplo"
    assert norm["tiempos_ms"] == {"carga_indice": 0.0, "generacion": 0.0}
    assert norm["tiempo_total_ms"] == 0.0
    assert norm["fuentes"] == ["descuentos-y-margen.md"]
    assert g.normalizar_respuesta(["lista"]) == ["lista"]


def test_condicion_formatea_variables_y_ausencias():
    assert g.condicion({"metodo": "GET", "ruta": "/health"}) is None
    frase = g.condicion({"entorno": {"RAG_SIMULADO": "true", "GEMINI_API_KEY": None}})
    assert "`RAG_SIMULADO=true`" in frase
    assert "sin `GEMINI_API_KEY`" in frase


def test_condicion_nombra_el_estado_declarado_del_indice():
    assert "con un indice construido en `indice/`" in g.condicion({"indice_en_disco": True})
    assert "sin un indice construido en `indice/`" in g.condicion({"indice_en_disco": False})


def test_los_ejemplos_de_estado_declaran_el_indice():
    """indice/ no esta en git: un ejemplo de /health que lo lea del disco cambia entre equipos."""
    de_estado = [ej for ej in g.EJEMPLOS if ej["ruta"] in ("/health", "/salud")]
    assert de_estado
    assert all(isinstance(ej.get("indice_en_disco"), bool) for ej in de_estado)


@pytest.mark.parametrize("hay_indice_real", [True, False])
def test_ejemplo_de_estado_no_depende_del_indice_real(tmp_path, monkeypatch, hay_indice_real):
    """Simula un equipo que ya indexo y un clon limpio: el ejemplo debe salir igual."""
    import api.main as modulo_main
    from fastapi.testclient import TestClient

    indice_real = tmp_path / "indice"
    if hay_indice_real:
        indice_real.mkdir()
        (indice_real / "chroma.sqlite3").write_bytes(b"x")
    monkeypatch.setattr(modulo_main, "CARPETA_INDICE", indice_real)
    cliente = TestClient(g.app)
    for declarado in (True, False):
        ej = {"metodo": "GET", "ruta": "/health", "indice_en_disco": declarado}
        estado, cuerpo = g.ejecutar(cliente, ej)
        assert estado == 200
        assert cuerpo["indice_listo"] is declarado
    assert modulo_main.CARPETA_INDICE == indice_real


def test_comprobar_falla_si_no_existe_el_archivo(tmp_path, monkeypatch):
    ausente = tmp_path / "no_existe.md"
    monkeypatch.setattr(g, "SALIDA", ausente)
    assert g.main(["--comprobar"]) == 1


def test_main_se_niega_a_escribir_si_falta_ejemplo(tmp_path, monkeypatch):
    salida = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", salida)
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS[:1])
    assert g.main([]) == 1
    assert not salida.exists()


def test_openapi_declara_error_respuesta_y_ejemplos_completos():
    spec = g.app.openapi()
    post_resps = spec["paths"]["/consultar"]["post"]["responses"]
    assert {"422", "500", "502", "503"} <= set(post_resps)
    catalogo = {codigo for codigo, *_ in g.CATALOGO_ERRORES}
    assert {"500", "502", "503"} <= catalogo
    assert "ErrorRespuesta" in spec["components"]["schemas"]
    for ej in g.EJEMPLOS:
        for campo in ("id", "titulo", "explicacion", "metodo", "ruta"):
            assert ej.get(campo), f"falta {campo} en {ej}"


def test_docs_api_md_en_disco_esta_al_dia():
    assert g.SALIDA.is_file()
    assert g.main(["--comprobar"]) == 0
