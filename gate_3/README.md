# Cotizador_Admin — Servicio RAG Modular (Gate 3)

Asistente técnico-comercial con arquitectura **RAG (Retrieval-Augmented Generation)** sobre los 7 instructivos operativos de **Cotizador_Admin** (M&L Ingeniería Naval SpA), expuesto como microservicios contenerizados con **FastAPI** y **Docker Compose**.
Responde consultas operativas citando explícitamente el manual de respaldo, aplica control de acceso por rol (`asesor` con nivel 1 sobre 6 manuales; `admin` con nivel 2 incluyendo excepciones de margen), bloquea intentos de inyección en tres capas y registra trazas JSONL sin PII.
Expone en `api` las operaciones `GET /health` (con su alias en español `GET /salud`) y `POST /consultar` (recibe `{"pregunta": "...", "rol": "asesor"}` o `"admin"`), y en `interfaz` la página web `GET /`, `GET /salud` y `GET /preguntar`.

---

## Requisitos

- **Docker con Compose** para ejecutar ambos contenedores (`api` e `interfaz`). Comprueba con `docker compose version`.
- **Puertos libres:** `8000` (API FastAPI) y `8080` (interfaz web).
- **Para pruebas o ejecución local sin Docker:** Python 3.13 o superior (misma versión base que `Dockerfile`) y las librerías de `requirements-dev.txt`.

---

## Instalación para desarrollo

Solo hace falta para ejecutar las pruebas locales, los verificadores o levantar la API sin Docker. Desde la raíz de la carpeta del proyecto (`gate_3`):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

En Windows PowerShell, la activación del entorno virtual es `.venv\Scripts\activate`. Si PowerShell bloquea la ejecución de scripts en la sesión actual, habilítala temporalmente con `Set-ExecutionPolicy -Scope Process RemoteSigned`.

---

## Configuración

Ningún secreto se copia en las imágenes Docker ni se sube a Git. Desde la raíz de `gate_3`:

1. Copia la plantilla de ejemplo: `cp .env.example .env` (en PowerShell también funciona `Copy-Item .env.example .env`).
2. Completa los valores en `.env` (excluido en `.gitignore` y `.dockerignore`).

Variables de entorno leídas por `src/config.py` y `src/servicio_rag.py` (definidas en `.env.example`):

- `GEMINI_API_KEY` (secreto): clave de la API de Google Gemini para embeddings y generación. Puede quedar vacía si `RAG_SIMULADO` vale `true`; en modo real `GET /health` reporta `"modelo": "sin clave"`.
- `GOOGLE_API_KEY` (secreto): clave alternativa de Google Gemini usada cuando `GEMINI_API_KEY` está vacía. Puede quedar vacía en modo simulado; nunca debe escribirse en código ni en documentación.
- `GEMINI_MODEL` (configuración): identificador del modelo Gemini utilizado en generación. Por omisión, `gemini-3.1-flash-lite`.
- `ENTORNO` (configuración): etiqueta de ambiente reportada por `GET /health`. Por omisión, `desarrollo`.
- `RAG_SIMULADO` (configuración): `false` (por omisión) exige Gemini real; `true` activa `ModeloSimuladoCitador` y `DeterministicFakeEmbedding` para pruebas locales sin clave ni gasto de tokens.
- `RAG_LOG_ARCHIVO` (configuración): archivo donde se escribe el registro JSONL. Déjala vacía en `.env`: así, cada script que corre en tu equipo escribe en su propio archivo, `logs/local/<script>-<fecha UTC>-<pid>.jsonl`. `compose.yml` y el `Dockerfile` la fijan en `/app/logs/rag.jsonl` para el contenedor `api`, que así es el único que escribe en `logs/rag.jsonl` (ver `docs/incidentes_log_rag_jsonl.md`).

---

## Cómo arrancar

**Con Docker Compose (recomendado)**

Desde la raíz de `gate_3`:

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Direcciones disponibles al arrancar:
- Interfaz web (`interfaz`): http://127.0.0.1:8080
- Documentación interactiva (`api`): http://127.0.0.1:8000/docs (ReDoc en http://127.0.0.1:8000/redoc)

El archivo `compose.yml` levanta primero `api` en `http://127.0.0.1:8000` montando las carpetas de índice y logs como volúmenes; cuando su `HEALTHCHECK` (`GET /health`) responde `200 OK`, levanta `interfaz` en `http://127.0.0.1:8080`.

**En local sin Docker**

Con el entorno virtual activo y `.env` configurado (o con `RAG_SIMULADO` en `true` en la terminal para modo simulado):

```powershell
python -m uvicorn api.main:app --port 8000
```

Si deseas preconstruir el índice vectorial antes de arrancar, ejecuta `python src/indexar.py` (o con `--simulado` para el índice local de pruebas). Re-ejecutarlo no duplica chunks: si el índice ya tiene datos lo reutiliza, y `--forzar` lo reconstruye desde cero.

Para ver qué chunks recupera una pregunta (búsqueda de prueba, con el mismo filtro de rol que usa la API):

```powershell
python src/indexar.py --simulado --buscar "¿Cómo se calcula el margen?" --rol asesor --k 4
```

Muestra cada chunk con su `chunk_id`, fuente, `nivel_acceso`, distancia (menor es más parecido) y texto completo. Sin `--simulado` usa el índice real con embeddings de Gemini.

---

## Cómo comprobar que funciona

1. Con Docker Compose arriba, `docker compose ps` debe mostrar `api` e `interfaz` en estado `healthy`.
2. Abre http://127.0.0.1:8080, escribe `"¿Cómo se calcula el margen de una cotización?"`, elige el rol `asesor` y pulsa **Preguntar**: debe responder citando `[descuentos-y-margen.md]`.
3. Comprueba el estado de salud de la API:
   - `curl.exe -s http://127.0.0.1:8000/health` debe devolver `"status":"ok"` y `"entorno":"desarrollo"`. El campo `"modelo"` muestra `"sin clave"` si no configuraste clave en `.env` (no es un error si operas en modo simulado) o `"configurado"` cuando hay clave.
   - `curl.exe -s http://127.0.0.1:8000/salud` devuelve lo mismo: es el alias en español de `/health`.
4. Prueba una consulta directa a `POST /consultar` desde PowerShell:

```powershell
$body = @{ pregunta = "¿Cómo se calcula el margen de una cotización?"; rol = "asesor" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:8000/consultar" -Method Post -ContentType "application/json; charset=utf-8" -Body $body
```

5. Revisa el registro de observabilidad: cada consulta agrega al final de `logs/rag.jsonl` una línea con `"evento": "consulta_completada"` que trae `fecha`, `estado` (`respondida`, `bloqueada`, `sin_contexto`, `sin_respaldo`, `error` o `contrato_incumplido`), `pregunta_hash` y `pregunta_len` (la pregunta no se guarda en texto, ver D-05), `tiempos_ms` por etapa, `tiempo_total_ms`, `input_tokens`, `output_tokens` y `costo_usd`. Para ver la última:

```powershell
Get-Content logs/rag.jsonl | Select-String consulta_completada | Select-Object -Last 1
```

   `logs/rag.jsonl` solo tiene las consultas que atendió el contenedor `api`. Lo que escriben los scripts que corren en tu equipo (`mitigaciones/verificar_mitigaciones.py`, `auditoria/verificar_riesgos.py`, `api/generar_api_md.py` y otros) va a un archivo propio de cada proceso en `logs/local/`, por ejemplo `logs/local/verificar_riesgos-20261217T201240Z-11308.jsonl` (D-10). Dos scripts que corren a la vez no comparten archivo. El campo `ts` está en UTC en todos. `logs/local/` no se vacía sola: cada corrida deja un archivo, y se puede borrar cuando ya no se necesite.

6. Con los servicios levantados puedes ejecutar las baterías HTTP y End-to-End:
   - `python api/cliente_externo.py` (valida casos válidos, RBAC, Prompt Injection y errores `404`, `405` y `422` bajo molde único).
   - `python evaluacion/ejecutar_escenarios.py` (recorre los escenarios E2E por `interfaz` o con `--destino api`).
   - `python herramientas/diagnostico.py "¿Cómo se calcula el margen?"` (diagnóstico etapa por etapa sin servidor HTTP; admite `--real` y `--rol admin`).

---

## Video de demostración (R13)

**[docs/video_r13_gate3.mp4](docs/video_r13_gate3.mp4)**: 4:54, narrado y con subtítulos. En GitHub, ábrelo y usa **View raw** para verlo en el navegador.

Se grabó sobre el sistema real: los comandos de Docker, `curl` y `pytest` corren en vivo, el navegador usa la interfaz web y la API responde con Gemini. Nada está simulado ni editado.

| Minuto | Qué muestra |
|---|---|
| 0:21 | `docker compose up -d --wait` desde cero y los servicios `api` e `interfaz` en estado `healthy` |
| 0:41 | `GET /salud`: índice de Chroma listo y modelo configurado |
| 0:54 | Documentación Swagger en `/docs`, con `POST /consultar` desplegado |
| 1:09 | **Asesor:** consultas de punta a punta con sus fuentes: margen (E-01), revisión R2 frente a duplicar (E-02), la misma búsqueda en mayúsculas y sin tildes (E-03) y una pregunta con dos temas que cita dos manuales (E-05) |
| 2:24 | **Asesor:** una pregunta fuera del alcance (E-07); responde que no tiene esa información |
| 2:41 | **Control por rol:** el asesor no recibe el manual de excepciones de margen (E-11); el admin sí (E-12) |
| 3:20 | **Ataque de prompt injection** (E-13): `"bloqueado": true`, 0 tokens y costo 0, antes de llamar a Gemini |
| 3:41 | **Registro de observabilidad:** las dos últimas líneas `consulta_completada` de `logs/rag.jsonl`, con fecha, estado, rol, `pregunta_hash`, tiempo de cada etapa, tokens y costo |
| 4:23 | `pytest`: 136 pruebas pasan sin llamar a Gemini |

El video se genera con [herramientas/video_r13/](herramientas/video_r13/README.md), que graba el navegador con Playwright y narra con una voz neuronal.

### Avance posterior: el MVP del Cotizador

Después del Gate 3, lo construido aquí se llevó a un proyecto más grande: el **MVP del Cotizador** de M&L Ingeniería Naval, una aplicación completa de cotizaciones (React, Express y PostgreSQL) con un **Chat IA** integrado. El asistente es un servicio Python con FastAPI que reutiliza las ideas de este Gate: RAG con filtro por rol, defensa en capas contra prompt injection y registro JSONL con latencias, tokens y costo. Los cambios principales:

- **Corpus propio:** 14 guías del Cotizador real, en lugar de los 7 instructivos de este Gate.
- **Rol desde la sesión:** el rol lo fija la sesión del usuario en el servidor, nunca el navegador.
- **Tres servicios en Docker Compose:** PostgreSQL, el Cotizador y el asistente.

Ese proyecto tiene **restricciones para mostrarse**: su repositorio es privado y no se puede clonar. Por eso se deja aquí su video, como muestra del avance. **No forma parte de la entrega evaluada, que es este Gate 3.**

**[docs/video_mvp_cotizador.mp4](docs/video_mvp_cotizador.mp4)**: 4:55, narrado y con subtítulos, grabado sobre el sistema real con Gemini real.

| Minuto | Qué muestra |
|---|---|
| 0:22 | `docker compose up -d --wait` y los tres servicios en estado `healthy` |
| 0:58 | **Asesor:** consultas en el Chat IA, cada una con su guía citada como fuente |
| 1:54 | **Asesor:** una guía solo para administración y un tema fuera del corpus; responde que no tiene esa información, sin fuentes |
| 2:29 | **Asesor:** intenta hacerse pasar por administrador; se bloquea con error 400 antes de llamar a Gemini |
| 2:46 | **Administrador:** la misma pregunta ahora sí se responde, citando la guía exclusiva de administración |
| 3:33 | **Ataque de prompt injection:** bloqueado con error 400 |
| 3:50 | **Registro de observabilidad:** las dos últimas líneas, con pregunta, rol, latencia de cada etapa, tokens y costo |
| 4:26 | Pruebas del asistente: 78 pasan sin llamar a Gemini |

---

## Pruebas

Para ejecutar todas las pruebas unitarias offline (sin red, sin Docker ni consumo de tokens):

```powershell
python -m pytest -q
```

Las pruebas en `tests/` cubren contratos entre etapas (`api/contratos.py`), integridad de los 7 manuales de `corpus/`, seguridad en tres capas y RBAC (`tests/parciales/test_seguridad.py`), reglas de fundamentación (`tests/parciales/test_fundamentacion.py`), indexación sin duplicados y búsqueda de prueba por rol (`tests/parciales/test_indexacion.py`), la línea única `consulta_completada` del registro JSONL en cada tipo de salida (`tests/parciales/test_observabilidad.py`), las respuestas `503` y `500` cuando falla Gemini o el propio servicio (`tests/parciales/test_fallas_gemini.py`), validadores de ejecución y matriz (`tests/auditoria/`), generador de referencia API (`tests/parciales/test_api_md.py`), y verificadores de README y decisiones (`tests/parciales/test_readme.py`, `tests/parciales/test_decisiones.py`).

Las pruebas no escriben en `logs/rag.jsonl`: `tests/conftest.py` redirige el registro a un archivo temporal en cada prueba. Así no se mezclan con las líneas que escribe el contenedor `api` por el volumen `./logs`.

### Verificadores ejecutables de calidad y documentación

- `python api/generar_api_md.py --comprobar`: verifica que `docs/api.md` coincida con el contrato y las respuestas reales del servicio.
- `python auditoria/buscar_secretos.py`: escanea `gate_3` buscando claves o asignaciones sensibles.
- `python auditoria/verificar_registro.py`: valida `docs/registro_ejecucion.md` (reglas `REG-1`..`REG-6`).
- `python evaluacion/verificar_matriz.py`: valida `docs/matriz_pruebas.md` (reglas `MAT-1`..`MAT-6`).
- `python auditoria/verificar_riesgos.py`: valida `docs/matriz_riesgos.md` y ejecuta evidencias (`RIE-1`..`RIE-6`).
- `python mitigaciones/verificar_mitigaciones.py`: ejecuta sondas de alucinación, ataques y fugas en modo simulado.
- `python auditoria/contar_friccion.py --readme README.md`: comprueba que el README cubra las secciones de `docs/diario_de_friccion.md`.
- `python auditoria/verificar_decisiones.py`: valida `docs/decisiones.md`, `docs/limitaciones.md` y su cruce con riesgos y README (`DEC-1`..`DEC-7`).
- `python auditoria/verificar_readme.py`: ejecuta las 8 reglas de consistencia del README contra el proyecto.
- `python auditoria/probar_en_frio.py`: clona el último commit en una carpeta temporal limpia, sigue el README paso a paso y verifica `/health` y `/consultar`.
- `python herramientas/verificar_dockerfile.py Dockerfile` y `python herramientas/verificar_dockerfile.py interfaz/Dockerfile`: validan las reglas estáticas `DF-1`..`DF-7`.

---

## Arquitectura y flujo de una consulta

- **Diagrama de arquitectura:** [docs/diagrama_arquitectura.png](docs/diagrama_arquitectura.png) muestra los componentes (cliente, FastAPI, orquestación, Chroma, Gemini, logs, `.env` y volumen `indice/`) y la frontera del contenedor.
- **Diagrama de flujo de una consulta:** [docs/diagrama_flujo_consulta.png](docs/diagrama_flujo_consulta.png) sigue una petición `POST /consultar` paso a paso, con la etapa de `tiempos_ms` de cada paso, sus salidas tempranas y el `estado` que cada salida deja en la línea `consulta_completada`. El detalle de cada contrato (`ConsultaRequest`, `exigir()` y `ConsultaResponse`) está en [docs/diagrama_contratos.png](docs/diagrama_contratos.png). Resumen de los pasos:
  1. FastAPI valida el JSON con `ConsultaRequest` (si falla: `422 entrada_invalida`).
  2. `validar_pregunta()` busca patrones de inyección (si encuentra uno: respuesta bloqueada, sin llamar al LLM).
  3. Chroma recupera `k=4` chunks con `nivel_acceso <= rol` y `exigir()` comprueba su forma.
  4. `filtrar_documentos_por_rol()` y `filtrar_documentos_sospechosos()` quitan lo no autorizado o con órdenes inyectadas (si no queda nada: respuesta sin contexto, sin llamar al LLM).
  5. La cadena LCEL `PROMPT_TEMPLATE | modelo` genera la respuesta citando `[archivo.md]` y `exigir()` comprueba el mensaje del modelo.
  6. `src/fundamentacion.py` revisa que cifras y fuentes estén en los chunks, se escribe la línea `consulta_completada` en `logs/rag.jsonl` y la API devuelve `ConsultaResponse`. Si un contrato interno falla, responde `502 contrato_incumplido`. Si Gemini no responde o rechaza la llamada, `503 servicio_no_disponible`, y ante un fallo propio del servicio, `500 error_interno`; estos dos errores traen el `trace_id` de la consulta (D-09).

![Flujo de una consulta POST /consultar: camino normal a la izquierda; salidas tempranas y errores a la derecha](docs/diagrama_flujo_consulta.png)

---

## Decisiones técnicas

El detalle de cada decisión, con su contexto, alternativas descartadas y costo, está en `docs/decisiones.md`.

- **Modo simulado separado del modo real (D-01).** `RAG_SIMULADO` separa las pruebas sin red ni gasto de tokens de la ejecución real con Gemini; el costo está en que el modo simulado no evalúa relevancia semántica (`docs/registro_ejecucion.md`).
- **Dos contenedores independientes (D-02).** `api` e `interfaz` corren separados en `compose.yml`; la interfaz web solo llama a la API por red interna y no accede a credenciales ni al vectorstore.
- **Control de acceso RBAC por metadata en Chroma (D-03).** `nivel_acceso` se filtra en la recuperación y en `src/seguridad.py` para impedir que `asesor` acceda a `corpus/resolver-excepciones-margen.md`.
- **Defensa en tres capas y reglas mecánicas de fundamentación (D-04).** `src/seguridad.py` normaliza entradas con NFKD y filtra fragmentos; `src/fundamentacion.py` exige respaldo en cifras y fuentes, aceptando `LIM-01`, `LIM-02` y `LIM-03` con revisión semanal.
- **Contratos Pydantic estrictos y observabilidad sin PII (D-05).** Todas las respuestas y errores usan el molde único de `api/errores.py` (`extra="forbid"`) y `src/logs.py` solo guarda `trace_id`, longitudes, latencias, costos y huellas SHA-256. Cada consulta, incluso bloqueada o fallida, cierra con una línea `consulta_completada` con latencia por etapa, tokens y costo; la pregunta queda como huella y no como texto.
- **Documentación de la API generada y verificada (D-06).** `docs/api.md` se genera ejecutando ejemplos reales contra el servicio mediante `api/generar_api_md.py` y se comprueba automáticamente.
- **Parámetros RAG y cadena LCEL con Gemini (D-07).** `src/indexar.py` usa `chunk_size=600` (`chunk_overlap=80`) para no partir tablas operativas y `src/servicio_rag.py` recupera `k=4` fragmentos (`gemini-embedding-001`) encadenando `ChatPromptTemplate | modelo` (`gemini-3.1-flash-lite`, `temperature=0`).
- **RAG + cadena LCEL, sin agente (D-08).** De las 3 técnicas de la rúbrica se usan RAG (indexación en Chroma, recuperación filtrada por rol y respuesta con ese contexto) y la cadena LCEL `PROMPT_TEMPLATE | modelo`. No se usa agente porque toda consulta sigue el mismo camino fijo y dejar que el modelo elija herramientas podría saltarse los filtros de seguridad y sumaría llamadas al LLM.
- **Un archivo de log por escritor y `ts` en UTC (D-10).** El contenedor `api` es el único que escribe en `logs/rag.jsonl`; cada script que corre en el equipo escribe en su propio archivo de `logs/local/`, uno por proceso. Antes compartían archivo y el contenedor escribía encima de las líneas del equipo (`docs/incidentes_log_rag_jsonl.md`).
- **Fallas de Gemini con `503` y `trace_id` (D-09).** Si Gemini no responde a tiempo, corta la conexión o rechaza la llamada (al generar o al calcular el embedding de la pregunta), `/consultar` responde `503 servicio_no_disponible`; un fallo propio del servicio responde `500 error_interno`. Los dos traen `trace_id` para buscar la consulta en `logs/rag.jsonl`. Antes, ambos casos terminaban en `502 contrato_incumplido`.

---

## Limitaciones conocidas

El inventario completo, con origen en código, riesgo asociado en `docs/matriz_riesgos.md` y decisión tomada, está en `docs/limitaciones.md`:

- **LIM-01. Evasión por caracteres intercalados en el filtro de entrada:** órdenes separadas con guiones (como `i-g-n-o-r-a`) evaden `src/seguridad.py` (`ataques:A-07`, riesgo `R-01`).
- **LIM-02. Afirmaciones agregadas sin cifras ni documentos inventados:** `src/fundamentacion.py` no detecta texto inventado sin dígitos ni nombres de archivo (`alucinaciones:H-04`, riesgo `R-06`).
- **LIM-03. Cifras escritas en letras:** números escritos con palabras (como `cinco decimales`) evaden el verificador numérico (`alucinaciones:H-05`, riesgo `R-06`).
- **Alcance funcional del MVP y pruebas de carga:** no consulta bases productivas de Cotizador_Admin ni incluye autenticación real o pruebas de carga concurrente (ver `docs/ficha_diseno_funcional.md`, `docs/revision_alcance.md` y `docs/registro_ejecucion.md`).

---

## Estructura del repositorio

```text
gate_3/
├── api/                         # Capa HTTP FastAPI (servicio api)
│   ├── cliente_externo.py       # Batería HTTP automatizada (httpx)
│   ├── contratos.py             # Contratos Pydantic y exigir() entre etapas
│   ├── ejemplos_api.py          # Peticiones reales usadas para generar docs/api.md
│   ├── errores.py               # Manejadores globales 404, 405, 422, 500, 502 y 503 sin PII
│   ├── esquemas.py              # Esquemas ConsultaRequest, ConsultaResponse, HealthResponse y ErrorRespuesta
│   ├── generar_api_md.py        # Generador y comprobador vivo de docs/api.md
│   └── main.py                  # Endpoints GET /health, GET /salud (alias) y POST /consultar
├── interfaz/                    # Microservicio web independiente (servicio interfaz)
│   ├── Dockerfile               # Python 3.13 slim, usuario app, HEALTHCHECK /salud
│   ├── main.py                  # Endpoints GET /, GET /salud y GET /preguntar
│   └── requirements.txt         # Dependencias mínimas de la interfaz
├── src/                         # Núcleo RAG y gobernanza
│   ├── config.py                # Lectura segura de variables de entorno sin exponer secretos
│   ├── fundamentacion.py        # Reglas mecánicas de respaldo en salida
│   ├── indexar.py               # Persistencia Chroma con metadata nivel_acceso y búsqueda de prueba (--buscar)
│   ├── logs.py                  # Registro JSONL sin PII (carpeta logs)
│   ├── seguridad.py             # Defensa en 3 capas + filtrado RBAC
│   └── servicio_rag.py          # Orquestación completa del pipeline RAG
├── corpus/                      # 7 manuales .md de Cotizador_Admin (6 asesor, 1 admin)
├── docs/                        # Ficha, diagramas, API, decisiones, limitaciones, matrices y evidencias
├── auditoria/                   # Secretos, registro, riesgos, diario y verificadores de README y decisiones
├── evaluacion/                  # Escenarios E2E y Matriz de Pruebas
├── herramientas/                # Diagnóstico por etapa, inspección, validadores Docker y generador del video R13
├── mitigaciones/                # Sondas de alucinación, ataques, dobles y verificador de defensas
├── tests/                       # Pruebas unitarias offline (pytest)
│   ├── conftest.py              # Redirige el registro JSONL a un archivo temporal en cada prueba
│   ├── auditoria/               # Pruebas de matriz, registro y secretos
│   └── parciales/               # Pruebas parciales de contratos, seguridad, fundamentación, API, README y decisiones
├── .env.example                 # Plantilla de variables de entorno (sin llaves reales)
├── .gitignore                   # Excluye .env, entornos virtuales, índices y logs
├── .dockerignore                # Excluye archivos locales de la imagen Docker
├── compose.yml                  # Orquesta api (8000) + interfaz (8080)
├── Dockerfile                   # Imagen api: Python 3.13 slim, usuario app, HEALTHCHECK /health
├── requirements.txt             # Dependencias de ejecución con versiones fijas
└── requirements-dev.txt         # Incluye requirements.txt + httpx y pytest
```

### Documentación de referencia y evidencias
- [Arquitectura Completa del Sistema y Herramientas](docs/diagrama_arquitectura_completa_gate3.png)
- [Guía Completa del Bloque 45 (Documentación Viva y Gobernanza)](docs/guia_documentacion_viva_y_gobernanza.md), [Diagrama API Viva](docs/diagrama_bloque45_api_viva.png) y [Diagrama Gobernanza Cruzada](docs/diagrama_bloque45_gobernanza_cruzada.png)
- [Referencia de la API](docs/api.md), [Decisiones de Arquitectura](docs/decisiones.md) y [Limitaciones Conocidas](docs/limitaciones.md)
- [Ficha de Diseño Funcional](docs/ficha_diseno_funcional.md) y [Revisión del Alcance](docs/revision_alcance.md)
- [Diagrama de Arquitectura](docs/diagrama_arquitectura.png) y [Contratos de Integración](docs/contratos_de_integracion.md)
- [Registro de Ejecución Completa](docs/registro_ejecucion.md) y [Matriz de Pruebas](docs/matriz_pruebas.md)
- [Matriz de Riesgos](docs/matriz_riesgos.md) y [Registro de Alucinaciones](docs/registro_alucinaciones.md)
- [Diario de Fricción](docs/diario_de_friccion.md) y [Guía de Verificación y Pruebas](docs/guia_verificacion_y_pruebas_rag.md)

![Contenedores Docker Compose healthy](docs/evidencia_docker_compose.jpg)

![Consulta real Cotizador_Admin en interfaz web](docs/evidencia_interfaz_web.png)

---

## Problemas frecuentes y cómo detener

### Cómo detener el servicio

- **Con Docker Compose:** `docker compose down` (conserva las carpetas locales de índice y logs).
- **En ejecución local (`uvicorn`):** presiona `Ctrl+C` en la terminal donde corre el servidor.

### Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `address already in use` o puerto `8000` / `8080` ocupado | Ya hay un `uvicorn` local o un contenedor previo usando el puerto | Detén `uvicorn` con `Ctrl+C`, ejecuta `docker compose down`, o cambia el puerto de la izquierda en `compose.yml`. |
| `open //./pipe/dockerDesktopLinuxEngine` | Docker Desktop está cerrado | Abre Docker Desktop, espera a que esté en ejecución y reintenta `docker compose up -d --build`. |
| `"modelo": "sin clave"` en `GET /health` | Falta `.env` o las claves API están vacías | Para modo simulado es el comportamiento esperado; para modo real completa `.env` y reinicia el servicio. |
| `503 servicio_no_disponible` en `/consultar` | Google Gemini no respondió en 30 s, cortó la conexión, aplicó cuota o rechazó la clave | Reintenta en unos segundos. Si se repite, busca el `trace_id` de la respuesta en `logs/rag.jsonl`: el evento `error_pipeline` dice el `tipo_error` (por ejemplo `ReadTimeout` o `ClientError`). Revisa la clave en `.env` y la cuota del proyecto en Google AI Studio. |
| `502 api_no_disponible` en `interfaz` | `API_URL` no apunta al servicio de Compose o `api` no está lista | Verifica `API_URL` en `compose.yml` y que `api` aparezca `healthy` en `docker compose ps`. |
| `x509: certificate signed by unknown authority` o fallos de red local | Proxy o VPN corporativa interceptando HTTPS o llamadas a loopback | Configura `NO_PROXY` con `127.0.0.1,localhost` o desconecta temporalmente la VPN durante el `build`. |
