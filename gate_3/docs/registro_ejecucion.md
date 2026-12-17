# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 18:25:47 |
| Commit del código | b1db623 (sin cambios) |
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
- Pruebas automáticas: 109 pasan, 0 fallan.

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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `b1db623`, con la imagen `cotizador-admin/api:0.2` reconstruida, junto con las 109 pruebas de `pytest`, la batería `api/cliente_externo.py` (12/12) y `mitigaciones/verificar_mitigaciones.py` (17/17). `b1db623` aplica la decisión D-09. En la corrida anterior, sobre `c9aeedc`, Gemini no respondió en 30 s (`ReadTimeout`) en E-05 y la API devolvió `502 contrato_incumplido`. Ahora una falla de Gemini responde `503 servicio_no_disponible` con `trace_id`, y un fallo propio del servicio, `500 error_interno`. Se comprobó con el cliente real de Gemini, en el host y dentro del contenedor (`google-genai` 2.30.1 y 2.34.0): una clave inválida (`GoogleInvalidRequestError`) y un límite de tiempo de 1 ms (`ConnectTimeout`/`ConnectError`) se clasifican como `servicio_externo`. En `logs/rag.jsonl`, el contenedor escribió 71 líneas JSON válidas: 15 consultas, cada una con una sola línea `consulta_completada` (13 `respondida`, 2 `bloqueada`). La etapa `generacion` tuvo un máximo de 2,9 s y ninguna superó `RNF-01` (< 6 s). El log tiene una línea cortada nueva (la 2997), además de las 2 antiguas. Su causa: `verificar_mitigaciones.py` corre en el host y escribe en el mismo archivo que el contenedor; con Docker Desktop en Windows, el contenedor no ve a tiempo lo que agrega el host y escribe encima. Se perdieron líneas del host (consultas simuladas de las mitigaciones); las del contenedor están completas. En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

No se provocó un `503` por la interfaz web contra el contenedor en marcha: eso exige que Gemini falle de verdad. Se probó con el cliente real dentro del contenedor y con `TestClient`. Tampoco se evaluaron el tráfico concurrente ni la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba. Las latencias de Gemini se observaron en tres corridas, sin separar cuánto aportan la red, la cuota del modelo o el arranque en frío.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README. Hacer que los scripts del host (`verificar_mitigaciones.py`, `generar_api_md.py`, `diagnostico.py`) escriban en su propio archivo de log y no en el que usa el contenedor.
