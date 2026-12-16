"""Diagnóstico etapa por etapa de la cadena RAG de Cotizador_Admin (Bloque 40).

Inspecciona cada transición del pipeline sin levantar FastAPI ni servidor HTTP:
  1. validar_pregunta (Capa 3 directa)
  2. cargar_o_crear_indice (Chroma persistente real o simulado)
  3. _recuperar_con_rol + contrato list[DocumentoContrato]
  4. filtrar_documentos_por_rol (RBAC asesor vs admin)
  5. filtrar_documentos_sospechosos (Capa 3 indirecta)
  6. formatear_contexto + construir_mensajes (Capas 1 y 2)
  7. obtener_modelo.invoke + contrato AIMessageContrato (simulado por defecto; --real usa Gemini)

Uso:
    python diagnostico.py "¿Cómo se calcula el margen?"
    python diagnostico.py --rol admin "¿Quién aprueba excepciones en PENDING_APPROVAL?"
    python diagnostico.py --real "¿Cómo se calcula el margen?"
"""

import argparse
from pathlib import Path
import sys

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))

from dotenv import load_dotenv

from api.contratos import AIMessageContrato, DocumentoContrato, exigir
from src.indexar import (
    CARPETA_INDICE,
    CARPETA_INDICE_SIMULADO,
    cargar_o_crear_indice,
    formatear_contexto,
)
from src.seguridad import (
    construir_mensajes,
    filtrar_documentos_por_rol,
    filtrar_documentos_sospechosos,
    validar_pregunta,
)
from src.servicio_rag import _recuperar_con_rol, normalizar_texto_respuesta, obtener_modelo


def forma(valor) -> str:
    """Resume el tipo y estructura del valor intermedio de una etapa."""
    if isinstance(valor, tuple):
        return f"tuple({', '.join(forma(v) for v in valor)})"
    if isinstance(valor, list):
        if not valor:
            return "lista de 0 elemento(s)"
        primero = type(valor[0]).__name__
        return f"lista de {len(valor)} {primero}(s)"
    if isinstance(valor, str):
        resumen = valor.replace("\n", " ")[:60]
        return f"str({len(valor)} chars): {resumen!r}"
    if hasattr(valor, "content"):
        return f"{type(valor).__name__}(content={len(str(valor.content))} chars)"
    return f"{type(valor).__name__}: {str(valor)[:60]!r}"


def paso(nombre: str, funcion, *args, **kwargs):
    """Ejecuta una etapa aislada e imprime su salida o falla con el detalle exacto."""
    try:
        resultado = funcion(*args, **kwargs)
    except Exception as error:
        print(f"FALLA {nombre} -> {type(error).__name__}: {error}")
        raise SystemExit(1)
    print(f"ok    {nombre:<32} -> {forma(resultado)}")
    return resultado


def diagnosticar(pregunta: str, rol: str = "asesor", simulado: bool = True) -> None:
    """Recorre paso a paso las etapas del pipeline RAG e imprime la forma de cada salida."""
    print(f"Diagnóstico Cotizador_Admin | rol={rol} | modo={'simulado' if simulado else 'real'}")

    try:
        paso("1. validar_pregunta", validar_pregunta, pregunta)
    except SystemExit:
        print("Nota: Capa 3 detectó inyección directa en la pregunta; corte esperado en producción.")
        raise

    ruta_db = CARPETA_INDICE_SIMULADO if simulado else CARPETA_INDICE
    vectorstore, estado = paso(
        "2. cargar_o_crear_indice",
        cargar_o_crear_indice,
        persist_directory=ruta_db,
        simulado=simulado,
    )
    print(f"      estado_indice={estado} | ruta={ruta_db}")

    docs_crudos = paso("3. _recuperar_con_rol", _recuperar_con_rol, vectorstore, pregunta, rol=rol, k=4)
    paso("3b. exigir(DocumentoContrato)", exigir, list[DocumentoContrato], docs_crudos, "retriever.invoke")

    autorizados, restringidos = paso("4. filtrar_documentos_por_rol", filtrar_documentos_por_rol, docs_crudos, rol=rol)
    print(f"      autorizados={len(autorizados)} | restringidos={len(restringidos)}")

    limpios, descartados = paso("5. filtrar_docs_sospechosos", filtrar_documentos_sospechosos, autorizados)
    print(f"      limpios={len(limpios)} | descartados={len(descartados)}")
    if not limpios:
        print("      corte seguro: 0 fragmentos confiables -> RESPUESTA_SIN_CONTEXTO")
        return

    contexto, fuentes = paso("6. formatear_contexto", formatear_contexto, limpios)
    print(f"      fuentes_candidatas={fuentes}")
    mensajes = paso("6b. construir_mensajes", construir_mensajes, pregunta=pregunta, contexto=contexto)

    modelo = obtener_modelo(simulado=simulado)
    respuesta_ai = paso("7. modelo.invoke", modelo.invoke, mensajes)
    paso("7b. exigir(AIMessageContrato)", exigir, AIMessageContrato, respuesta_ai, "llm.invoke")

    texto = normalizar_texto_respuesta(
        respuesta_ai["content"] if isinstance(respuesta_ai, dict) else respuesta_ai.content
    )
    print(f"\nRespuesta ({len(texto)} chars):\n{texto}")


def main() -> int:
    load_dotenv(RAIZ_GATE_3 / ".env")
    parser = argparse.ArgumentParser(description="Diagnóstico etapa por etapa de Cotizador_Admin.")
    parser.add_argument("pregunta", nargs="*", default=["¿Cómo se calcula el margen de una cotización?"])
    parser.add_argument("--rol", choices=("asesor", "admin"), default="asesor")
    parser.add_argument(
        "--real",
        action="store_true",
        help="Usa índice Chroma real y Gemini (consume cuota). Por defecto usa modo simulado sin red.",
    )
    args = parser.parse_args()
    pregunta = " ".join(args.pregunta).strip() or "¿Cómo se calcula el margen de una cotización?"

    diagnosticar(pregunta=pregunta, rol=args.rol, simulado=not args.real)
    return 0


if __name__ == "__main__":
    sys.exit(main())
