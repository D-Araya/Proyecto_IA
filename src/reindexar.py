import shutil
from pathlib import Path
from dotenv import load_dotenv
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()

vectorstore_dir = Path("vectorstore")
if vectorstore_dir.exists():
    shutil.rmtree(vectorstore_dir)

corpus = [
    "El cliente reintenta hasta 3 veces ante un TimeoutError, con espera creciente.",
    "Los errores de autenticacion nunca se reintentan: fallan de inmediato con un ValueError.",
    "El costo de cada llamada se calcula a partir de totalTokenCount y la tarifa vigente por cada 1000 tokens.",
    "El agente de la Unidad 2.4 decide por si mismo que herramienta usar, segun la descripcion de cada una.",
    "Las pruebas unitarias del cliente usan mocks, de forma que la suite completa corre en menos de un segundo.",
]

metadatas = [{"fuente": f"doc{i}.md"} for i in range(len(corpus))]
ids = [f"doc{i}" for i in range(len(corpus))]

splitter = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=30)
chunks = splitter.create_documents(corpus, metadatas=metadatas)

embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    ids=ids,
    persist_directory=str(vectorstore_dir),
)
print(f"Reindexados {len(chunks)} chunks en vectorstore/, ahora con metadata e ids")