from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from recuperacion import construir_prompt

load_dotenv()
llm = ChatGoogleGenerativeAI(
    model="gemini-3.1-flash-lite",
    timeout=30,
    max_retries=0,
)
persist_dir = "vectorstore/"


def extraer_texto(contenido) -> str:
    """Extrae el texto plano si la respuesta llega como lista de bloques."""
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):
        partes = [
            bloque.get("text", "") if isinstance(bloque, dict) else str(bloque)
            for bloque in contenido
        ]
        return "\n".join(p for p in partes if p).strip()
    return str(contenido)

# ==========================================
# PRUEBA 1: Dos preguntas distintas
# Objetivo: verificar que el contexto y las citas cambian según la pregunta
# ==========================================
pregunta_1 = "¿Cuántas veces reintenta el cliente ante un TimeoutError?"
pregunta_2 = "¿Cómo se calcula el costo de cada llamada?"

prompt_1, citas_1 = construir_prompt(pregunta_1, persist_directory=persist_dir, k=3)
prompt_2, citas_2 = construir_prompt(pregunta_2, persist_directory=persist_dir, k=3)

print("=== PRUEBA 1: RELEVANCIA Y CAMBIO DE CONTEXTO ===")
print("Pregunta 1:", pregunta_1)
print("Citas 1:", citas_1)
print("Contexto 1:\n", prompt_1)
print("-" * 50)
print("Pregunta 2:", pregunta_2)
print("Citas 2:", citas_2)
print("Contexto 2:\n", prompt_2)
print("¿Cambió el prompt entre pregunta 1 y 2?:", prompt_1 != prompt_2)


# ==========================================
# PRUEBA 2: Pregunta fuera del corpus
# Objetivo: comprobar que el modelo dice explícitamente que no sabe en vez de inventar
# ==========================================
pregunta_fuera = "¿Cuál es la política de vacaciones anuales o bonos del equipo?"
prompt_fuera, citas_fuera = construir_prompt(
    pregunta_fuera, persist_directory=persist_dir, k=3
)
print("\nConsultando a Gemini para Prueba 2...", flush=True)
respuesta_fuera = llm.invoke(prompt_fuera)

print("\n=== PRUEBA 2: LÍMITE DE CONTEXTO ===")
print("Pregunta fuera del corpus:", pregunta_fuera)
print("Citas recuperadas:", citas_fuera)
print("Respuesta del modelo:\n", extraer_texto(respuesta_fuera.content))

# ==========================================
# PRUEBA 3: Trazabilidad manual de una cita
# Objetivo: ubicar [N] en la respuesta -> buscar N en `citas` -> revisar el archivo fuente
# ==========================================
print("\nConsultando a Gemini para Prueba 3...", flush=True)
respuesta_con_cita = llm.invoke(prompt_1)

print("\n=== PRUEBA 3: TRAZABILIDAD DE CITA ===")
print("Respuesta a la pregunta 1:\n", extraer_texto(respuesta_con_cita.content))
print("Diccionario citas_1:", citas_1)
print(
    "Pasos manuales: 1) Toma un número entre corchetes de la respuesta (ej. [1] -> 1). "
    "2) Mira citas_1[1] para ver el archivo (ej. 'doc0.md'). "
    "3) Abre ese archivo y confirma que contiene el dato afirmado."
)


