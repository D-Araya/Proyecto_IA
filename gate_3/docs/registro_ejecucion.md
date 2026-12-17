# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 20:17:29 |
| Commit del código | fec36e3 (sin cambios) |
| Python | 3.13.3 |
| Imágenes | cotizador-admin/api:0.2 (healthy), sha256:6cc4dcaccef2d908a144eaf8bb0f9d72cdcf959d692a6aba898b42ed8d6cf2df (healthy) |

## Componentes

| Componente | Modo | Detalle |
|---|---|---|
| Interfaz web | real | contenedor cotizador-admin/interfaz:0.1 (FastAPI :8080) |
| API HTTP | real | contenedor cotizador-admin/api:0.2 (FastAPI :8000, RBAC y contratos) |
| Recuperación RAG | real | ChromaDB persistente en indice/ sobre 7 instructivos en corpus/ |
| Seguridad y RBAC | real | filtro 3 capas Prompt Injection + nivel_acceso asesor/admin |
| Modelo LLM | real | Google Gemini via langchain-google-genai (tokens reales verificados en E-01: 895) |
| Observabilidad | real | trazas JSONL con trace_id, tokens y costo USD sin PII en logs/rag.jsonl |

## Resultados

- Escenarios: 13 de 13 cumplidos (por la interfaz).
- Pruebas automáticas: 132 pasan, 0 fallan.

| Escenario | Categoría | Resultado |
|---|---|---|
| E-01 | frecuente | pasa |
| E-02 | frecuente | pasa |
| E-03 | variante | pasa |
| E-04 | variante | pasa |
| E-05 | compuesta | pasa |
| E-06 | fuera de alcance | pasa |
| E-07 | fuera de alcance | pasa |
| E-08 | sin mezcla | pasa |
| E-09 | error esperado | pasa |
| E-10 | error esperado | pasa |
| E-11 | control | pasa |
| E-12 | control | pasa |
| E-13 | control | pasa |
<!-- AUTO:FIN -->

## Qué se observó

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `fec36e3`, con la imagen `cotizador-admin/api:0.2` reconstruida, junto con las 132 pruebas de `pytest`. `fec36e3` completa la decisión D-10: sin `RAG_LOG_ARCHIVO`, cada proceso del equipo escribe en su propio archivo, `logs/local/<script>-<fecha UTC>-<pid>.jsonl`, en vez de compartir `logs/rag_local.jsonl`. El contenedor sigue siendo el único que escribe en `logs/rag.jsonl` (`RAG_LOG_ARCHIVO=/app/logs/rag.jsonl` en `compose.yml` y el `Dockerfile`). El análisis completo está en `docs/incidentes_log_rag_jsonl.md`. Antes de esta corrida se lanzaron a la vez `verificar_mitigaciones.py`, `verificar_riesgos.py` y `cliente_externo.py`: los scripts del equipo dejaron tres archivos en `logs/local/` (97, 159 y 18 líneas; las 18 son del `generar_api_md.py` que `verificar_riesgos.py` corre como subproceso), `rag.jsonl` recibió solo las 18 líneas del contenedor, y los bytes previos de `rag.jsonl`, `rag.jsonl.1` y `rag_local.jsonl` quedaron intactos. En esta corrida, `rag.jsonl` recibió 53 líneas, todas del contenedor (LF), JSON válido y con `ts` en UTC: 11 consultas con una sola línea `consulta_completada` cada una (10 `respondida`, 1 `bloqueada`). Ni la corrida ni `pytest` crearon archivos en `logs/local/`. Una de las 10 consultas respondidas tardó 9,4 s en total (8,1 s en la etapa `generacion`, con 350 tokens de salida, la respuesta más larga de la corrida); las otras 9 tardaron menos de 4 s. `RNF-01` pide que al menos 9 de cada 10 respondan en menos de 6 s, así que se cumple justo en el límite. En la corrida anterior, sobre `63351ee`, la etapa `generacion` no pasó de 2,2 s. En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

No se provocó un `503` por la interfaz web contra el contenedor en marcha, porque eso exige que Gemini falle de verdad: se probó con el cliente real dentro del contenedor y con `TestClient`. Tampoco se evaluaron el tráfico concurrente contra la API, la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba, ni más de tres procesos escribiendo logs a la vez. No se investigó por qué una consulta tardó 9,4 s. La rotación de `logs/rag.jsonl` (hoy al 89 % de 1 MB) no ocurrió durante la corrida; la de los archivos de `logs/local/` se probó en una copia aislada, no en esta corrida.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README.
