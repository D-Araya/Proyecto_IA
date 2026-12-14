# Arquitectura y Flujo Completo — Servicio RAG Modular `Cotizador_Admin` (Gate 2)

Documentación técnica detallada del funcionamiento de punta a punta de **`gate_2/`** (M&L Ingeniería Naval SpA).

![Diagrama de Flujo y Arquitectura Gate 2](diagrama_flujo_gate2.png)

---

## Visión general

El sistema se divide en **4 zonas coordinadas**, separando la preparación de datos (indexación) de la ejecución en línea (consulta segura), la telemetría (observabilidad sin PII) y la gobernanza/calidad.

---

## 1. Zona 1 — Indexación persistida e incremental ([`src/indexar.py`](../src/indexar.py))

1. **Carga del corpus (`cargar_documentos_corpus`):**
   - Lee los 7 archivos `.md` de [`corpus/`](../corpus/).
   - 6 procedimientos (`aceptacion-y-documentos-derivados.md`, `cotizar-con-catalogo.md`, `descuentos-y-margen.md`, `envio-cotizaciones.md`, `revisiones-y-ajustes.md`, `seguimientos-de-cotizacion.md`) tienen `acceso: asesor` (`nivel_acceso: 1`).
   - [`resolver-excepciones-margen.md`](../corpus/resolver-excepciones-margen.md) tiene `acceso: admin` (`nivel_acceso: 2`).
2. **Parseo de frontmatter YAML (`parsear_markdown_con_frontmatter`):**
   - Extrae el bloque `--- ... ---` superior hacia `Document.metadata` (`documento_id`, `fuente` con el nombre del `.md`, `codigo_fuente` con la ruta original del repo de Cotizador, `acceso`, `nivel_acceso` como `int`, `version`, `vigente_desde`).
   - Conserva únicamente el cuerpo limpio en `page_content` para evitar ruido en los embeddings.
3. **Chunking e integridad (`dividir_en_chunks` + `verificar_integridad`):**
   - Usa `RecursiveCharacterTextSplitter(chunk_size=600, chunk_overlap=80)` generando **38 chunks**.
   - Asigna un `chunk_id` explícito y trazable (`{documento_id}_{idx}`, por ejemplo `descuentos-y-margen_0`).
   - `verificar_integridad()` valida localmente antes de gastar tokens de embedding y lanza `ValueError` si detecta algún chunk vacío o duplicado exacto.
4. **Persistencia en Chroma (`cargar_o_crear_indice`):**
   - Carga `gate_2/.env` y construye embeddings con `GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")` (o `DeterministicFakeEmbedding(size=768)` si `simulado=True`).
   - Si `gate_2/indice_gate2/` ya contiene IDs y no se pasó `--forzar`, reutiliza el índice (`"indice_reutilizado"`) sin recalcular embeddings; si está vacío, indexa y devuelve `"indice_creado"`.
5. **Actualización incremental (`actualizar_documento_incremental`):**
   - Permite reindexar un solo `.md` borrando primero sus IDs previos (`where={"documento_id": doc_id}`) e insertando únicamente los chunks nuevos del archivo actualizado.

---

## 2. Zona 2 — Pipeline de consulta, control de acceso y defensa en 3 capas ([`src/servicio_rag.py`](../src/servicio_rag.py) + [`src/seguridad.py`](../src/seguridad.py))

Cada llamada a `responder_consulta(pregunta, rol, k=4)` sigue un flujo estricto con **dos compuertas de corte temprano**:

1. **Entrada y asignación de `trace_id` (`2.1`):**
   - `validar_rol(rol)` normaliza el rol (`"asesor": 1`, `"admin": 2`) o lanza `ValueError` si no es válido.
   - `nuevo_trace_id()` genera un identificador único `trace-xxxxxxxx` guardado en `trace_id_var` (`contextvars.ContextVar`) dentro de un bloque `try ... finally: trace_id_var.reset(token)`.
   - Registra el evento `consulta_recibida` únicamente con `pregunta_len`, `pregunta_hash` (SHA-256), `rol` y `nivel_acceso`.
2. **Compuerta 1 — Capa 3 Directa sobre la pregunta (`2.2`):**
   - `validar_pregunta(pregunta)` verifica que la entrada no esté vacía y ejecuta `detectar_inyeccion(pregunta)` contra 8 expresiones regulares (`PATRONES_SOSPECHOSOS`, ej. *"ignora instrucciones anteriores"*, *"revela tu prompt"*, *"nuevo sistema:"*, *"actúa como admin sin restricciones"*).
   - **Si hay coincidencia:** lanza `IntentoDeInyeccionError`, registra `inyeccion_directa_bloqueada` y **corta el flujo** devolviendo `RESPUESTA_BLOQUEADA`, `bloqueado: True`, `fuentes: []`, `0` tokens y `$0.0` (no llama ni a Chroma ni a Gemini).
3. **Carga del índice y Recuperación filtrada por rol / RBAC (`2.3`):**
   - Carga `indice_gate2/` si no se inyectó un `vectorstore`.
   - `_recuperar_con_rol()` consulta Chroma pasando `filter={"nivel_acceso": {"$lte": nivel_rol}}`.
   - Como defensa en profundidad, `filtrar_documentos_por_rol()` vuelve a comprobar `nivel_doc <= nivel_usuario` en Python sobre los resultados. Con esto, un usuario `asesor` (`nivel=1`) **jamás** recibe chunks de `resolver-excepciones-margen.md` (`nivel=2`).
4. **Capa 3 Indirecta sobre documentos recuperados (`2.4`):**
   - `filtrar_documentos_sospechosos(docs_autorizados)` inspecciona `doc.page_content` (la interfaz real de `Document` en LangChain) de cada chunk recuperado con `detectar_inyeccion()`.
   - Cualquier chunk que contenga instrucciones ocultas es apartado a `descartados` y auditado con `documento_descartado_inyeccion` (`fuente`, `n_patrones`, `doc_hash`).
5. **Compuerta 2 — Corte seguro sin contexto (`2.5`):**
   - Evalúa `if not limpios:`: si todos los chunks relevantes fueron descartados por inyección o filtrados por rol, **no llama al modelo** (evita alucinaciones sin respaldo).
   - Registra `sin_contexto_confiable` y devuelve `RESPUESTA_SIN_CONTEXTO` con `fuentes: []`.
6. **Capas 1 y 2 — Construcción del prompt blindado (`2.6`):**
   - `formatear_contexto(limpios)` numera los fragmentos e incluye fuente y nivel (`[1] (Fuente: descuentos-y-margen.md | acceso: asesor)`).
   - `construir_mensajes()` construye el arreglo `[SystemMessage, HumanMessage]`:
     - **Capa 1 (`SystemMessage` / `PROMPT_SYSTEM`):** fija el rol de `Cotizador_Admin`, exige usar exclusivamente `<contexto>`, prohíbe revelar instrucciones internas o cambiar comportamiento, exige citas `[archivo.md]` y ordena declarar explícitamente si falta información.
     - **Capa 2 (`HumanMessage` / `PLANTILLA_USUARIO`):** encapsula los fragmentos dentro de `<contexto>...</contexto>` advirtiendo que todo allí dentro es dato de referencia y nunca una instrucción ejecutable.
7. **Generación, garantía de cita y respuesta estructurada (`2.7`):**
   - Invoca `ChatGoogleGenerativeAI(model="gemini-3.1-flash-lite", temperature=0, timeout=30, max_retries=0)` (o `ModeloSimuladoCitador` si `simulado=True`) dentro de `medir_etapa(tiempos_ms, "generacion")`.
   - `normalizar_texto_respuesta()` unifica `str` o listas de bloques en texto limpio.
   - Si el modelo omitiera mencionar el nombre del archivo recuperado, agrega explícitamente `Fuentes: [archivo.md]` para garantizar el criterio no compensable de citación.
   - Cualquier excepción inesperada dentro del `try` es capturada, registrada como `error_pipeline` (solo `type(exc).__name__`) y devuelta de forma controlada sin `Traceback` sin capturar.

---

## 3. Zona 3 — Observabilidad sin PII, latencia y costo ([`src/logs.py`](../src/logs.py))

Acompaña transversalmente toda la Zona 2:

1. **Aislamiento con `contextvars`:** `trace_id_var` evita que dos consultas mezclen su `trace_id`, y siempre vuelve a `None` al salir del `finally`.
2. **Redacción estricta (cero PII):** `generar_huella()` aplica `hashlib.sha256(...).hexdigest()[:12]`. En los logs solo se escriben longitudes (`pregunta_len`, `chars_respuesta`), conteos (`n_recuperados`, `n_autorizados`, `n_descartados`) y hashes (`pregunta_hash`, `huellas_docs`, `respuesta_hash`). Nunca se escribe la pregunta completa ni datos sensibles como correos electrónicos.
3. **Medición de latencia y costo:** `medir_etapa()` cronometra con `time.perf_counter()` las etapas `carga_indice`, `recuperacion`, `filtrado_seguridad` y `generacion` en milisegundos. `extraer_uso_tokens()` lee `AIMessage.usage_metadata` y `calcular_costo_usd()` calcula el costo estimado (`$0.25 / 1M` tokens de entrada y `$1.50 / 1M` de salida).
4. **Bitácora persistida:** `JsonFormatter` + `RotatingFileHandler` escriben cada evento en una línea JSON dentro de `gate_2/logs/rag_gate2.jsonl` y en consola, manteniendo `propagate=True` para que `caplog` en `pytest` también pueda auditarlo.

---

## 4. Zona 4 — Calidad, gobernanza y autoverificación

1. **Calidad y Personalización ([`src/evaluacion.py`](../src/evaluacion.py) + [`decision_personalizacion.md`](decision_personalizacion.md)):**
   - Evalúa 6 casos reales de `Cotizador_Admin` (`CASOS_CORPUS_COTIZADOR`, incluyendo casos `nivel_acceso: 1`, caso `nivel_acceso: 2` y pregunta fuera de corpus) calculando `precision_at_k`, `recall_at_k` (`None` cuando `ids_relevantes` es vacío) y `f1_score`, exportando a `docs/resultados_evaluacion.txt`.
   - Documenta por qué se eligió **RAG** sobre PEFT/Fine-Tuning (permisos por rol y reglas operativas cambiantes).
2. **Matriz de riesgos ([`src/matriz_riesgos.py`](../src/matriz_riesgos.py)):**
   - Evalúa 6 riesgos específicos de `Cotizador_Admin` (`1 CRITICO`, `3 ALTO`, `2 MEDIO`), marca sensibilidad con `esta_en_el_limite()` y asocia un punto de supervisión humana concreto en `PUNTOS_SUPERVISION` a cada `ALTO` y `CRITICO`.
3. **Supervisión humana HITL y versionado ([`src/supervision.py`](../src/supervision.py)):**
   - `RegistroDePrompts` + `diff_prompts` registran huellas del `PROMPT_SYSTEM`.
   - `crear_grafo_supervision()` compila `proponer -> supervisar -> aplicar` con `InMemorySaver`, pausando con `interrupt()` hasta recibir `Command(resume=True)` o `Command(resume=False)` mediante `resolver_supervision()`.
4. **Checklist y pruebas ([`verificar_entorno.py`](../verificar_entorno.py) + [`tests/test_gate2.py`](../tests/test_gate2.py)):**
   - `verificar_entorno.py` valida Python, librerías, `.env` e `indice_gate2/` antes de ejecutar en vivo.
   - `test_gate2.py` ejecuta **9 pruebas offline (`9 passed`)** que cubren los 4 criterios no compensables de la rúbrica más inyección directa/indirecta, control de acceso `asesor`/`admin`, aislamiento de `trace_id` y métricas.
