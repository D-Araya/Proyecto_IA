"""Evaluación de calidad de recuperación sobre el corpus de Cotizador_Admin (Gate 2).

Calcula Precision@k, Recall@k y F1 por documento sobre gate_2/corpus/ y guarda
el reporte en gate_2/docs/resultados_evaluacion.txt.
"""

from datetime import date
from pathlib import Path

from indexar import CARPETA_INDICE, RUTA_GATE_2, cargar_o_crear_indice


def precision_at_k(ids_recuperados: list[str], ids_relevantes: set[str]) -> float:
    """Fracción de documentos recuperados en top-k que son relevantes."""
    if not ids_recuperados:
        return 0.0
    acertados = [doc_id for doc_id in ids_recuperados if doc_id in ids_relevantes]
    return len(acertados) / len(ids_recuperados)


def recall_at_k(ids_recuperados: list[str], ids_relevantes: set[str]) -> float | None:
    """Fracción de documentos relevantes recuperados. Devuelve None si no hay relevantes."""
    if not ids_relevantes:
        return None
    unicos_recuperados = set(ids_recuperados)
    acertados = [doc_id for doc_id in ids_relevantes if doc_id in unicos_recuperados]
    return len(acertados) / len(ids_relevantes)


def f1_score(precision: float, recall: float | None) -> float:
    """Media armónica entre precisión y recall."""
    if recall is None or (precision + recall) == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


CASOS_CORPUS_COTIZADOR = [
    {
        "pregunta": "¿Cómo se cotiza un ítem desde el catálogo y qué pasa con el precio de lista?",
        "docs_relevantes": {"cotizar-con-catalogo"},
        "nivel_acceso": 1,
    },
    {
        "pregunta": "¿Cómo se calcula el margen y qué ocurre cuando queda bajo el piso duro?",
        "docs_relevantes": {"descuentos-y-margen", "envio-cotizaciones"},
        "nivel_acceso": 1,
    },
    {
        "pregunta": "¿Quién puede aprobar o rechazar una excepción de margen en PENDING_APPROVAL?",
        "docs_relevantes": {"resolver-excepciones-margen"},
        "nivel_acceso": 2,
    },
    {
        "pregunta": "¿Qué diferencia hay entre crear una revisión R2 y duplicar como nueva cotización?",
        "docs_relevantes": {"revisiones-y-ajustes"},
        "nivel_acceso": 1,
    },
    {
        "pregunta": "¿Qué documentos genera el Cotizador al registrar la aceptación con orden de compra?",
        "docs_relevantes": {"aceptacion-y-documentos-derivados"},
        "nivel_acceso": 1,
    },
    {
        "pregunta": "¿Cuál es la política de vacaciones o reembolsos de viáticos del personal?",
        "docs_relevantes": set(),  # Fuera del corpus
        "nivel_acceso": 1,
    },
]


def evaluar_recuperacion(vectorstore, casos: list[dict], k: int = 4) -> list[dict]:
    """Ejecuta los casos contra Chroma filtrando por nivel_acceso y calcula P, R y F1."""
    resultados: list[dict] = []
    for caso in casos:
        nivel = int(caso.get("nivel_acceso", 1))
        chunks = vectorstore.similarity_search(
            caso["pregunta"],
            k=k,
            filter={"nivel_acceso": {"$lte": nivel}},
        )
        docs_recuperados = [c.metadata.get("documento_id", "") for c in chunks]
        p = precision_at_k(docs_recuperados, caso["docs_relevantes"])
        r = recall_at_k(docs_recuperados, caso["docs_relevantes"])
        f1 = f1_score(p, r)
        resultados.append(
            {
                "pregunta": caso["pregunta"],
                "docs_recuperados": docs_recuperados,
                "precision": p,
                "recall": r,
                "f1": f1,
            }
        )
    return resultados


def guardar_reporte(
    resultados: list[dict],
    ruta_reporte: Path = RUTA_GATE_2 / "docs" / "resultados_evaluacion.txt",
    k: int = 4,
    modo: str = "real",
) -> Path:
    """Guarda el reporte de evaluación de recuperación."""
    ruta_reporte.parent.mkdir(parents=True, exist_ok=True)
    with ruta_reporte.open("w", encoding="utf-8") as archivo:
        archivo.write(f"Fecha: {date.today()}\n")
        archivo.write(f"Proyecto: Cotizador_Admin (Gate 2) | Modo: {modo} | k={k}\n\n")
        for r in resultados:
            recall_txt = "n/a" if r["recall"] is None else f"{r['recall']:.2f}"
            archivo.write(
                f"P={r['precision']:.2f} | R={recall_txt} | F1={r['f1']:.2f} | "
                f"{r['pregunta']} -> {r['docs_recuperados']}\n"
            )
    return ruta_reporte


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Evalúa recuperación sobre corpus de Gate 2.")
    parser.add_argument("--simulado", action="store_true", help="Usa embeddings simulados sin API.")
    parser.add_argument("--k", type=int, default=4)
    args = parser.parse_args()

    carpeta_db = RUTA_GATE_2 / "indice_gate2_simulado" if args.simulado else CARPETA_INDICE
    vs, estado = cargar_o_crear_indice(persist_directory=carpeta_db, simulado=args.simulado)
    resultados = evaluar_recuperacion(vs, CASOS_CORPUS_COTIZADOR, k=args.k)
    modo = "simulado" if args.simulado else "real"
    ruta = guardar_reporte(resultados, k=args.k, modo=modo)

    print(f"Índice: {estado} | Modo: {modo} | Reporte: {ruta}")
    for r in resultados:
        recall_txt = "n/a" if r["recall"] is None else f"{r['recall']:.2f}"
        print(f"P={r['precision']:.2f} | R={recall_txt} | F1={r['f1']:.2f} | {r['pregunta']}")
