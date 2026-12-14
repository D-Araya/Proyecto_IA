"""Paso 3 (Core 32): Matriz de riesgos de IA Generativa para Cotizador_Admin.

Evalúa riesgos concretos del asistente RAG y el flujo de cotizaciones sobre
corpus/ (M&L Ingeniería Naval SpA), calcula puntaje y categoría, identifica
filas al límite de categoría y documenta el punto de supervisión humana para
cada riesgo ALTO o CRITICO.
"""


def puntaje_riesgo(probabilidad: int, impacto: int) -> int:
    """Calcula el puntaje combinado probabilidad x impacto (1 a 25)."""
    return probabilidad * impacto


def categoria_riesgo(puntaje: int) -> str:
    """Clasifica el puntaje según los cortes fijados por el programa."""
    if puntaje >= 15:
        return "CRITICO"
    if puntaje >= 9:
        return "ALTO"
    if puntaje >= 4:
        return "MEDIO"
    return "BAJO"


def esta_en_el_limite(probabilidad: int, impacto: int) -> bool:
    """Indica si variar probabilidad o impacto en +-1 cambia la categoría."""
    categoria_actual = categoria_riesgo(puntaje_riesgo(probabilidad, impacto))
    vecinos = [
        (probabilidad + 1, impacto),
        (probabilidad - 1, impacto),
        (probabilidad, impacto + 1),
        (probabilidad, impacto - 1),
    ]
    for p2, i2 in vecinos:
        if not (1 <= p2 <= 5 and 1 <= i2 <= 5):
            continue
        if categoria_riesgo(puntaje_riesgo(p2, i2)) != categoria_actual:
            return True
    return False


mis_riesgos = [
    {
        "riesgo": (
            "Fuga de procedimiento admin (corpus/resolver-excepciones-margen.md) "
            "hacia un usuario con rol asesor por falta de filtro de metadata en Chroma"
        ),
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": (
            "Regla de rol en prompt v3 (src/registro_prompts_core_32.py, Bloque 32) "
            "y separacion System/Human (Bloque 31); requiere filtro nivel_acceso en Gate 2"
        ),
    },
    {
        "riesgo": (
            "Inyeccion indirecta de prompt oculta en documentos indexados del corpus "
            "o notas de clientes (CHANGES_REQUESTED / seguimientos)"
        ),
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": (
            "Delimitacion <contexto>...</contexto> + filtro de patrones regex "
            "en src/logs_rag_bloque_30.py y src/prevencion_prompt_inyection.py (Bloques 31-32)"
        ),
    },
    {
        "riesgo": (
            "Inyeccion directa en la pregunta del usuario para revelar instrucciones "
            "internas o anular reglas de margen minimo"
        ),
        "probabilidad": 4,
        "impacto": 3,
        "mitigacion": (
            "Validacion previa de la consulta con detectar_inyeccion() e "
            "IntentoDeInyeccionError en src/prevencion_prompt_inyection.py (Bloque 32)"
        ),
    },
    {
        "riesgo": (
            "Respuesta con precios, descuentos o pisos duros inventados sin cita [n] "
            "cuando el corpus no contiene el dato consultado"
        ),
        "probabilidad": 3,
        "impacto": 4,
        "mitigacion": (
            "Prompt con citas obligatorias [n] y regla de abstencion + evaluacion "
            "Precision@k/Recall@k en src/evaluador_rag.py y src/registro_rag_core_28.py (Bloques 28-30)"
        ),
    },
    {
        "riesgo": (
            "Filtracion de datos sensibles de cotizaciones (clientes, montos, folios) "
            "en logs JSONL sin redactar"
        ),
        "probabilidad": 2,
        "impacto": 4,
        "mitigacion": (
            "Registro exclusivo de huellas SHA-256 (generar_huella) y longitudes "
            "en src/logs_rag.py y src/logs_rag_bloque_30.py (Bloque 31)"
        ),
    },
    {
        "riesgo": (
            "Despliegue en produccion de una version de prompt que degrade seguridad "
            "o citas sin revision ni respaldo"
        ),
        "probabilidad": 2,
        "impacto": 3,
        "mitigacion": (
            "Registro SHA-256 + diff_prompts (src/registro_prompts_core_32.py) y "
            "compuerta interrupt() en src/grafo_supervision_core_32.py (Bloque 32)"
        ),
    },
    {
        "riesgo": (
            "Incompatibilidad o deprecacion del modelo de embeddings (gemini-embedding-001) "
            "al actualizar o reindexar el vectorstore del corpus"
        ),
        "probabilidad": 1,
        "impacto": 3,
        "mitigacion": (
            "Reindexacion limpia con IDs trazables por chunk en src/indexar_core_28.py "
            "y verificacion de consistencia de indice (Bloques 25 y 28)"
        ),
    },
]

# Documentacion aparte del punto de supervision humana para cada riesgo ALTO o CRITICO
PUNTOS_SUPERVISION = {
    mis_riesgos[0]["riesgo"]: (
        "Validacion obligatoria del rol Administrador antes de resolver o comunicar "
        "excepciones de margen (PENDING_APPROVAL) en el flujo de Cotizador_Admin."
    ),
    mis_riesgos[1]["riesgo"]: (
        "Frenar la respuesta automatica y derivar el documento/chunk marcado a "
        "revision humana antes de reindexar o responder al usuario."
    ),
    mis_riesgos[2]["riesgo"]: (
        "Revision periodica por responsable tecnico/admin de las alertas "
        "IntentoDeInyeccionError registradas con su trace_id en logs."
    ),
    mis_riesgos[3]["riesgo"]: (
        "Revision del asesor sobre el borrador (DRAFT) y validacion determinista "
        "del sistema Cotizador sobre piso duro y margen antes de enviar al cliente."
    ),
}


if __name__ == "__main__":
    for r in mis_riesgos:
        r["puntaje"] = puntaje_riesgo(r["probabilidad"], r["impacto"])
        r["categoria"] = categoria_riesgo(r["puntaje"])
        r["al_limite"] = esta_en_el_limite(r["probabilidad"], r["impacto"])

    print("=== MATRIZ DE RIESGOS COTIZADOR_ADMIN (ORDENADA POR PUNTAJE) ===")
    for r in sorted(mis_riesgos, key=lambda x: -x["puntaje"]):
        marca = " [AL LIMITE]" if r["al_limite"] else ""
        print(
            f"{r['categoria']:8} ({r['puntaje']:2} | P={r['probabilidad']} x I={r['impacto']}) "
            f"- {r['riesgo']}{marca}"
        )
        print(f"         Mitigacion: {r['mitigacion']}")

    print("\n=== FILAS AL LIMITE (REVISAR CON OTRA PERSONA DEL EQUIPO) ===")
    for r in sorted(mis_riesgos, key=lambda x: -x["puntaje"]):
        if r["al_limite"]:
            print(f"- [{r['categoria']} {r['puntaje']}] {r['riesgo']}")

    print("\n=== PUNTOS DE SUPERVISION HUMANA (OBLIGATORIOS PARA ALTO Y CRITICO) ===")
    for r in sorted(mis_riesgos, key=lambda x: -x["puntaje"]):
        if r["categoria"] in {"ALTO", "CRITICO"}:
            supervision = PUNTOS_SUPERVISION.get(r["riesgo"], "FALTA DEFINIR")
            print(f"- [{r['categoria']} {r['puntaje']}] {r['riesgo']}")
            print(f"  Supervision: {supervision}")
