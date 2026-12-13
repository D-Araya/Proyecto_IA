import shutil
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()

RUTA_SRC = Path(__file__).resolve().parent
RUTA_RAIZ = RUTA_SRC.parent
CARPETA_CORPUS = RUTA_RAIZ / "corpus"
CARPETA_DB = RUTA_SRC / "vectorstore_core_28"

# 1. Limpiar vectorstore previo si existe para evitar duplicados
if CARPETA_DB.exists():
    shutil.rmtree(CARPETA_DB)

# 2. Cargar todos los archivos .md de la carpeta corpus/
documentos = []
for archivo in sorted(CARPETA_CORPUS.glob("*.md")):
    contenido = archivo.read_text(encoding="utf-8")
    documentos.append(
        Document(
            page_content=contenido,
            metadata={
                "fuente": archivo.name,
                "documento_id": archivo.stem,
            },
        )
    )

# 3. Dividir documentos en chunks conservando su metadata
splitter = RecursiveCharacterTextSplitter(chunk_size=600, chunk_overlap=80)
chunks = splitter.split_documents(documentos)

# 4. Generar un ID único y trazable por cada chunk (ej. cotizar-con-catalogo_0)
conteo_por_doc: dict[str, int] = {}
ids = []
for chunk in chunks:
    doc_id = chunk.metadata["documento_id"]
    idx = conteo_por_doc.get(doc_id, 0)
    ids.append(f"{doc_id}_{idx}")
    conteo_por_doc[doc_id] = idx + 1

# 5. Generar embeddings y persistir en Chroma
embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    ids=ids,
    persist_directory=str(CARPETA_DB),
)

print(
    f"Indexados {len(chunks)} chunks desde {len(documentos)} archivos "
    f"en '{CARPETA_DB}'."
)
