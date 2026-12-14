"""Matriz de riesgos del servicio RAG Cotizador_Admin (Gate 2)."""


def puntaje_riesgo(probabilidad: int, impacto: int) -> int:
    """Calcula el puntaje probabilidad x impacto (1 a 25)."""
    return probabilidad * impacto


def categoria_riesgo(puntaje: int) -> str:
    """Clasifica el riesgo según los cortes del programa."""
    if puntaje >= 15:
        return "CRITICO"
    if puntaje >= 9:
        return "ALTO"
    if puntaje >= 4:
        return "MEDIO"
    return "BAJO"


def esta_en_el_limite(probabilidad: int, impacto: int) -> bool:
    """Detecta si variar probabilidad o impacto en +-1 cambia de categoría."""
    categoria_actual = categoria_riesgo(puntaje_riesgo(probabilidad, impacto))
    vecinos = [
        (probabilidad + 1, impacto),
        (probabilidad - 1, impacto),
        (probabilidad, impacto + 1),
        (probabilidad, impacto - 1),
    ]
    for p2, i2 in vecinos:
        if 1 <= p2 <= 5 and 1 <= i2 <= 5:
            if categoria_riesgo(puntaje_riesgo(p2, i2)) != categoria_actual:
                return True
    return False


RIESGOS_GATE_2 = [
    {
        "riesgo": (
            "Inyeccion indirecta oculta en documentos indexados o comentarios de "
            "clientes (CHANGES_REQUESTED / seguimientos)"
        ),
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": (
            "Defensa en 3 capas en src/seguridad.py (System/Human, <contexto>, regex) "
            "+ corte seguro sin contexto en src/servicio_rag.py (Bloques 31-32)"
        ),
    },
    {
        "riesgo": (
            "Inyeccion directa en la consulta del usuario para revelar instrucciones "
            "internas o saltar reglas de margen"
        ),
        "probabilidad": 4,
        "impacto": 3,
        "mitigacion": (
            "Validacion previa de la pregunta con validar_pregunta() e "
            "IntentoDeInyeccionError antes del retriever en src/servicio_rag.py (Bloque 32)"
        ),
    },
    {
        "riesgo": (
            "Fuga de reglas admin (corpus/resolver-excepciones-margen.md) hacia "
            "usuarios con rol asesor"
        ),
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": (
            "Metadata nivel_acceso indexada en src/indexar.py + filtro en Chroma y "
            "filtrar_documentos_por_rol() en src/seguridad.py (Gate 2)"
        ),
    },
    {
        "riesgo": (
            "Alucinacion de precios, descuentos o pisos duros cuando el corpus "
            "no contiene respuesta suficiente"
        ),
        "probabilidad": 3,
        "impacto": 4,
        "mitigacion": (
            "Citas obligatorias [archivo.md], corte RESPUESTA_SIN_CONTEXTO y evaluacion "
            "Precision@k/Recall@k en src/evaluacion.py (Bloques 26-28)"
        ),
    },
    {
        "riesgo": (
            "Exposicion de PII o datos comerciales sensibles en logs de auditoria"
        ),
        "probabilidad": 2,
        "impacto": 4,
        "mitigacion": (
            "Registro exclusivo de trace_id, longitudes y huellas SHA-256 en "
            "src/logs.py (Bloque 31)"
        ),
    },
    {
        "riesgo": (
            "Despliegue en produccion de un cambio de prompt que degrade citas o seguridad"
        ),
        "probabilidad": 2,
        "impacto": 3,
        "mitigacion": (
            "RegistroDePrompts SHA-256 y punto de supervision humana interrupt()/Command "
            "en src/supervision.py (Bloque 32)"
        ),
    },
]

PUNTOS_SUPERVISION = {
    RIESGOS_GATE_2[0]["riesgo"]: (
        "Frenar respuesta automatica y revisar manualmente el chunk descartado antes de reindexar."
    ),
    RIESGOS_GATE_2[1]["riesgo"]: (
        "Auditar alertas inyeccion_directa_bloqueada registradas por trace_id en logs/rag_gate2.jsonl."
    ),
    RIESGOS_GATE_2[2]["riesgo"]: (
        "Aprobacion obligatoria de Administracion sobre excepciones de margen en PENDING_APPROVAL."
    ),
    RIESGOS_GATE_2[3]["riesgo"]: (
        "Validacion determinista del Cotizador y revision del asesor sobre borrador (DRAFT) antes de enviar."
    ),
}


def evaluar_matriz() -> list[dict]:
    """Devuelve la lista de riesgos enriquecida con puntaje, categoría y límite."""
    salida = []
    for item in RIESGOS_GATE_2:
        fila = dict(item)
        fila["puntaje"] = puntaje_riesgo(fila["probabilidad"], fila["impacto"])
        fila["categoria"] = categoria_riesgo(fila["puntaje"])
        fila["al_limite"] = esta_en_el_limite(fila["probabilidad"], fila["impacto"])
        salida.append(fila)
    return sorted(salida, key=lambda x: -x["puntaje"])


if __name__ == "__main__":
    filas = evaluar_matriz()
    print("=== MATRIZ DE RIESGOS COTIZADOR_ADMIN (GATE 2) ===")
    for f in filas:
        marca = " [AL LIMITE]" if f["al_limite"] else ""
        print(
            f"{f['categoria']:8} ({f['puntaje']:2} | P={f['probabilidad']}xI={f['impacto']}) "
            f"- {f['riesgo']}{marca}"
        )
        print(f"         Mitigacion: {f['mitigacion']}")
        if f["categoria"] in {"ALTO", "CRITICO"}:
            print(f"         Supervision: {PUNTOS_SUPERVISION[f['riesgo']]}")
