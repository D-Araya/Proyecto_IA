# Rúbrica y Requerimientos del Proyecto Final (Gate 3)

Extraído de la tabla oficial mostrada en pantalla durante el Bloque 45:

| ID | Requerimiento | Mínimo esperado | Evidencia |
|---|---|---|---|
| **R1** | Aplicación funcional | Se instala con el README y responde una consulta de punta a punta, de la pregunta a la respuesta. | — |
| **R2** | Uso de LangChain | Al menos modelo de chat, `ChatPromptTemplate` y uno de: retriever, herramientas `@tool` o cadena LCEL. | Código en `src/` |
| **R3** | Al menos 2 de 3: cadenas, RAG, agentes | **Cadena:** pasos encadenados con `\|` (LCEL) o paso a paso. **RAG:** indexación, retriever y respuesta con el contexto recuperado. **Agente:** al menos 2 herramientas y un ejecutor que decida cuál usar. | Código y justificación en `docs/` |
| **R4** | Llamada al LLM con prompts | Plantilla con instrucciones de sistema (`system`) y humanas (`human`) separadas; la respuesta se procesa como texto. | `prompts.py` o equivalente |
| **R5** | Prevención de prompt injection | Las 3 capas vistas en clase: separación de roles, contexto delimitado y detección de patrones sospechosos antes de llamar al LLM. | Código y un ataque bloqueado en la demo |
| **R6** | Corpus, indexación y búsqueda (si usan RAG) | Corpus propio de al menos 3 documentos simulados; un comando que indexa sin duplicar al re-ejecutarse; una búsqueda de prueba que muestre los chunks recuperados. | `rag_indexer.py` o equivalente |
| **R7** | API | FastAPI con al menos `/salud` y un endpoint de consulta; validación con Pydantic; errores con un mismo formato JSON; documentación en `/docs`. | `api/main.py` |
| **R8** | Pruebas | `pytest` con al menos una prueba para cada uno de R4, R5, R6 y R7 (R6 solo si usan RAG). Las pruebas no llaman al LLM: usan modelos o datos simulados. | `tests/` y `pytest -v` en verde |
| **R9** | Documentación | `README` para instalar y ejecutar; un diagrama de arquitectura; un diagrama de flujo de una consulta; justificación de las decisiones principales (técnicas de R3, modelo, `chunk_size`, `k`, herramientas). | `README.md` y `docs/` |
| **R10** | Manejo de secretos | Ninguna llave en el repositorio: `.env` en `.gitignore` y un `.env.example` sin valores reales. | Historial de Git limpio |
| **R11** | Docker | `Dockerfile` y `compose.yml` que levanten la API (y la interfaz, si existe) con `docker compose up`; la llave entra por el `.env`, nunca dentro de la imagen; si usan RAG, el vector store vive en un volumen. | `docker compose up` funcionando |
| **R12** | Observabilidad | Cada consulta agrega una línea a un archivo `.jsonl` con fecha, pregunta, latencia por etapa, tokens de entrada y salida y costo estimado. | `logs/*.jsonl` |
| **R13** | Video demostrativo | Video de máximo 5 minutos que muestre: la solución levantada con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y el registro de observabilidad. | Enlace al video en el `README` |
