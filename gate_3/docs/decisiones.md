# Decisiones de arquitectura

Cada decisión dice qué se decidió, por qué, qué se descartó y qué cuesta. El `README.md` las resume; aquí está el detalle completo.

## D-01 Modo simulado separado del modo real (`RAG_SIMULADO`)

- **Estado:** vigente
- **Contexto:** Las pruebas automatizadas, la evaluación de matriz y la prueba en frío no deben depender de red ni gastar tokens de Gemini, pero un fallo del modelo real no debe ocultarse silenciosamente.
- **Decisión:** `RAG_SIMULADO` vale `false` por omisión. Solo cuando vale `true` se usan `ModeloSimuladoCitador` y `DeterministicFakeEmbedding` sobre `indice_simulado/`. `GET /health` reporta `modelo: configurado` o `sin clave`.
- **Alternativas descartadas:** Caer automáticamente al modo simulado si falta `GEMINI_API_KEY`: ocultaría errores de configuración en producción. Exigir siempre Gemini real: impediría ejecutar `pytest` y la prueba en frío sin clave ni red.
- **Costo:** El modo simulado no evalúa relevancia semántica ni redacción real del LLM (ver `docs/registro_ejecucion.md`), y en modo real sin clave el servicio falla al consultar.

## D-02 Dos contenedores independientes (`api` e `interfaz`)

- **Estado:** vigente
- **Contexto:** La interfaz web es una pieza de demostración que recibe consultas de usuario y no debe poder tocar las credenciales de Gemini ni el vectorstore en disco.
- **Decisión:** `compose.yml` separa `api` (puerto `8000`) e `interfaz` (puerto `8080`). `interfaz` solo reenvía peticiones HTTP por la red interna usando `API_URL` y espera a que `GET /health` esté saludable.
- **Alternativas descartadas:** Un único contenedor con API y frontend juntos: la interfaz heredaría las variables secretas de `.env` y el acceso al volumen `indice/`. Servir HTML estático desde `api`: no ejercita la comunicación entre servicios.
- **Costo:** Dos imágenes `Dockerfile` que mantener, un arranque coordinado mediante `depends_on` saludable y manejo de errores `502 api_no_disponible` si `api` cae.

## D-03 Control de acceso RBAC por metadata en Chroma (`nivel_acceso`)

- **Estado:** vigente
- **Contexto:** El corpus contiene 6 instructivos para `asesor` (`nivel_acceso: 1`) y 1 instructivo exclusivo de administración (`corpus/resolver-excepciones-margen.md`, `nivel_acceso: 2`) que no debe filtrarse a asesores.
- **Decisión:** `src/indexar.py` persiste `nivel_acceso` desde el frontmatter YAML de cada manual, `_recuperar_con_rol()` filtra en Chroma (`$lte`) y `filtrar_documentos_por_rol()` en `src/seguridad.py` vuelve a filtrar antes de armar el contexto.
- **Alternativas descartadas:** Filtrar únicamente en el prompt pidiendo al modelo que ignore documentos de administración: el modelo podría filtrar contenido ya recuperado. Mantener dos bases vectoriales separadas: duplicaría los manuales comunes y la indexación.
- **Costo:** Exige mantener sincronizado el frontmatter YAML de `corpus/*.md` y reindexar si cambia un nivel de acceso; el rol llega como parámetro del request sin autenticación real.

## D-04 Defensa en tres capas y reglas mecánicas de fundamentación

- **Estado:** vigente
- **Contexto:** Un filtro único en el prompt se evade con facilidad y el modelo puede inventar cifras o documentos fuente que no están en los instructivos de `Cotizador_Admin`.
- **Decisión:** `src/seguridad.py` separa roles `SystemMessage`/`HumanMessage`, delimita el contexto con `<contexto>...</contexto>` y filtra patrones con normalización NFKD en pregunta y fragmentos; `src/fundamentacion.py` exige respaldo en dígitos y nombres de archivo en la salida.
- **Alternativas descartadas:** Confiar solo en instrucciones del prompt: el modelo puede ignorarlas ante inyecciones indirectas. Usar un segundo LLM como juez en cada respuesta: duplicaría latencia y costo por consulta.
- **Costo:** Las reglas mecánicas leen palabras y dígitos, por lo que no detectan órdenes disfrazadas con guiones ni afirmaciones sin cifras o con cifras en letras. Lo declaran `LIM-01`, `LIM-02` y `LIM-03`, con revisión manual semanal.

## D-05 Contratos Pydantic estrictos y observabilidad sin PII

- **Estado:** vigente
- **Contexto:** Los componentes internos (Chroma, LangChain, LLM) pueden devolver formatos inesperados y las consultas de usuarios pueden traer datos personales que no deben quedar en logs ni errores.
- **Decisión:** `api/esquemas.py` valida entrada y salida HTTP (`extra="forbid"`), `api/contratos.py` valida las fronteras internas con `exigir()` devolviendo `502`, `api/errores.py` normaliza todo error a `codigo`, `mensaje` y `campos`, y `src/logs.py` solo guarda `trace_id`, longitudes, latencias, costos y huellas SHA-256.
- **Alternativas descartadas:** Validar solo en la ruta HTTP y propagar excepciones crudas: ocultaría fallos de integración o expondría trazas internas. Guardar el texto completo de las preguntas en `logs/rag.jsonl`: filtraría PII.
- **Costo:** Más código de validación en fronteras internas, mensajes de validación de Pydantic en inglés dentro de `campos` (ver ejemplo `E-06` en `docs/api.md`), y la depuración puntual requiere reproducir la consulta en local o con `herramientas/diagnostico.py`.

## D-06 Documentación de la API generada y verificada desde código

- **Estado:** vigente
- **Contexto:** Una referencia de endpoints escrita a mano se desactualiza en cuanto cambia un campo, una regla de validación o un mensaje de error en FastAPI.
- **Decisión:** `api/generar_api_md.py` lee el contrato OpenAPI de `api/main.py`, ejecuta peticiones reales de `api/ejemplos_api.py` en memoria y escribe `docs/api.md`; `python api/generar_api_md.py --comprobar` falla si el archivo difiere de lo que produce el servicio.
- **Alternativas descartadas:** Escribir `docs/api.md` a mano: los ejemplos quedan desfasados en silencio. Usar solo `/docs` de Swagger: no ilustra bloqueos de seguridad, filtrado RBAC por rol ni comandos equivalentes en PowerShell.
- **Costo:** Cada operación nueva en `api/main.py` exige agregar ejemplos en `api/ejemplos_api.py` y normalizar campos efímeros (`trace_id` y latencias) para mantener verificable el documento.

## D-07 Parámetros del RAG (`chunk_size=600`, `k=4`) y cadena LCEL con Gemini

- **Estado:** vigente
- **Contexto:** Los 7 instructivos de `corpus/` combinan tablas cortas y reglas operativas de márgenes y estados; fragmentar demasiado corta las reglas y recuperar muchos bloques eleva latencia y costo. Además, la rúbrica exige `ChatPromptTemplate` y composición explícita.
- **Decisión:** `src/indexar.py` divide con `RecursiveCharacterTextSplitter` usando `chunk_size=600` y `chunk_overlap=80`; `src/servicio_rag.py` recupera `k=4` fragmentos con `models/gemini-embedding-001` y ejecuta la generación mediante la cadena LCEL `PROMPT_TEMPLATE | modelo` (`ChatPromptTemplate` + `gemini-3.1-flash-lite` con `temperature=0`).
- **Alternativas descartadas:** Chunks pequeños (`200` caracteres): parten tablas de descuentos y umbrales por la mitad. Recuperar `k=10` con un modelo pesado (`pro`): supera el presupuesto de latencia `RNF-01` (< 6 s) y aumenta el costo por token sin mejorar el `Recall >= 0.80` (`CA-09`).
- **Costo:** Reglas superiores a `600` caracteres pueden quedar repartidas entre dos chunks (mitigado por `chunk_overlap=80` y `k=4`), y el contexto máximo por consulta queda acotado a los 4 fragmentos más cercanos.
