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
- **Decisión:** `src/seguridad.py` separa roles `SystemMessage`/`HumanMessage`, delimita el contexto con `<contexto>...</contexto>` y filtra patrones con normalización NFKD en pregunta y fragmentos; `src/fundamentacion.py` exige respaldo en dígitos y nombres de archivo en la salida. Las citas por número de bloque del contexto (`[2]`, `[1, 3]`) no cuentan como cifras si el bloque fue entregado: Gemini a veces cita así y el escenario E-05 se bloqueaba por error.
- **Alternativas descartadas:** Confiar solo en instrucciones del prompt: el modelo puede ignorarlas ante inyecciones indirectas. Usar un segundo LLM como juez en cada respuesta: duplicaría latencia y costo por consulta.
- **Costo:** Las reglas mecánicas leen palabras y dígitos, por lo que no detectan órdenes disfrazadas con guiones ni afirmaciones sin cifras o con cifras en letras. Lo declaran `LIM-01`, `LIM-02` y `LIM-03`, con revisión manual semanal.

## D-05 Contratos Pydantic estrictos y observabilidad sin PII

- **Estado:** vigente
- **Contexto:** Los componentes internos (Chroma, LangChain, LLM) pueden devolver formatos inesperados y las consultas de usuarios pueden traer datos personales que no deben quedar en logs ni errores.
- **Decisión:** `api/esquemas.py` valida entrada y salida HTTP (`extra="forbid"`), `api/contratos.py` valida las fronteras internas con `exigir()` devolviendo `502`, `api/errores.py` normaliza todo error a `codigo`, `mensaje` y `campos`, y `src/logs.py` solo guarda `trace_id`, longitudes, latencias, costos y huellas SHA-256. Cada consulta termina con una sola línea `consulta_completada` en `logs/rag.jsonl` (`fecha`, `estado`, `pregunta_hash`, `pregunta_len`, `tiempos_ms` por etapa, `tiempo_total_ms`, tokens de entrada y salida y `costo_usd`), también cuando la consulta se bloquea, se queda sin contexto o falla. La rúbrica (R12) pide registrar la pregunta: se registra su huella y su longitud, que identifican la consulta sin guardar su texto.
- **Alternativas descartadas:** Validar solo en la ruta HTTP y propagar excepciones crudas: ocultaría fallos de integración o expondría trazas internas. Guardar el texto completo de las preguntas en `logs/rag.jsonl`: filtraría PII (un asesor puede escribir el correo o el RUT de un cliente). Registrar solo el evento de consumo del LLM: dejaría sin línea, sin latencia y sin costo las consultas bloqueadas o sin contexto.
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

## D-08 Técnicas del proyecto: RAG + cadena LCEL, sin agente

- **Estado:** vigente
- **Contexto:** La rúbrica (R3) pide al menos 2 de 3 técnicas: cadena, RAG y agente. Todas las consultas de Cotizador_Admin siguen el mismo camino: buscar en los 7 instructivos de `corpus/`, quitar lo que el rol no puede ver o lo que trae órdenes inyectadas, y responder citando el archivo. No hay ninguna decisión que el modelo tenga que tomar entre varias acciones.
- **Decisión:** Se usan RAG y cadena. RAG: `src/indexar.py` indexa el corpus en Chroma con `nivel_acceso`, `_recuperar_con_rol()` en `src/servicio_rag.py` recupera `k=4` chunks filtrados por rol y la respuesta se genera solo con ese contexto. Cadena: `construir_cadena_generacion()` compone con LCEL `PROMPT_TEMPLATE | modelo` (`ChatPromptTemplate` con `system` y `human` + Gemini). Entre la recuperación y la cadena, Python ejecuta en orden fijo el filtro RBAC, la capa 3 indirecta y el corte sin contexto, y mide cada etapa con `medir_etapa()`.
- **Alternativas descartadas:** Agente con herramientas `@tool` (por ejemplo `buscar_manual` y `calcular_margen`) y un ejecutor que elija: el modelo podría saltarse la búsqueda o llamar a una herramienta sin el filtro de rol, cada consulta gastaría al menos una llamada extra al LLM contra el presupuesto `RNF-01` (< 6 s) y las pruebas dejarían de ser deterministas. Una cadena LCEL única con el retriever adentro (`{contexto: retriever, pregunta} | prompt | modelo`): esconde las etapas que se miden y auditan por separado y obliga a llamar al LLM aunque no quede contexto confiable.
- **Costo:** El asistente solo responde lo que está escrito en los instructivos: no calcula el margen de una cotización concreta ni encadena varios pasos de razonamiento con herramientas. La cadena LCEL cubre solo la generación, así que los callbacks de LangChain no ven la recuperación ni los filtros; esas etapas se observan en `logs/rag.jsonl` (`D-05`).

## D-09 Fallas de Gemini: `503` con `trace_id`, separadas de los contratos rotos

- **Estado:** vigente
- **Contexto:** Google Gemini puede no responder a tiempo, cortar la conexión, aplicar cuota o rechazar la clave, tanto al generar como al calcular el embedding de la pregunta. El 2026-12-17 pasó en vivo: E-05 esperó 30 s y terminó en `ReadTimeout` (`docs/registro_ejecucion.md`). Antes de este cambio, el resultado de error de `responder_consulta()` traía un campo `error` que `ResultadoRAGContrato` no aceptaba. Por eso cualquier excepción del pipeline terminaba en `502 contrato_incumplido`: culpaba a un contrato interno y escondía la causa real.
- **Decisión:** `origen_del_error()` en `src/servicio_rag.py` clasifica la excepción por su tipo, recorriendo la cadena de causas: las de `httpx`, `TimeoutError`, `ConnectionError`, `google.genai.errors.APIError` y `GoogleGenerativeAIError` de LangChain son `servicio_externo`; el resto es `interno`. `ResultadoRAGContrato` acepta ese campo `error`, y `api/main.py` lanza `ConsultaFallida`, que `api/errores.py` convierte en `503 servicio_no_disponible` (Gemini) o `500 error_interno` (fallo propio). Ambas respuestas traen `trace_id` para encontrar la consulta en `logs/rag.jsonl`, donde quedan `error_pipeline` (con `tipo_error` y `origen`) y `consulta_completada` con `estado=error`. El `502` queda solo para contratos rotos.
- **Alternativas descartadas:** Responder `200` con el texto "Ocurrio un error controlado": el cliente y los escenarios contarían una falla como respuesta, y un monitor que mira códigos HTTP no la vería. Usar `504` para los tiempos agotados y `503` para el resto: es más preciso, pero quien llama hace lo mismo en los dos casos (reintentar), así que basta un código. Reintentar automáticamente dentro de la API: con el límite de 30 s del modelo y los 35 s que espera la interfaz, un segundo intento no alcanza a terminar.
- **Costo:** La clasificación depende de las clases de excepción de `google-genai`, `langchain-google-genai` (su módulo `_common` es privado) y `httpx`. Si una versión nueva las cambia, una falla de Gemini caería en `500`. `tests/parciales/test_fallas_gemini.py` lanza las clases reales de esas bibliotecas, de modo que una actualización que rompa la clasificación hace fallar las pruebas. El `503` no tiene ejemplo ejecutado en `docs/api.md`, porque producirlo exige llamar a Google; solo aparece en el catálogo de errores.

## D-10 Un archivo de log por escritor y `ts` en UTC

- **Estado:** vigente
- **Contexto:** El contenedor `api` y los scripts que corren en el equipo (`verificar_riesgos.py`, `verificar_mitigaciones.py`, `generar_api_md.py`, `ejecutar_matriz.py`, `mirar.py`, `servicio_rag.py`) escribían en el mismo `logs/rag.jsonl`. El contenedor deja el archivo abierto y escribe donde él cree que termina, sin enterarse de lo que agregó el equipo: le escribía encima. Hay 5 incidentes con esa firma entre el 15 y el 17 de diciembre, con líneas perdidas y líneas cortadas (`docs/incidentes_log_rag_jsonl.md`). Además, `ts` usaba la hora local de cada lado: UTC en el contenedor y UTC−3 en el equipo.
- **Decisión:** `src/logs.py` lee `RAG_LOG_ARCHIVO`. Si está vacía o no existe, cada proceso escribe en su propio archivo, `logs/local/<script>-<fecha UTC>-<pid>.jsonl`: la ruta se elige una vez por proceso y el nombre del script sale de `sys.argv[0]`. El manejador se abre con `delay=True`, así que un proceso que importa el servicio sin escribir nada no deja un archivo vacío. `compose.yml` (con un valor fijo, no tomado de `.env`) y el `Dockerfile` la ponen en `/app/logs/rag.jsonl`, así que el contenedor es el único que escribe en `logs/rag.jsonl`. `JsonFormatter` escribe `ts` en UTC con `Z` en los dos lados.
- **Alternativas descartadas:** Que el contenedor abra y cierre el archivo en cada escritura: evita que escriba encima, pero es más lento y no impide que dos procesos que rotan el mismo archivo se borren los respaldos entre sí. Detener `api` antes de correr scripts del equipo: depende de acordarse y nada lo obliga. Dejar un solo archivo y pedir a cada script que fije la variable: el olvido vuelve a mezclar los escritores; por eso el valor por omisión es el archivo local y es el contenedor el que se declara. Un solo `logs/rag_local.jsonl` para todo el equipo (la primera versión de esta decisión): dos scripts que corren a la vez lo comparten y, al rotar, se borran los respaldos entre sí (experimento G del análisis: 507 de 6000 líneas perdidas). Un candado entre procesos: agrega una dependencia o código distinto para cada sistema operativo, para algo que se evita con no compartir el archivo.
- **Costo:** Hay muchos archivos que mirar: las consultas reales del servicio están en `logs/rag.jsonl` y cada corrida de un script del equipo (casi todas simuladas) deja su propio archivo en `logs/local/`. Para ver todo junto hay que leer la carpeta completa. Un script que corre otro como subproceso deja dos archivos: `verificar_riesgos.py` y el `generar_api_md.py --comprobar` que usa como evidencia. `logs/local/` no se vacía sola; hay que borrarla a mano. `logs/rag_local.jsonl`, el archivo de la primera versión, se borró el 2026-12-17 después de comprobar el cambio. Las líneas anteriores al cambio conservan `ts` en hora local y las 7 líneas malformadas siguen en los archivos viejos.
