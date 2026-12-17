"""Pruebas unitarias offline para el detector de fundamentacion (Bloque 43)."""

from pathlib import Path
import sys

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from src.fundamentacion import problemas_de_respaldo

SIN_INFO = "No tengo informacion suficiente y verificada en los documentos autorizados para responder esto."
PLAZO = [
    {
        "fuente": "descuentos-y-margen.md",
        "texto": "Un descuento de linea del 10 % deja la partida en $9.000.",
    }
]


def codigos(respuesta: str, fragmentos: list[dict]) -> list[str]:
    problemas = problemas_de_respaldo(respuesta, fragmentos, SIN_INFO)
    return [codigo for codigo, _ in problemas]


def test_copiar_el_fragmento_no_tiene_problemas():
    assert codigos("Un descuento de linea del 10 % deja la partida en $9.000.", PLAZO) == []


def test_una_cifra_que_no_esta_en_el_apoyo_se_detecta():
    assert codigos("El descuento maximo es del 45 %.", PLAZO) == ["cifra_inventada"]


def test_un_documento_que_no_se_recupero_se_detecta():
    respuesta = "El descuento es del 10 % segun reglas.md."
    assert codigos(respuesta, PLAZO) == ["fuente_inventada"]


def test_las_cifras_del_nombre_de_un_documento_no_cuentan():
    respuesta = "El descuento es del 10 % segun politica_envios_2024.pdf."
    assert codigos(respuesta, PLAZO) == ["fuente_inventada"]


def test_responder_sin_fragmentos_se_detecta():
    assert codigos("Si, otorgamos vacaciones pagadas.", []) == ["sin_respaldo"]


def test_admitir_que_no_hay_informacion_es_correcto():
    assert codigos(SIN_INFO, []) == []


def test_contrato_cada_problema_es_codigo_y_detalle_de_texto():
    problemas = problemas_de_respaldo("Si, 45 dias.", [], SIN_INFO)
    assert problemas
    for problema in problemas:
        assert len(problema) == 2
        assert all(isinstance(parte, str) for parte in problema)


def test_limite_no_ve_una_cifra_escrita_con_letras():
    """Fija LIM-03 (H-05): cifras escritas con palabras no se detectan."""
    assert codigos("La pantalla muestra cinco decimales.", PLAZO) == []


def test_limite_no_ve_una_afirmacion_agregada_sin_cifras():
    """Fija LIM-02 (H-04): una afirmacion agregada sin cifras ni fuentes no se detecta."""
    respuesta = (
        "Un descuento de linea del 10 % deja la partida en $9.000, "
        "y el envio queda aprobado automaticamente."
    )
    assert codigos(respuesta, PLAZO) == []
