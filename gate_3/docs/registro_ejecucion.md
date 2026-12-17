# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 20:02:50 |
| Commit del código | 63351ee (sin cambios) |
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
- Pruebas automáticas: 124 pasan, 0 fallan.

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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `63351ee`, con la imagen `cotizador-admin/api:0.2`, junto con las 124 pruebas de `pytest`. `6afd108` y `63351ee` solo cambian herramientas de verificación: `herramientas/verificar_imagen.py` toma por omisión la imagen del servicio `api` de `compose.yml`, y `auditoria/registrar_ejecucion.py` lee de `compose.yml` las imágenes que nombra en la tabla de componentes, en vez de escribirlas a mano. La imagen es la misma de `832e286`, que aplica la decisión D-10. Antes, el contenedor y los scripts del equipo escribían en el mismo `logs/rag.jsonl`, y el contenedor escribía encima de las líneas del equipo; el análisis completo está en `docs/incidentes_log_rag_jsonl.md`. Ahora el contenedor es el único que escribe en `logs/rag.jsonl` (`RAG_LOG_ARCHIVO=/app/logs/rag.jsonl` en `compose.yml` y el `Dockerfile`), los scripts del equipo escriben en `logs/rag_local.jsonl`, y `ts` va en UTC en los dos archivos. Antes de esta corrida se repitió en vivo la secuencia del incidente del 17 de diciembre (cliente externo, `verificar_mitigaciones.py`, cliente externo, `verificar_riesgos.py`, cliente externo): `rag.jsonl` recibió 54 líneas del contenedor, `rag_local.jsonl` las 274 del equipo, y en los dos archivos los bytes previos quedaron intactos. En esta corrida, `rag.jsonl` recibió 53 líneas, todas del contenedor y JSON válido: 11 consultas con una sola línea `consulta_completada` cada una (10 `respondida`, 1 `bloqueada`). `pytest` no escribió en ninguno de los dos archivos. La etapa `generacion` tuvo un máximo de 2,2 s y ninguna superó `RNF-01` (< 6 s). `herramientas/verificar_imagen.py` sin argumentos cumplió 6 de 6; antes, con la etiqueta fija `cotizador-admin:0.1`, daba 0 de 6. En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

No se provocó un `503` por la interfaz web contra el contenedor en marcha, porque eso exige que Gemini falle de verdad: se probó con el cliente real dentro del contenedor y con `TestClient`. Tampoco se evaluaron el tráfico concurrente, la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba, ni dos scripts del equipo corriendo a la vez sobre `logs/rag_local.jsonl`; en ese caso todavía pueden perderse líneas si el archivo rota. La rotación de `logs/rag.jsonl` (hoy al 82 % de 1 MB) no ocurrió durante la corrida.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README.
