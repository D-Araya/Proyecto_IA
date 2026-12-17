# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 06:43:40 |
| Commit del código | ae70140 (sin cambios) |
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
- Pruebas automáticas: 94 pasan, 0 fallan.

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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `ae70140` (el código de `api/` y `src/` es el de `3524dbf`, con la imagen `cotizador-admin/api:0.2` reconstruida), junto con las 94 pruebas de `pytest` y la batería `api/cliente_externo.py` (12/12, incluido el caso nuevo `V-05` de `GET /salud`). La corrida anterior en vivo era del Bloque 42; en la primera corrida de hoy, sobre `c780ced`, E-05 falló porque Gemini citó los bloques del contexto como `[2]` y `[3]` y `src/fundamentacion.py` (agregado en el Bloque 43) los tomó como cifras inventadas, reemplazando una respuesta correcta por "no tengo información". Se corrigió en `3524dbf` y E-05 se repitió tres veces contra la API, siempre con sus dos fuentes. En `logs/rag.jsonl` (volumen del contenedor) cada consulta dejó una sola línea `consulta_completada`, y las bloqueadas registran `validacion_entrada` con costo 0. En las 32 consultas reales de la sesión, la etapa `generacion` tuvo mediana 4,0 s y máximo 16,2 s (la primera tras levantar el contenedor), y 12 de 32 superaron el presupuesto `RNF-01` (< 6 s). En una corrida anterior aparecieron 2 líneas cortadas en `logs/rag.jsonl` porque `pytest` en el host escribía en el mismo archivo que el contenedor; desde `ae70140`, `tests/conftest.py` manda los registros de las pruebas a un archivo temporal, y en esta corrida las 53 líneas nuevas son JSON válido y todas vienen del contenedor (11 consultas, 11 líneas `consulta_completada`). En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

Esta corrida no evaluó tráfico concurrente, ni la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba, ni fallos intermitentes de red hacia Google Gemini. Las latencias de Gemini se observaron en una sola sesión y no se separó cuánto aporta la red, la cuota del modelo o el arranque en frío.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README. Investigar por qué 12 de 32 generaciones superaron `RNF-01`.
