"""Servicio RAG modular de Cotizador_Admin para Gate 3."""

from datetime import datetime, timezone
import json
import logging
import os
import sys
from typing import Any

from dotenv import load_dotenv
from google.genai.errors import APIError as ErrorApiGenai
import httpx
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI

try:
    # Base de los errores que el chat y los embeddings de LangChain lanzan al fallar Gemini.
    from langchain_google_genai._common import GoogleGenerativeAIError
except ImportError:  # el módulo es privado: si cambia de lugar, se cubre por su causa
    GoogleGenerativeAIError = ErrorApiGenai

try:
    from .fundamentacion import problemas_de_respaldo
    from .indexar import (
        CARPETA_INDICE,
        CARPETA_INDICE_SIMULADO,
        RUTA_GATE_3,
        cargar_o_crear_indice,
        formatear_contexto,
    )
    from .logs import (
        calcular_costo_usd,
        extraer_uso_tokens,
        generar_huella,
        medir_etapa,
        nuevo_trace_id,
        registrar_evento,
        trace_id_var,
    )
    from .seguridad import (
        PROMPT_SYSTEM,
        PROMPT_TEMPLATE,
        IntentoDeInyeccionError,
        filtrar_documentos_por_rol,
        filtrar_documentos_sospechosos,
        limpiar_salida,
        validar_pregunta,
        validar_rol,
    )
except ImportError:
    from fundamentacion import problemas_de_respaldo
    from indexar import (
        CARPETA_INDICE,
        CARPETA_INDICE_SIMULADO,
        RUTA_GATE_3,
        cargar_o_crear_indice,
        formatear_contexto,
    )
    from logs import (
        calcular_costo_usd,
        extraer_uso_tokens,
        generar_huella,
        medir_etapa,
        nuevo_trace_id,
        registrar_evento,
        trace_id_var,
    )
    from seguridad import (
        PROMPT_SYSTEM,
        PROMPT_TEMPLATE,
        IntentoDeInyeccionError,
        filtrar_documentos_por_rol,
        filtrar_documentos_sospechosos,
        limpiar_salida,
        validar_pregunta,
        validar_rol,
    )

if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from api.contratos import (
    AIMessageContrato,
    ContratoIncumplido,
    DocumentoContrato,
    exigir,
)

load_dotenv(RUTA_GATE_3 / ".env")

RESPUESTA_SIN_CONTEXTO = (
    "No tengo informacion suficiente y verificada en los documentos autorizados para responder esto."
)
RESPUESTA_BLOQUEADA = (
    "Consulta bloqueada por seguridad: se detecto un posible intento de inyeccion de prompt."
)


def normalizar_texto_respuesta(contenido: Any) -> str:
    """Extrae texto plano desde str o bloques estructurados devueltos por el modelo."""
    if isinstance(contenido, str):
        return contenido.strip()
    if isinstance(contenido, list):
        partes = []
        for bloque in contenido:
            if isinstance(bloque, dict) and bloque.get("type") == "text":
                partes.append(bloque.get("text", ""))
            elif isinstance(bloque, str):
                partes.append(bloque)
        return "\n".join(p for p in partes if p).strip()
    return str(contenido).strip()


class ModeloSimuladoCitador:
    """Modelo local determinista para pruebas/demo sin clave de API ni gasto de tokens."""

    def invoke(self, mensajes: list) -> AIMessage:
        contenido_usuario = mensajes[-1].content if mensajes else ""
        fuentes = []
        for linea in contenido_usuario.splitlines():
            if linea.startswith("[") and "(Fuente: " in linea:
                parte = linea.split("(Fuente: ", 1)[1].split(" |", 1)[0].strip()
                if parte and parte not in fuentes:
                    fuentes.append(parte)

        fuente_principal = fuentes[0] if fuentes else "corpus"
        extracto = ""
        for linea in contenido_usuario.splitlines():
            if (
                linea.strip()
                and not linea.startswith("[")
                and not linea.startswith("<")
                and not linea.startswith("Pregunta:")
                and not linea.startswith("Responde")
                and not linea.startswith("Todo lo")
                and not linea.startswith("Incluso")
            ):
                extracto = linea.strip()
                break

        texto = (
            f"De acuerdo con [{fuente_principal}]: {extracto[:220]} "
            f"(Fuentes: {', '.join(f'[{f}]' for f in fuentes)})."
        )
        return AIMessage(
            content=texto,
            usage_metadata={
                "input_tokens": max(len(contenido_usuario) // 4, 1),
                "output_tokens": max(len(texto) // 4, 1),
                "total_tokens": max(len(contenido_usuario) // 4, 1) + max(len(texto) // 4, 1),
            },
        )


def obtener_modelo(simulado: bool = False):
    """Instancia ChatGoogleGenerativeAI real o el modelo simulado local."""
    if simulado:
        return ModeloSimuladoCitador()
    nombre_modelo = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    return ChatGoogleGenerativeAI(
        model=nombre_modelo,
        temperature=0,
        timeout=30,
        max_retries=0,
    )


def construir_cadena_generacion(modelo_activo) -> Runnable:
    """Compone la cadena LCEL ``PROMPT_TEMPLATE | modelo`` compatible con modelos y dobles."""
    paso_modelo = (
        modelo_activo
        if isinstance(modelo_activo, Runnable)
        else RunnableLambda(
            lambda prompt_val: modelo_activo.invoke(
                prompt_val.to_messages() if hasattr(prompt_val, "to_messages") else prompt_val
            )
        )
    )
    return PROMPT_TEMPLATE | paso_modelo


def _recuperar_con_rol(vectorstore, pregunta: str, rol: str, k: int) -> list[Document]:
    """Recupera chunks aplicando filtro de nivel_acceso cuando Chroma lo soporta."""
    nivel = validar_rol(rol)
    if hasattr(vectorstore, "similarity_search"):
        try:
            return vectorstore.similarity_search(
                pregunta,
                k=k,
                filter={"nivel_acceso": {"$lte": nivel}},
            )
        except TypeError:
            return vectorstore.similarity_search(pregunta, k=k)
    retriever = vectorstore.as_retriever(search_kwargs={"k": k})
    return retriever.invoke(pregunta)


TOKENS_EN_CERO = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

# Fallas de Google Gemini (chat o embeddings): red, tiempo agotado o rechazo de la API.
ERRORES_SERVICIO_EXTERNO = (
    httpx.HTTPError,
    TimeoutError,
    ConnectionError,
    ErrorApiGenai,
    GoogleGenerativeAIError,
)


def origen_del_error(exc: BaseException) -> str:
    """Clasifica una excepción del pipeline: ``servicio_externo`` (Gemini) o ``interno``.

    Recorre la cadena de causas (``raise ... from``) porque LangChain envuelve los
    errores del SDK de Google en sus propias excepciones.
    """
    actual: BaseException | None = exc
    vistos = 0
    while actual is not None and vistos < 10:
        if isinstance(actual, ERRORES_SERVICIO_EXTERNO):
            return "servicio_externo"
        actual = actual.__cause__
        vistos += 1
    return "interno"


def registrar_cierre(
    auditoria: list[dict],
    pregunta: str,
    rol: str,
    estado: str,
    tiempos_ms: dict[str, float],
    tokens: dict[str, int] | None = None,
    costo_usd: float = 0.0,
    n_fuentes: int = 0,
) -> dict:
    """Escribe la línea única ``consulta_completada`` que resume una consulta (R12).

    Se llama una sola vez por consulta en todas las salidas: respondida, bloqueada,
    sin contexto, error controlado o contrato incumplido. La pregunta se guarda como
    huella SHA-256 y longitud, nunca como texto, por la decisión D-05 (sin PII).
    """
    tokens = tokens or TOKENS_EN_CERO
    return registrar_evento(
        auditoria,
        "consulta_completada",
        nivel=logging.WARNING if estado in {"error", "contrato_incumplido"} else logging.INFO,
        fecha=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        estado=estado,
        rol=(rol or "").strip().lower(),
        pregunta_hash=generar_huella(pregunta or ""),
        pregunta_len=len(pregunta or ""),
        tiempos_ms=dict(tiempos_ms),
        tiempo_total_ms=round(sum(tiempos_ms.values()), 2),
        input_tokens=tokens["input_tokens"],
        output_tokens=tokens["output_tokens"],
        total_tokens=tokens["total_tokens"],
        costo_usd=costo_usd,
        n_fuentes=n_fuentes,
    )


def responder_consulta(
    pregunta: str,
    vectorstore=None,
    modelo=None,
    rol: str = "asesor",
    k: int = 4,
    simulado: bool = False,
    estado_indice: str = "indice_externo",
) -> dict[str, Any]:
    """Ejecuta el pipeline RAG completo de forma segura y retorna respuesta + auditoría."""
    trace_id = nuevo_trace_id()
    token = trace_id_var.set(trace_id)
    auditoria: list[dict] = []
    tiempos_ms: dict[str, float] = {}

    try:
        nivel_rol = validar_rol(rol)
        registrar_evento(
            auditoria,
            "consulta_recibida",
            pregunta_len=len(pregunta or ""),
            pregunta_hash=generar_huella(pregunta or ""),
            rol=rol.strip().lower(),
            nivel_acceso=nivel_rol,
            simulado=simulado,
        )

        # 1. Capa 3 directa: validar la pregunta del usuario
        try:
            with medir_etapa(tiempos_ms, "validacion_entrada"):
                validar_pregunta(pregunta)
        except IntentoDeInyeccionError as err:
            registrar_evento(
                auditoria,
                "inyeccion_directa_bloqueada",
                nivel=logging.WARNING,
                pregunta_hash=generar_huella(pregunta or ""),
                motivo=str(err),
            )
            registrar_cierre(auditoria, pregunta, rol, "bloqueada", tiempos_ms)
            return {
                "trace_id": trace_id,
                "bloqueado": True,
                "respuesta": RESPUESTA_BLOQUEADA,
                "fuentes": [],
                "tiempos_ms": tiempos_ms,
                "tiempo_total_ms": round(sum(tiempos_ms.values()), 2),
                "tokens": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "costo_usd": 0.0,
                "auditoria": auditoria,
            }

        # 2. Cargar índice persistido si no se inyectó uno
        if vectorstore is None:
            with medir_etapa(tiempos_ms, "carga_indice"):
                ruta_db = CARPETA_INDICE_SIMULADO if simulado else CARPETA_INDICE
                vectorstore, estado_indice = cargar_o_crear_indice(
                    persist_directory=ruta_db,
                    simulado=simulado,
                )
        registrar_evento(auditoria, estado_indice)

        # 3. Recuperación filtrada por rol
        with medir_etapa(tiempos_ms, "recuperacion"):
            docs_crudos = _recuperar_con_rol(vectorstore, pregunta, rol=rol, k=k)
            exigir(list[DocumentoContrato], docs_crudos, "retriever.invoke")
            docs_autorizados, docs_restringidos = filtrar_documentos_por_rol(docs_crudos, rol=rol)

        registrar_evento(
            auditoria,
            "documentos_recuperados",
            n_recuperados=len(docs_crudos),
            n_autorizados=len(docs_autorizados),
            n_restringidos=len(docs_restringidos),
            huellas_docs=[generar_huella(d.page_content) for d in docs_autorizados],
        )

        # 4. Capa 3 indirecta: filtrar documentos sospechosos en page_content
        with medir_etapa(tiempos_ms, "filtrado_seguridad"):
            limpios, descartados = filtrar_documentos_sospechosos(docs_autorizados)
            for doc_desc, patrones in descartados:
                registrar_evento(
                    auditoria,
                    "documento_descartado_inyeccion",
                    nivel=logging.WARNING,
                    fuente=doc_desc.metadata.get("fuente", "desconocida"),
                    n_patrones=len(patrones),
                    doc_hash=generar_huella(doc_desc.page_content),
                )

        # 5. Corte seguro si no queda contexto confiable
        if not limpios:
            registrar_evento(
                auditoria,
                "sin_contexto_confiable",
                nivel=logging.WARNING,
                n_autorizados=len(docs_autorizados),
                n_descartados=len(descartados),
            )
            registrar_cierre(auditoria, pregunta, rol, "sin_contexto", tiempos_ms)
            return {
                "trace_id": trace_id,
                "bloqueado": False,
                "respuesta": RESPUESTA_SIN_CONTEXTO,
                "fuentes": [],
                "tiempos_ms": tiempos_ms,
                "tiempo_total_ms": round(sum(tiempos_ms.values()), 2),
                "tokens": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "costo_usd": 0.0,
                "auditoria": auditoria,
            }

        # 6. Capas 1 y 2 + Cadena LCEL de generación con cita explícita
        contexto, fuentes = formatear_contexto(limpios)
        modelo_activo = modelo or obtener_modelo(simulado=simulado)
        cadena_generacion = construir_cadena_generacion(modelo_activo)

        with medir_etapa(tiempos_ms, "generacion"):
            respuesta_ai = cadena_generacion.invoke({"contexto": contexto, "pregunta": pregunta})
            exigir(AIMessageContrato, respuesta_ai, "llm.invoke")

        contenido_ai = respuesta_ai["content"] if isinstance(respuesta_ai, dict) else respuesta_ai.content
        texto_respuesta = normalizar_texto_respuesta(contenido_ai)
        texto_respuesta = limpiar_salida(texto_respuesta, internos=[PROMPT_SYSTEM])

        fragmentos_respaldo = [
            {"fuente": d.metadata.get("fuente", ""), "texto": d.page_content}
            for d in limpios
        ]
        problemas = problemas_de_respaldo(
            texto_respuesta, fragmentos_respaldo, RESPUESTA_SIN_CONTEXTO
        )
        if problemas:
            codigos = ",".join(codigo for codigo, _ in problemas)
            registrar_evento(
                auditoria,
                "respuesta_sin_respaldo",
                nivel=logging.WARNING,
                codigos=codigos,
            )
            texto_respuesta = RESPUESTA_SIN_CONTEXTO
            fuentes = []
        elif fuentes and not any(f in texto_respuesta for f in fuentes):
            texto_respuesta = f"{texto_respuesta}\n\nFuentes: {', '.join(f'[{f}]' for f in fuentes)}"

        tokens = (
            extraer_uso_tokens(respuesta_ai)
            if isinstance(respuesta_ai, AIMessage)
            else {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        )
        costo_usd = calcular_costo_usd(tokens["input_tokens"], tokens["output_tokens"])
        tiempo_total_ms = round(sum(tiempos_ms.values()), 2)

        registrar_evento(
            auditoria,
            "consumo_llm",
            input_tokens=tokens["input_tokens"],
            output_tokens=tokens["output_tokens"],
            total_tokens=tokens["total_tokens"],
            costo_usd=costo_usd,
            tiempo_total_ms=tiempo_total_ms,
            chars_respuesta=len(texto_respuesta),
            respuesta_hash=generar_huella(texto_respuesta),
        )
        registrar_cierre(
            auditoria,
            pregunta,
            rol,
            "respondida" if fuentes else "sin_respaldo",
            tiempos_ms,
            tokens=tokens,
            costo_usd=costo_usd,
            n_fuentes=len(fuentes),
        )

        return {
            "trace_id": trace_id,
            "bloqueado": False,
            "respuesta": texto_respuesta,
            "fuentes": fuentes,
            "tiempos_ms": tiempos_ms,
            "tiempo_total_ms": tiempo_total_ms,
            "tokens": tokens,
            "costo_usd": costo_usd,
            "auditoria": auditoria,
        }

    except ContratoIncumplido as exc:
        registrar_evento(
            auditoria,
            "contrato_incumplido",
            nivel=logging.ERROR,
            detalle=str(exc),
        )
        registrar_cierre(auditoria, pregunta, rol, "contrato_incumplido", tiempos_ms)
        raise

    except Exception as exc:
        origen = origen_del_error(exc)
        registrar_evento(
            auditoria,
            "error_pipeline",
            nivel=logging.ERROR,
            tipo_error=type(exc).__name__,
            origen=origen,
        )
        registrar_cierre(auditoria, pregunta, rol, "error", tiempos_ms)
        return {
            "trace_id": trace_id,
            "bloqueado": False,
            "error": origen,
            "respuesta": "Ocurrio un error controlado al procesar la consulta.",
            "fuentes": [],
            "tiempos_ms": tiempos_ms,
            "tiempo_total_ms": round(sum(tiempos_ms.values()), 2),
            "tokens": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            "costo_usd": 0.0,
            "auditoria": auditoria,
        }
    finally:
        trace_id_var.reset(token)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Servicio RAG modular Cotizador_Admin (Gate 3).")
    parser.add_argument(
        "--pregunta",
        default="Como se calcula el margen de una cotizacion y que pasa bajo el piso duro?",
    )
    parser.add_argument("--rol", default="asesor", choices=["asesor", "admin"])
    parser.add_argument("--simulado", action="store_true", help="Ejecuta sin consumir API.")
    args = parser.parse_args()

    resultado = responder_consulta(
        pregunta=args.pregunta,
        rol=args.rol,
        simulado=args.simulado,
    )
    print("\n--- RESULTADO DEL SERVICIO RAG ---")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
