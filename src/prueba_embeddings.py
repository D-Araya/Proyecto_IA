from langchain_core import embeddings
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os
from langchain_chroma import Chroma #Importación de Chroma

#pip install langchain-chroma chromadb

load_dotenv()

MODELO = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
embedding = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

try:
    vector = embedding.embed_query("Hola, cómo estás?")
    vector2 = embedding.embed_query("Qué tal, cómo va todo?")
except Exception as error:
    mensaje = str(error)
    if "429" in mensaje or "RESOURCE_EXHAUSTED" in mensaje:
        print("Límite de peticiones alcanzado.")
    else:
        print("No se pudo generar el embedding:", mensaje)

""" print("Dimensión: ", len(vector))
print("Primeros valores: ", vector[:5])
print("*****")
print("Dimensión: ", len(vector2))
print("Primeros valores: ", vector2[:5]) """

#Inicializando el vectore store
vector_store = Chroma(
    collection_name="ejemplo_rag",
    embedding_function=embedding,
    persist_directory="./chroma_db"
)

#Agrega un fragmento de texto (chunk) a mi VS
#vector_store.add_texts(["El cliente realiza hasta tres reintentos en caso de error de red."])

datos = vector_store.get()  # Obtengo mi colección completa
print("IDs almacenados: ", datos["ids"])
print("Textos guardados: ", datos["documents"])


# Consulta/Búsqueda
consulta = "¿Qué ocurre si mi red falla?"
documentos_recuperados = vector_store.similarity_search(consulta, k=2)

for doc in documentos_recuperados:
    print("Contenido encontrado: ", doc.page_content)

"""
# 1. Texto que quieres agregar
nuevo_texto = "El cliente realiza hasta tres reintentos en caso de error de red."

# 2. Obtenemos todos los documentos actuales de la colección
datos_existentes = vector_store.get()
documentos_actuales = datos_existentes.get("documents", [])

# 3. Verificamos si el texto ya existe exactamente en la base de datos
if nuevo_texto in documentos_actuales:
    print("⚠️ El texto ya existe en la base de datos. No se agregará.")
else:
    # Si no existe, lo agregamos
    vector_store.add_texts([nuevo_texto])
    print("✅ Texto agregado exitosamente.")
"""