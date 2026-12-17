"""Un archivo de log por escritor y ``ts`` en UTC (docs/incidentes_log_rag_jsonl.md).

El contenedor ``api`` tiene ``logs/rag.jsonl`` abierto todo el tiempo y escribe en la
posición donde él cree que termina el archivo: si un script del equipo escribe en el
mismo archivo, el contenedor le escribe encima. Por eso:

- sin ``RAG_LOG_ARCHIVO``, el log va a ``logs/rag_local.jsonl``;
- ``compose.yml`` y el ``Dockerfile`` fijan ``/app/logs/rag.jsonl`` para el contenedor;
- ``ts`` va en UTC en los dos lados.
"""

import json
import logging
from pathlib import Path
import re
import sys
import time

import pytest

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from src import logs


def test_sin_variable_el_log_va_al_archivo_local(monkeypatch):
    monkeypatch.delenv("RAG_LOG_ARCHIVO", raising=False)
    assert logs.archivo_log_por_defecto() == logs.CARPETA_LOGS / "rag_local.jsonl"


@pytest.mark.parametrize("valor", ["", "   "])
def test_variable_vacia_tambien_va_al_archivo_local(monkeypatch, valor):
    """`.env.example` trae RAG_LOG_ARCHIVO vacía: no debe mandar el log a ninguna otra parte."""
    monkeypatch.setenv("RAG_LOG_ARCHIVO", valor)
    assert logs.archivo_log_por_defecto() == logs.ARCHIVO_LOG_LOCAL


def test_variable_con_valor_manda_el_log_ahi(monkeypatch, tmp_path):
    destino = tmp_path / "otro" / "registro.jsonl"
    monkeypatch.setenv("RAG_LOG_ARCHIVO", str(destino))
    nombre = "prueba_archivo_log"
    log = logs.configurar_logger(nombre=nombre, emitir_consola=False)
    try:
        log.info("hola")
    finally:
        for manejador in log.handlers:
            manejador.close()
        log.handlers = []
    linea = json.loads(destino.read_text(encoding="utf-8"))
    assert linea["evento"] == "hola"


def test_el_archivo_local_y_el_del_contenedor_son_distintos():
    assert logs.ARCHIVO_LOG_LOCAL != logs.ARCHIVO_LOG_CONTENEDOR
    assert logs.ARCHIVO_LOG_LOCAL.parent == logs.ARCHIVO_LOG_CONTENEDOR.parent == logs.CARPETA_LOGS


def test_compose_fija_el_archivo_del_contenedor_sin_tomarlo_de_env():
    """El contenedor escribe en /app/logs/rag.jsonl, que es logs/rag.jsonl del equipo."""
    compose = (RUTA_GATE_3 / "compose.yml").read_text(encoding="utf-8")
    servicio_api = compose.split("\n  interfaz:")[0]
    assert re.search(r"^\s+RAG_LOG_ARCHIVO: /app/logs/rag\.jsonl\s*$", servicio_api, re.M)
    assert "- ./logs:/app/logs" in servicio_api
    assert logs.ARCHIVO_LOG_CONTENEDOR == logs.CARPETA_LOGS / "rag.jsonl"


def test_dockerfile_fija_el_archivo_del_contenedor():
    dockerfile = (RUTA_GATE_3 / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"RAG_LOG_ARCHIVO=/app/logs/rag\.jsonl", dockerfile)


def test_ts_va_en_utc_con_z():
    registro = logging.LogRecord("x", logging.INFO, __file__, 1, "evento", None, None)
    registro.created = 1_800_000_000.0  # 2027-01-15T08:00:00Z
    linea = json.loads(logs.JsonFormatter().format(registro))
    assert linea["ts"] == time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(1_800_000_000))
    assert linea["ts"] == "2027-01-15T08:00:00Z"
