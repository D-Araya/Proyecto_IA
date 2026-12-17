# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 20:52:05 |
| Commit del código | 5ffe77b (sin cambios) |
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
- Pruebas automáticas: 136 pasan, 0 fallan.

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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `5ffe77b`, con la imagen `cotizador-admin/api:0.2` reconstruida, junto con las 136 pruebas de `pytest`. `5ffe77b` corrige un fallo que encontró `auditoria/probar_en_frio.py`: en un clon limpio, `generar_api_md.py --comprobar` daba `docs/api.md` por desactualizado, porque el ejemplo de `/health` leía `indice_listo` del `indice/` local, que no está en git. Ahora los ejemplos de `/health` y `/salud` declaran el estado del índice y el generador lo simula. Con eso, la prueba en frío pasó 5 de 5 (clon, instalación, 136 pruebas, arranque y consulta); antes daba 2 de 3. El commit anterior, `fec36e3`, completó D-10: cada proceso del equipo escribe en su propio archivo de `logs/local/` y el contenedor es el único que escribe en `logs/rag.jsonl`; la comprobación con dos y tres procesos a la vez está en `docs/incidentes_log_rag_jsonl.md` (sección 7.2). En esta corrida, `rag.jsonl` recibió 53 líneas, todas del contenedor (LF) y JSON válido: 11 consultas con una sola línea `consulta_completada` cada una (10 `respondida`, 1 `bloqueada`). Ni la corrida ni `pytest` crearon archivos en `logs/local/`. Una de las 10 consultas respondidas tardó 10,5 s en total (9,3 s en la etapa `generacion`); las otras 9 tardaron menos de 4,6 s, así que `RNF-01` (al menos 9 de cada 10 bajo 6 s) se cumple justo en el límite. En la corrida sobre `fec36e3` pasó lo mismo con otra consulta (9,4 s, la respuesta más larga), y antes la etapa `generacion` no pasaba de 2,2 s: las lentas no son siempre la misma pregunta, lo que apunta a la latencia de Gemini. En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

No se provocó un `503` por la interfaz web contra el contenedor en marcha, porque eso exige que Gemini falle de verdad: se probó con el cliente real dentro del contenedor y con `TestClient`. Tampoco se evaluaron el tráfico concurrente contra la API, la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba, ni más de tres procesos escribiendo logs a la vez. No se investigó la causa de las dos consultas de más de 6 s. La prueba en frío levanta el servicio con `uvicorn` en modo simulado, no con Docker. La rotación de `logs/rag.jsonl` (hoy al 91 % de 1 MB) no ocurrió durante la corrida.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README.
