"""Indexación persistida e incremental del corpus de Cotizador_Admin (Gate 2).

Parsea el frontmatter YAML de cada documento en corpus/ para conservar
metadata de trazabilidad y control de acceso (acceso: asesor/admin y
nivel_acceso: 1/2), valida integridad antes de persistir en Chroma y permite
reutilizar el índice existente o actualizar documentos de forma incremental.
"""

from pathlib import Path
import shutil
from typing import Any

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

RUTA_GATE_2 = Path(__file__).resolve().parent.parent
load_dotenv(RUTA_GATE_2 / ".env")
CARPETA_CORPUS = RUTA_GATE_2 / "corpus"
CARPETA_INDICE = RUTA_GATE_2 / "indice_gate2"
COLECCION_DEFAULT = "cotizador_admin_gate2"


def parsear_markdown_con_frontmatter(ruta_archivo: Path) -> tuple[dict[str, Any], str]:
    """Separa metadata del frontmatter YAML (si existe) y devuelve (metadata, cuerpo)."""
    texto = ruta_archivo.read_text(encoding="utf-8")
    lineas = texto.splitlines()
    metadata: dict[str, Any] = {
        "fuente": ruta_archivo.name,
        "documento_id": ruta_archivo.stem,
        "acceso": "asesor",
        "nivel_acceso": 1,
    }

    if len(lineas) >= 3 and lineas[0].strip() == "---":
        fin_idx = None
        for idx in range(1, len(lineas)):
            if lineas[idx].strip() == "---":
                fin_idx = idx
                break
        if fin_idx is not None:
            for linea in lineas[1:fin_idx]:
                if ":" not in linea:
                    continue
                clave, valor = linea.split(":", 1)
                clave = clave.strip()
                valor = valor.strip().strip('"').strip("'")
                if clave == "nivel_acceso":
                    try:
                        metadata[clave] = int(valor)
                    except ValueError:
                        metadata[clave] = 1
                elif clave == "fuente":
                    metadata["codigo_fuente"] = valor
                else:
                    metadata[clave] = valor
            cuerpo = "\n".join(lineas[fin_idx + 1 :]).strip()
            return metadata, cuerpo

    return metadata, texto.strip()


def cargar_documentos_corpus(carpeta_corpus: Path = CARPETA_CORPUS) -> list[Document]:
    """Carga todos los .md de corpus/ como Document de LangChain con metadata completa."""
    documentos: list[Document] = []
    for archivo in sorted(carpeta_corpus.glob("*.md")):
        metadata, cuerpo = parsear_markdown_con_frontmatter(archivo)
        documentos.append(Document(page_content=cuerpo, metadata=metadata))
    return documentos


def dividir_en_chunks(
    documentos: list[Document],
    chunk_size: int = 600,
    chunk_overlap: int = 80,
) -> tuple[list[Document], list[str]]:
    """Divide documentos en chunks y genera IDs explícitos y trazables por documento."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    chunks = splitter.split_documents(documentos)

    conteo_por_doc: dict[str, int] = {}
    ids: list[str] = []
    for chunk in chunks:
        doc_id = chunk.metadata.get("documento_id", "doc")
        idx = conteo_por_doc.get(doc_id, 0)
        chunk_id = f"{doc_id}_{idx}"
        chunk.metadata["chunk_id"] = chunk_id
        ids.append(chunk_id)
        conteo_por_doc[doc_id] = idx + 1

    return chunks, ids


def verificar_integridad(chunks: list[Document]) -> None:
    """Verifica localmente que no existan chunks vacíos ni duplicados exactos."""
    vacios = [i for i, c in enumerate(chunks) if not c.page_content.strip()]
    if vacios:
        raise ValueError(f"Se detectaron chunks vacíos en índices: {vacios}")

    textos = [c.page_content for c in chunks]
    if len(textos) != len(set(textos)):
        raise ValueError("Se detectaron chunks duplicados en el corpus.")


def construir_embeddings(simulado: bool = False):
    """Devuelve embeddings reales de Gemini o DeterministicFakeEmbedding para pruebas."""
    if simulado:
        return DeterministicFakeEmbedding(size=768)
    return GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")


def cargar_o_crear_indice(
    persist_directory: Path | str = CARPETA_INDICE,
    carpeta_corpus: Path = CARPETA_CORPUS,
    collection_name: str = COLECCION_DEFAULT,
    simulado: bool = False,
    forzar_reindex: bool = False,
    chunk_size: int = 600,
    chunk_overlap: int = 80,
) -> tuple[Chroma, str]:
    """Carga el índice persistido si ya tiene chunks, o lo crea desde corpus/."""
    ruta_db = Path(persist_directory)
    if forzar_reindex and ruta_db.exists():
        shutil.rmtree(ruta_db)

    embeddings = construir_embeddings(simulado=simulado)
    vectorstore = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=str(ruta_db),
    )

    existentes = vectorstore.get()
    if existentes.get("ids") and not forzar_reindex:
        return vectorstore, "indice_reutilizado"

    documentos = cargar_documentos_corpus(carpeta_corpus)
    if not documentos:
        raise ValueError(f"No se encontraron archivos .md en '{carpeta_corpus}'")

    chunks, ids = dividir_en_chunks(
        documentos,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    verificar_integridad(chunks)
    vectorstore.add_documents(documents=chunks, ids=ids)
    return vectorstore, "indice_creado"


def actualizar_documento_incremental(
    vectorstore: Chroma,
    ruta_archivo: Path,
    chunk_size: int = 600,
    chunk_overlap: int = 80,
) -> list[str]:
    """Actualiza o inserta un documento en Chroma borrando sus chunks previos por ID."""
    metadata, cuerpo = parsear_markdown_con_frontmatter(ruta_archivo)
    doc_id = metadata["documento_id"]

    existentes = vectorstore.get(where={"documento_id": doc_id})
    ids_previos = existentes.get("ids") or []
    if ids_previos:
        vectorstore.delete(ids=ids_previos)

    chunks, ids = dividir_en_chunks(
        [Document(page_content=cuerpo, metadata=metadata)],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    verificar_integridad(chunks)
    vectorstore.add_documents(documents=chunks, ids=ids)
    return ids


def formatear_contexto(chunks_recuperados: list[Document]) -> tuple[str, list[str]]:
    """Arma bloque numerado con fuente explícita y devuelve (contexto, fuentes_unicas)."""
    lineas: list[str] = []
    fuentes: list[str] = []
    for i, doc in enumerate(chunks_recuperados, start=1):
        fuente = doc.metadata.get("fuente", "desconocida")
        acceso = doc.metadata.get("acceso", "asesor")
        lineas.append(f"[{i}] (Fuente: {fuente} | acceso: {acceso})\n{doc.page_content}")
        if fuente not in fuentes:
            fuentes.append(fuente)
    return "\n\n".join(lineas), fuentes


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Indexar corpus de Cotizador_Admin para Gate 2.")
    parser.add_argument("--simulado", action="store_true", help="Usa embeddings simulados sin API.")
    parser.add_argument("--forzar", action="store_true", help="Reconstruye el índice desde cero.")
    args = parser.parse_args()

    carpeta_destino = (
        RUTA_GATE_2 / "indice_gate2_simulado" if args.simulado else CARPETA_INDICE
    )
    vs, estado = cargar_o_crear_indice(
        persist_directory=carpeta_destino,
        simulado=args.simulado,
        forzar_reindex=args.forzar,
    )
    datos = vs.get()
    print(f"Estado del índice: {estado}")
    print(f"Carpeta: {carpeta_destino}")
    print(f"Total chunks indexados: {len(datos['ids'])}")
    for meta in datos["metadatas"]:
        print(
            f" - {meta.get('chunk_id')} | fuente={meta.get('fuente')} "
            f"| acceso={meta.get('acceso')} (nivel={meta.get('nivel_acceso')})"
        )
