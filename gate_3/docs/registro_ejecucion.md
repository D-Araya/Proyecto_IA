# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-17 18:14:18 |
| Commit del código | c9aeedc (sin cambios) |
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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales sobre el commit `c9aeedc`, junto con las 94 pruebas de `pytest`. Desde `ae70140` solo cambiaron el README y los diagramas, así que la imagen `cotizador-admin/api:0.2` es la misma de la corrida anterior (su código de `api/` y `src/` es el de `3524dbf`). Fue el segundo intento sobre este commit. En el primero, E-05 falló con HTTP 502: Gemini no respondió en 30 s (`ReadTimeout` en la etapa `generacion`), el servicio registró `estado=error` y la API devolvió `502 contrato_incumplido`, porque el resultado de error trae un campo `error` que `ResultadoRAGContrato` no acepta. Ese 502 es el comportamiento que muestra `docs/diagrama_flujo_consulta.png`. En el segundo intento, las 53 líneas nuevas de `logs/rag.jsonl` (volumen del contenedor) son JSON válido: 11 consultas y 11 líneas `consulta_completada` (10 `respondida`, 1 `bloqueada`). La etapa `generacion` tuvo un máximo de 2,3 s y ninguna superó el presupuesto `RNF-01` (< 6 s). Antes de hoy, en las 32 consultas reales de la sesión anterior, 12 lo habían superado (mediana 4,0 s, máximo 16,2 s). Desde `ae70140`, `tests/conftest.py` manda los registros de las pruebas a un archivo temporal, así que `pytest` en el host ya no escribe en el log del contenedor. En equipos con proxy corporativo hay que incluir `127.0.0.1,localhost` en `NO_PROXY`.

## Qué no se probó

Esta corrida no evaluó tráfico concurrente ni la degradación controlada activando `RAG_SIMULADO` con los contenedores arriba. Un fallo de red hacia Google Gemini apareció solo una vez (el `ReadTimeout` del primer intento) y no se reprodujo a propósito; no se sabe con qué frecuencia ocurre. Las latencias de Gemini se observaron en dos sesiones y no se separó cuánto aporta la red, la cuota del modelo o el arranque en frío.

## Siguiente paso

Grabar el video demostrativo (R13) mostrando la solución con Docker, una consulta de punta a punta, un ataque de prompt injection bloqueado y la línea `consulta_completada` en `logs/rag.jsonl`, y enlazarlo en el README. Decidir cómo debe responder la API cuando Gemini falla (hoy, `502 contrato_incumplido`) y medir de nuevo la latencia frente a `RNF-01` con más consultas.
