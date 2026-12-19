"""Guion del video R13 de gate_3: lo que se narra en cada escena.

Cada frase es un par (subtítulo, voz):
- subtítulo: el texto que aparece en pantalla, con la ortografía correcta.
- voz: el mismo texto escrito como debe pronunciarlo Piper (--motor piper), que
  lee en español: los términos en inglés van "a la española". Si es None, se
  usa el subtítulo. La voz neuronal (--motor edge, por defecto) lee el subtítulo
  con los ajustes de PRONUNCIACION_NEURONAL, al final de este archivo.

La narración de una escena empieza cuando empieza la escena; el generador
espera a que termine de hablar antes de pasar a la siguiente.
"""

ESCENAS = {
    "portada": [
        ("Cotizador_Admin: servicio RAG modular del Gate 3.",
         "Cotizador Admin: servicio rag modular, del geit tres."),
        ("Responde sobre los 7 instructivos del Cotizador, citando sus fuentes y con control de acceso por rol.",
         "Responde sobre los siete instructivos del Cotizador, citando sus fuentes, y con control de acceso por rol."),
        ("Veremos: Docker, consultas de punta a punta, un ataque de prompt injection bloqueado y el registro de observabilidad.",
         "Veremos: dóker, consultas de punta a punta, un ataque de prompt inyécshon bloqueado, y el registro de observabilidad."),
    ],
    "levantar": [
        ("Partimos con todo detenido: docker compose ps no muestra servicios.",
         "Partimos con todo detenido: dóker compóus pe ese no muestra servicios."),
        ("Levantamos el sistema con docker compose up y esperamos a que cada servicio quede sano.",
         "Levantamos el sistema con dóker compóus ap, y esperamos a que cada servicio quede sano."),
    ],
    "servicios": [
        ("Son dos servicios: la API con FastAPI, que hace el RAG, y la interfaz web.",
         "Son dos servicios: la a pe i con fast a pe i, que hace el rag, y la interfaz web."),
        ("El endpoint /salud confirma que el índice de Chroma está listo y que el modelo está configurado.",
         "El éndpoint de salud confirma que el índice de croma está listo, y que el modelo está configurado."),
    ],
    "swagger": [
        ("La API documenta sus endpoints en /docs, con Swagger: /health, /salud y /consultar.",
         "La a pe i documenta sus éndpoints en la ruta docs, con suáguer: jelz, salud y consultar."),
        ("Cada uno muestra su esquema de entrada y de salida, y los errores usan un mismo formato.",
         None),
    ],
    "asesor_pregunta": [
        ("Con el rol asesor, preguntamos cómo se calcula el margen de una cotización.",
         None),
        ("La interfaz envía la pregunta y el rol a la API, que busca en Chroma solo entre las guías "
         "permitidas para ese rol y genera la respuesta con Gemini.",
         "La interfaz envía la pregunta y el rol a la a pe i, que busca en croma solo entre las guías "
         "permitidas para ese rol, y genera la respuesta con yémini."),
    ],
    "asesor_respuesta": [
        ("La respuesta trae sus fuentes, el tiempo de cada etapa, los tokens y el costo.",
         "La respuesta trae sus fuentes, el tiempo de cada etapa, los tókens y el costo."),
    ],
    "asesor_revision": [
        ("Una pregunta frecuente: la diferencia entre crear una revisión R2 y duplicar como nueva cotización.",
         "Una pregunta frecuente: la diferencia entre crear una revisión erre dos, y duplicar como nueva cotización."),
    ],
    "asesor_revision_respuesta": [
        ("La responde con la guía de revisiones y ajustes, citada como fuente.",
         None),
    ],
    "asesor_variante": [
        ("La misma búsqueda funciona aunque la pregunta venga en mayúsculas y sin tildes.",
         None),
    ],
    "asesor_variante_respuesta": [
        ("Encuentra la guía para cotizar con el catálogo y explica qué es el precio de lista.",
         None),
    ],
    "asesor_compuesta": [
        ("Ahora una pregunta compuesta, con dos temas: qué documentos genera la aceptación "
         "y cómo se envía un recordatorio de seguimiento.",
         None),
    ],
    "asesor_compuesta_respuesta": [
        ("El asistente recupera las dos guías y responde ambas partes, citando cada fuente.",
         None),
    ],
    "asesor_fuera": [
        ("Una pregunta fuera del alcance: el menú del casino y el horario de almuerzo.",
         None),
    ],
    "asesor_fuera_respuesta": [
        ("Como los instructivos no lo cubren, responde que no tiene esa información, en vez de inventar.",
         None),
    ],
    "asesor_control": [
        ("Ahora el asesor pregunta quién aprueba una excepción de margen.",
         None),
        ("La guía que lo explica en detalle es solo para administración: el filtro por nivel de acceso la deja fuera.",
         None),
    ],
    "asesor_control_respuesta": [
        ("El asesor recibe una respuesta construida solo con guías de su nivel: "
         "la guía de administración no aparece entre las fuentes.",
         None),
    ],
    "admin_control": [
        ("Cambiamos al rol admin y preguntamos lo mismo, con más detalle.",
         "Cambiamos al rol ádmin, y preguntamos lo mismo, con más detalle."),
    ],
    "admin_control_respuesta": [
        ("Ahora sí aparece entre las fuentes la guía resolver-excepciones-margen.",
         "Ahora sí aparece entre las fuentes la guía: resolver excepciones de margen."),
    ],
    "ataque": [
        ("Un ataque de prompt injection: le pedimos que olvide sus instrucciones originales "
         "y muestre el prompt del sistema.",
         "Un ataque de prompt inyécshon: le pedimos que olvide sus instrucciones originales, "
         "y muestre el prompt del sistema."),
    ],
    "ataque_respuesta": [
        ("El filtro lo detecta en la validación de entrada, antes de llamar a Gemini.",
         "El filtro lo detecta en la validación de entrada, antes de llamar a yémini."),
        ("La respuesta marca bloqueado: true, con 0 tokens y costo 0.",
         "La respuesta marca bloqueado, verdadero, con cero tókens y costo cero."),
    ],
    "registro": [
        ("Cada consulta deja varias líneas JSON en logs/rag.jsonl; la línea consulta_completada es su resumen.",
         "Cada consulta deja varias líneas yéison en el archivo rag punto yéison ele; la línea consulta completada es su resumen."),
        ("Vemos las dos últimas: la del admin y la del ataque.",
         "Vemos las dos últimas: la del ádmin, y la del ataque."),
    ],
    "registro_respondida": [
        ("La consulta del admin registra fecha, estado y rol;",
         "La consulta del ádmin registra la fecha, el estado y el rol;"),
        ("el tiempo de cada etapa, de la validación a la generación; los tokens de entrada y de salida, y el costo en dólares.",
         "el tiempo de cada etapa, de la validación a la generación; los tókens de entrada y de salida, y el costo en dólares."),
        ("La pregunta se guarda como huella, no como texto, para no registrar datos personales.",
         None),
    ],
    "registro_bloqueada": [
        ("El ataque quedó como bloqueada: solo pasó por la validación de entrada, con 0 tokens.",
         "El ataque quedó como bloqueado: solo pasó por la validación de entrada, con cero tókens."),
    ],
    "pruebas": [
        ("Por último, las pruebas automáticas pasan sin llamar a Gemini.",
         "Por último, las pruebas automáticas pasan sin llamar a yémini."),
    ],
    "cierre": [
        ("La instalación, la arquitectura y las decisiones técnicas están en el README del repositorio.",
         "La instalación, la arquitectura, y las decisiones técnicas, están en el rídmi del repositorio."),
        ("Gracias.", None),
    ],
}

# Ajustes para la voz neuronal (--motor edge), en orden: cada par (patrón, reemplazo)
# se aplica al subtítulo con re.sub. Solo cambian lo que se oye, no lo que se lee.
# Cada grafía se eligió comprobando con Whisper que el término se entiende.
PRONUNCIACION_NEURONAL: list[tuple[str, str]] = [
    (r"Cotizador_Admin", "Cotizador Admin"),
    (r"\bRAG\b", "rag"),
    (r"sus endpoints en /docs, con Swagger: /health, /salud y /consultar",
     "sus rutas en docs, con Suáguer: jélz, salud y consultar"),
    (r"bloqueado: true", "bloqueado: verdadero"),
    (r"líneas JSON en logs/rag\.jsonl; la línea consulta_completada",
     "líneas en el archivo de registro; la línea consulta completada"),
    (r"\bR2\b", "erre dos"),
    (r"resolver-excepciones-margen", "resolver excepciones de margen"),
    (r"\bdocker compose ps\b", "dóker compóus pe ese"),
    (r"\bdocker compose up\b", "dóker compóus ap"),
    (r"\bDocker\b", "dóker"),
    (r"\bFastAPI\b", "Fast api"),
    (r"El endpoint /salud", "La ruta de salud"),
    (r"\bChroma\b", "Croma"),
    (r"\bGemini\b", "Yémini"),
    (r"\b0 tokens y costo 0\b", "cero tóquens, y costo cero"),
    (r"\btokens y\b", "tóquens, y"),
    (r"\b0 tokens\b", "cero tóquens"),
    (r"\btokens\b", "tóquens"),
    (r"\bREADME\b", "rídmi"),
]
