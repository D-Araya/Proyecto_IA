"""Pruebas unitarias offline para el generador y verificador del Bloque 41."""

from pathlib import Path
import sys

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from auditoria import buscar_secretos
from auditoria import registrar_ejecucion as re_doc
from auditoria import verificar_registro as vr
from evaluacion.escenarios import ESCENARIOS


def _tabla_escenarios_ejemplo() -> str:
    """Construye una tabla válida con todos los escenarios actuales en estado pasa."""
    filas = ["| Escenario | Categoría | Resultado |", "|---|---|---|"]
    for e in ESCENARIOS:
        filas.append(f"| {e['id']} | {e['categoria']} | pasa |")
    return "\n".join(filas)


def _registro_valido(modo_llm: str = "real") -> str:
    total = len(ESCENARIOS)
    return (
        "# Registro de ejecución\n\n"
        "<!-- AUTO:INICIO -->\n"
        "## Ejecución\n\n"
        "| Campo | Valor |\n"
        "|---|---|\n"
        "| Fecha (UTC) | 2026-12-16 02:00:00 |\n"
        "| Commit del código | 1bc79f6 (sin cambios) |\n"
        "| Python | 3.13.3 |\n"
        "| Imágenes | cotizador-admin/api:0.2 (healthy) |\n\n"
        "## Componentes\n\n"
        "| Componente | Modo | Detalle |\n"
        "|---|---|---|\n"
        f"| Modelo LLM | {modo_llm} | detalle de prueba |\n\n"
        "## Resultados\n\n"
        f"- Escenarios: {total} de {total} cumplidos (por la interfaz).\n"
        "- Pruebas automáticas: 9 pasan, 0 fallan.\n\n"
        f"{_tabla_escenarios_ejemplo()}\n"
        "<!-- AUTO:FIN -->\n\n"
        "## Qué se observó\n\n"
        "Todas las respuestas de los instructivos llegaron con citas verificables en el primer intento.\n\n"
        "## Qué no se probó\n\n"
        "No se ejecutaron pruebas de carga concurrente con múltiples asesores simultáneos en Compose.\n\n"
        "## Siguiente paso\n\n"
        "Agregar casos de borde adicionales sobre entradas ambiguas y validar nuevamente el registro.\n"
    )


def test_buscar_secretos_detecta_y_no_marca_ejemplo_limpio():
    assert buscar_secretos.buscar_en_texto("Texto normal con GEMINI_MODEL sin valor asignado") == []
    muestra = "NOMBRE_KEY" + "=" + "valor_secreto_prueba"
    hallazgos = buscar_secretos.buscar_en_texto(muestra)
    assert len(hallazgos) == 1
    assert buscar_secretos.escanear_proyecto() == []


def test_armar_conserva_secciones_manuales():
    inicial = re_doc.armar("## Ejecución\n\nPrimera corrida", "")
    assert "<!-- AUTO:INICIO -->" in inicial
    assert "[COMPLETAR]" in inicial

    personalizado = inicial.replace(
        "[COMPLETAR] Lo que viste al ejecutar y que las cifras no dicen.",
        "Observación manual escrita por el equipo que debe conservarse intacta.",
    )
    regenerado = re_doc.armar("## Ejecución\n\nSegunda corrida", personalizado)
    assert "Segunda corrida" in regenerado
    assert "Primera corrida" not in regenerado
    assert "Observación manual escrita por el equipo que debe conservarse intacta." in regenerado


def test_verificador_valida_estructura_cifras_respaldos_y_secretos():
    texto_ok = _registro_valido()
    assert vr.estructura(texto_ok)[0] is True
    assert vr.manual_completo(texto_ok)[0] is True
    assert vr.cifras_coherentes(texto_ok)[0] is True
    assert vr.respaldos_declarados(texto_ok)[0] is True

    con_completar = texto_ok.replace(
        "Todas las respuestas de los instructivos llegaron con citas verificables en el primer intento.",
        "[COMPLETAR] pendiente",
    )
    assert vr.manual_completo(con_completar)[0] is False

    con_respaldo = _registro_valido(modo_llm="respaldo")
    assert vr.respaldos_declarados(con_respaldo)[0] is False

    con_secreto = texto_ok + "\nCLAVE_PRUEBA_KEY" + "=" + "valor123\n"
    assert re_doc.con_forma_de_secreto(con_secreto) is True
