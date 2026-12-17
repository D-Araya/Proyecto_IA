"""Configuración común de pytest para gate_3.

Ninguna prueba escribe en ``logs/rag.jsonl``: ese archivo es el registro de
observabilidad del servicio (R12) y también lo escribe el contenedor ``api`` por
el volumen ``./logs``. Si las pruebas escriben ahí al mismo tiempo, las líneas se
mezclan y algunas quedan cortadas.
"""

from pathlib import Path
import sys

import pytest

RUTA_GATE_3 = Path(__file__).resolve().parents[1]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from src.logs import configurar_logger, logger


@pytest.fixture(autouse=True)
def registro_jsonl(tmp_path):
    """Redirige el logger ``gate3_rag`` a un JSONL temporal durante cada prueba.

    Devuelve la ruta del archivo, para las pruebas que leen lo que se registró.
    Al terminar cierra el archivo temporal y restaura los manejadores originales.
    """
    anteriores = logger.handlers[:]
    ruta = tmp_path / "rag.jsonl"
    configurar_logger(nombre=logger.name, ruta_archivo=ruta, emitir_consola=False)
    try:
        yield ruta
    finally:
        for manejador in logger.handlers:
            manejador.close()
        logger.handlers = anteriores
