# Diario de fricción del caso modelo

Proyecto seguido: `cotizador-ajeno` (clon de `gate_3/` con un README mínimo de seis líneas).
Cada fila es un momento en que me detuve o tuve que adivinar al intentar instalar, probar y ejecutar el proyecto sin conocimiento previo.

| Nº | Qué pasó | Qué faltaba | Sección |
|---|---|---|---|
| 1 | La carpeta tiene múltiples archivos y subdirectorios (`api/`, `src/`, `auditoria/`, `evaluacion/`, `herramientas/`, `mitigaciones/`, `docs/`, `corpus/`, `tests/`) sin guía de cuáles importan. | Qué hay en cada carpeta importante. | Estructura |
| 2 | El README solo decía `docker compose up`. No indicaba si se necesitaba Docker, qué versión de Python usar ni qué puertos debían estar libres. | Los requisitos previos antes de empezar (Docker, Python 3.13 y puertos 8000 y 8080). | Requisitos |
| 3 | Con un entorno virtual nuevo e instalando `requirements.txt`, `python -m pytest -q` falló con `No module named pytest`. | Los pasos exactos de instalación para desarrollo desde la raíz del proyecto. | Instalación |
| 4 | Instalé `pytest` a mano y falló por falta de `httpx`. Había dos archivos de requisitos (`requirements.txt` y `requirements-dev.txt`) y nada indicaba cuál usar. | Qué archivo de dependencias instalar para pruebas y desarrollo. | Instalación |
| 5 | Sin Docker no supe cómo arrancar el servicio. Lo encontré inspeccionando la última línea del `Dockerfile` (`uvicorn api.main:app`). | El comando para arrancar la API en local sin contenedor. | Cómo arrancar |
| 6 | `GET /health` respondió `"modelo": "sin clave"` y no supe si era un error o el comportamiento esperado sin `.env`. | Qué debe verse cuando todo funciona y qué significa `"sin clave"`. | Cómo comprobar |
| 7 | El archivo `.env.example` estaba oculto por empezar con punto y ninguna variable estaba explicada. | Cada variable de entorno, si es secreto o configuración y su valor por omisión. | Configuración |
| 8 | No supe qué cuerpo JSON enviar a `POST /consultar`: envié un payload incompleto o sin `Content-Type` y devolvió HTTP 422 `entrada_invalida`. | Las operaciones disponibles y el formato JSON que espera cada una. | Descripción |
| 9 | Consulté sobre excepciones de margen sin especificar `rol` y no apareció `resolver-excepciones-margen.md`; solo luego vi los roles permitidos (`asesor` y `admin`). | El parámetro `rol` y los roles válidos que acepta el servicio. | Descripción |
| 10 | Una inyección separada con guiones o una cifra escrita en letras evadió el filtro mecánico; no supe si era un bug nuevo o un límite conocido. | Lo que el sistema no cubre y dónde está documentado (`docs/matriz_riesgos.md`, `docs/registro_alucinaciones.md`). | Limitaciones |
| 11 | Las pruebas locales responden con `ModeloSimuladoCitador` y `DeterministicFakeEmbedding` al activar `RAG_SIMULADO`, sin llamar a Gemini. | Por qué el modo simulado es separado y qué costo o compromiso tiene esa decisión. | Decisiones |
| 12 | Con el puerto 8000 ocupado, `uvicorn` mostró `Application startup complete` y luego falló con `address already in use`. | Qué hacer cuando el puerto 8000 o el 8080 están ocupados y cómo detener el servicio. | Problemas frecuentes |
