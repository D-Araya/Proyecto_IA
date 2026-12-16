# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-16 06:39:04 |
| Commit del código | 172bd4e (sin cambios) |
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
- Pruebas automáticas: 15 pasan, 0 fallan.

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

Los 13 escenarios pasaron por la interfaz web (:8080 -> api :8000) contra Chroma y Google Gemini reales en el primer intento (895 tokens medidos en E-01), junto con las 15 pruebas automáticas de `pytest` (incluidas las pruebas de la Matriz de Pruebas del Bloque 42 y `test_6` de tildes NFD). Tras reconstruir la imagen `cotizador-admin/api:0.2`, también se ejecutó `ejecutar_matriz.py --url http://127.0.0.1:8000` obteniendo `6 de 6` escenarios cumplidos (`MP-01`..`MP-06` en `docs/matriz_pruebas.md`), confirmando en el servicio vivo la corrección `sin_tildes` NFD en `src/seguridad.py`, el control RBAC entre `asesor` y `admin`, y el rechazo Pydantic HTTP 422 sin consumo de tokens; además, en equipos con proxy corporativo se requiere incluir `127.0.0.1,localhost` en `NO_PROXY` para las llamadas locales.

## Qué no se probó

Esta corrida no evaluó tráfico concurrente con múltiples consultas simultáneas, ni degradación controlada activando `RAG_SIMULADO` con contenedores arriba, ni la tolerancia frente a fallos intermitentes de red hacia la API externa de Google Gemini.

## Siguiente paso

Avanzar al Bloque 43 implementando escenarios de riesgo, detección y documentación de alucinaciones y verificación de mitigaciones sobre respuestas del RAG.
