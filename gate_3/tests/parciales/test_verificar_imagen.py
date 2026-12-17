"""La imagen por omisión de ``herramientas/verificar_imagen.py`` sale de ``compose.yml``.

Antes estaba escrita a mano como ``cotizador-admin:0.1`` y, cuando ``compose.yml`` pasó a
``cotizador-admin/api:0.2``, el verificador sin argumentos daba 0 de 6 porque la imagen
no existía. Estas pruebas no usan Docker.
"""

from pathlib import Path
import sys

import pytest

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from herramientas import verificar_imagen as v

COMPOSE_DE_PRUEBA = """name: prueba

services:
  interfaz:
    build: ./interfaz
    image: equipo/interfaz:1.0

  api:
    build: .
    image: equipo/api:9.9
    environment:
      RAG_SIMULADO: ${RAG_SIMULADO:-false}
"""


def test_sin_argumentos_usa_la_imagen_de_api_en_compose():
    compose = (RUTA_GATE_3 / "compose.yml").read_text(encoding="utf-8")
    imagen = v.argumentos([]).imagen
    assert f"    image: {imagen}\n" in compose.split("\n  interfaz:")[0]
    assert imagen == "cotizador-admin/api:0.2"


def test_la_imagen_indicada_tiene_prioridad():
    assert v.argumentos(["otra/imagen:1"]).imagen == "otra/imagen:1"
    assert v.argumentos(["otra/imagen:1", "--con-env"]).con_env is True


def test_toma_la_imagen_de_api_y_no_la_de_otro_servicio(tmp_path):
    ruta = tmp_path / "compose.yml"
    ruta.write_text(COMPOSE_DE_PRUEBA, encoding="utf-8")
    assert v.imagen_de_compose(ruta) == "equipo/api:9.9"


def test_falla_claro_si_api_no_declara_imagen(tmp_path):
    ruta = tmp_path / "compose.yml"
    ruta.write_text(COMPOSE_DE_PRUEBA.replace("    image: equipo/api:9.9\n", ""), encoding="utf-8")
    with pytest.raises(ValueError, match="servicio api"):
        v.imagen_de_compose(ruta)


def test_lee_la_imagen_de_cualquier_servicio(tmp_path):
    ruta = tmp_path / "compose.yml"
    ruta.write_text(COMPOSE_DE_PRUEBA, encoding="utf-8")
    assert v.imagen_de_compose(ruta, servicio="interfaz") == "equipo/interfaz:1.0"
    with pytest.raises(ValueError, match="servicio otro"):
        v.imagen_de_compose(ruta, servicio="otro")


def test_el_registro_nombra_las_imagenes_de_compose(tmp_path, monkeypatch):
    """registrar_ejecucion.py ya no escribe las etiquetas a mano: si compose.yml cambia, el registro también."""
    from auditoria import registrar_ejecucion as re_doc

    ruta = tmp_path / "compose.yml"
    ruta.write_text(COMPOSE_DE_PRUEBA, encoding="utf-8")
    monkeypatch.setattr(re_doc, "imagen_de_compose", lambda servicio: v.imagen_de_compose(ruta, servicio))

    detalles = {nombre: detalle for nombre, _, detalle in re_doc.detectar_componentes([])}
    assert detalles["Interfaz web"].startswith("contenedor equipo/interfaz:1.0 ")
    assert detalles["API HTTP"].startswith("contenedor equipo/api:9.9 ")


def test_el_registro_usa_hoy_las_imagenes_reales_de_compose():
    from auditoria import registrar_ejecucion as re_doc

    detalles = {nombre: detalle for nombre, _, detalle in re_doc.detectar_componentes([])}
    assert v.imagen_de_compose(servicio="api") in detalles["API HTTP"]
    assert v.imagen_de_compose(servicio="interfaz") in detalles["Interfaz web"]
