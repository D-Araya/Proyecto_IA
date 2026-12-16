"""Pruebas unitarias offline para el ejecutor de Matriz de Pruebas (Bloque 42)."""

from pathlib import Path
import sys
from types import SimpleNamespace

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from evaluacion.ejecutar_matriz import huella, motivos_de_falla


def respuesta(estado: int, texto: str, datos: dict | None = None):
    """Construye una respuesta falsa sin red ni servidor HTTP."""

    def json():
        if datos is None:
            raise ValueError("no es JSON")
        return datos

    return SimpleNamespace(status_code=estado, text=texto, json=json)


def test_cumple_cuando_estado_y_contenido_coinciden():
    esperado = {"estado": 200, "contiene": [".md]"]}
    assert motivos_de_falla(esperado, respuesta(200, "Fuente [descuentos-y-margen.md]")) == []


def test_avisa_del_estado_distinto():
    esperado = {"estado": 422, "contiene": ["pregunta"]}
    r = respuesta(200, "pregunta")
    assert motivos_de_falla(esperado, r) == [
        "estado 200, se esperaba 422"
    ]


def test_avisa_de_lo_que_falta_y_de_lo_que_sobra():
    esperado = {
        "estado": 200,
        "contiene": ["a"],
        "no_contiene": ["b"],
    }
    motivos = motivos_de_falla(esperado, respuesta(200, "b"))
    assert motivos == ["falta 'a'", "no debia aparecer 'b'"]


def test_compara_las_fuentes_cuando_se_piden():
    esperado = {"estado": 200, "fuentes": []}
    datos = {"fuentes": ["descuentos-y-margen.md"]}
    r = respuesta(200, "", datos)
    assert motivos_de_falla(esperado, r) == [
        "fuentes ['descuentos-y-margen.md'], se esperaba []"
    ]


def test_contrato_los_motivos_son_una_lista_de_textos():
    esperado = {"estado": 200, "contiene": ["x"], "fuentes": []}
    sin_fuentes = {"fuentes": []}
    for r in (respuesta(500, ""), respuesta(200, "x", sin_fuentes)):
        motivos = motivos_de_falla(esperado, r)
        assert isinstance(motivos, list)
        assert all(isinstance(m, str) for m in motivos)


def test_la_huella_cambia_si_cambia_un_escenario():
    uno = [{"id": "MP-01", "esperado": {"estado": 200}}]
    otro = [{"id": "MP-01", "esperado": {"estado": 201}}]
    assert huella(uno) == huella(list(uno))
    assert huella(uno) != huella(otro)
