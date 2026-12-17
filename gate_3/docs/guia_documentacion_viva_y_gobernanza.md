# Guía completa del Bloque 45: Documentación Viva de Endpoints y Gobernanza Cruzada

Este documento integra, explica paso a paso y vincula todos los artefactos generados en el **Bloque 45** para **Cotizador_Admin (`gate_3/`)**: la referencia ejecutada de la API, el registro de decisiones de arquitectura, el inventario de limitaciones conocidas y sus verificadores automáticos.

---

## 1. Por qué existe este bloque: evitar documentos que mienten en silencio

Un servicio puede pasar todas sus pruebas unitarias y aun así volverse inutilizable para quien llega meses después si su documentación se escribió a mano y quedó desfasada respecto al código.

Este bloque resuelve dos problemas complementarios:

1. **Desfase entre el servicio HTTP y la referencia de endpoints:** si alguien cambia un campo Pydantic, un código de error o una respuesta del pipeline RAG, una guía escrita a mano sigue mostrando el formato viejo sin que nadie se entere. La solución es generar [api.md](api.md) leyendo el contrato OpenAPI del código y ejecutando peticiones reales en memoria.
2. **Decisiones y límites dispersos o invisibles:** si los compromisos técnicos viven solo en la cabeza del autor o en comentarios aislados, quien recibe el sistema no sabe por qué se eligió una arquitectura ni qué fallos conocidos quedaron aceptados. La solución es centralizarlos en [decisiones.md](decisiones.md) y [limitaciones.md](limitaciones.md), y cruzarlos automáticamente contra el código, la matriz de riesgos y el [README técnico](../README.md).

---

## 2. Mapa de documentos y artefactos vinculados

| Artefacto | Tipo | Qué contiene y para qué sirve | Enlace |
|---|---|---|---|
| **Referencia viva de la API** | Documento `.md` generado | Contrato de `/health`, `/salud` y `/consultar`, campos, reglas, 11 ejemplos reales ejecutados y catálogo de errores. | [docs/api.md](api.md) |
| **Decisiones de arquitectura** | Documento `.md` normativo | 7 decisiones (`D-01`..`D-07`) con estado, contexto, decisión, alternativas descartadas y costo. | [docs/decisiones.md](decisiones.md) |
| **Limitaciones conocidas** | Documento `.md` normativo | Inventario (`LIM-01`..`LIM-03`) vinculado a su origen en código, riesgo (`R-01`, `R-06`), efecto y decisión. | [docs/limitaciones.md](limitaciones.md) |
| **README técnico** | Puerta de entrada | Resume `D-01`..`D-07`, lista `LIM-01`..`LIM-03`, enlaza los tres documentos y documenta los verificadores. | [README.md](../README.md) |
| **Peticiones de ejemplo** | Código Python | Lista `EJEMPLOS` (`E-01`..`E-10`) solo con petición y explicación (sin respuestas escritas a mano). | [api/ejemplos_api.py](../api/ejemplos_api.py) |
| **Generador de `api.md`** | Script ejecutable | Lee OpenAPI + ejecuta `EJEMPLOS` en memoria + valida cobertura y desfase con `--comprobar`. | [api/generar_api_md.py](../api/generar_api_md.py) |
| **Verificador de decisiones** | Script ejecutable | Ejecuta las 7 reglas `DEC-1`..`DEC-7` entre código, riesgos, documentos y README. | [auditoria/verificar_decisiones.py](../auditoria/verificar_decisiones.py) |
| **Pruebas del generador API** | Pruebas `pytest` | 16 pruebas offline de formato `curl`/`httpx`, entorno, OpenAPI, `--comprobar` y `sin_ejemplos()`. | [tests/parciales/test_api_md.py](../tests/parciales/test_api_md.py) |
| **Pruebas de decisiones** | Pruebas `pytest` | 15 pruebas offline cubriendo todas las reglas `DEC-1`..`DEC-7` y detección de falsos IDs. | [tests/parciales/test_decisiones.py](../tests/parciales/test_decisiones.py) |

### Documentos previos del proyecto con los que se enlaza
- [Ficha de Diseño Funcional](ficha_diseno_funcional.md) y [Contratos de Integración](contratos_de_integracion.md) (explican la frontera HTTP y las aduanas internas `api/contratos.py`).
- [Matriz de Riesgos](matriz_riesgos.md) (respalda cada limitación con su nivel de riesgo residual y supervisión semanal).
- [Matriz de Pruebas](matriz_pruebas.md), [Registro de Alucinaciones](registro_alucinaciones.md) y [Registro de Ejecución](registro_ejecucion.md).
- [Diario de Fricción](diario_de_friccion.md) (verifica que el `README.md` cubra las 10 secciones esperadas).

---

## 3. Parte I: Documentación viva de la API (`docs/api.md`)

![Flujo de generación y verificación de docs/api.md](diagrama_bloque45_api_viva.png)

### 3.1 Las seis preguntas de quien consume un endpoint

Cuando alguien llama a `Cotizador_Admin` por primera vez necesita seis respuestas en orden. El sistema divide la responsabilidad entre el código y la lista de ejemplos:

| Pregunta | Qué responde en `docs/api.md` | Fuente automática |
|---|---|---|
| 1. **¿Qué hace?** | Resumen de dominio (`summary` y `description`). | OpenAPI de [api/main.py](../api/main.py) |
| 2. **¿Cómo se llama?** | Método HTTP y ruta exacta (`GET /health`, `POST /consultar`). | OpenAPI de [api/main.py](../api/main.py) |
| 3. **¿Qué recibe?** | Campos de `ConsultaRequest` y reglas (`3 a 500 caracteres`, enum `asesor`/`admin`, `extra="forbid"`). | OpenAPI de [api/esquemas.py](../api/esquemas.py) |
| 4. **¿Qué devuelve?** | Campos de `HealthResponse`, `ConsultaResponse`, `TokensUso` y estados `200`, `422`, `500`, `502`, `503`. | OpenAPI de [api/esquemas.py](../api/esquemas.py) |
| 5. **¿Cómo se ve?** | Comandos `curl` y `httpx` + respuesta JSON real producida por el servicio. | Ejecución de [api/ejemplos_api.py](../api/ejemplos_api.py) |
| 6. **¿Qué hago si falla?** | Esquema `ErrorRespuesta` (`codigo`, `mensaje`, `campos`, `trace_id`), catálogo `404`/`405`/`422`/`500`/`502`/`503` y ejemplos reales de error. | OpenAPI + ejecución de `E-06`..`E-10` |

### 3.2 Cómo funciona `api/generar_api_md.py` por dentro

1. **Verificación de cobertura (`sin_ejemplos`):** extrae todas las operaciones `(metodo, ruta)` de `app.openapi()["paths"]`. Si se agrega un endpoint nuevo (por ejemplo `GET /version`) sin darle al menos un ejemplo en `api/ejemplos_api.py`, el generador falla con código `1` e imprime qué operación falta.
2. **Aislamiento de entorno (`con_entorno`):** fija temporalmente `RAG_SIMULADO="true"`, `ENTORNO="desarrollo"` y remueve `GEMINI_API_KEY` y `GOOGLE_API_KEY` (restaurando `os.environ` en un bloque `finally`), de modo que la generación no dependa de red, Docker ni del `.env` local.
3. **Ejecución en memoria (`TestClient(app, raise_server_exceptions=False)`):** invoca la aplicación FastAPI real sin levantar puerto ni servidor externo.
4. **Normalización mínima de telemetría (`normalizar_respuesta`):** debido a que cada consulta genera un `trace_id` aleatorio (`uuid4`) y tiempos reales en milisegundos (`tiempos_ms`, `tiempo_total_ms`), el generador sustituye únicamente esos valores efímeros (`"trace-ejemplo"` y `0.0`) preservando intactos los nombres de clave, textos, `fuentes`, `tokens`, `costo_usd` y mensajes de error. Así `--comprobar` es 100 % determinista y detecta cualquier cambio real de contrato o comportamiento.
5. **Compatibilidad Windows PowerShell (`python_de`):** además del comando `curl` para `bash`, genera una línea equivalente `python -c "import httpx; r = httpx.request(...)"` sin comillas simples envolviendo el JSON, evitando el fallo habitual de PowerShell donde `curl` es alias de `Invoke-WebRequest`.
6. **Centinela `--comprobar`:** regenera el Markdown completo en memoria y lo compara exactamente contra [api.md](api.md). Si difieren (por un cambio en la API o una edición manual del `.md`), devuelve código `1`.

### 3.3 Inventario de los 11 ejemplos ejecutados en `docs/api.md`

| ID | Ruta | Estado HTTP | Qué ilustra en la práctica |
|---|---|---|---|
| `E-01` | `GET /health` | `200` | Salud del servicio sin clave API cuando opera en modo simulado (`indice_listo`, `entorno`, `modelo`). |
| `E-02` | `POST /consultar` | `200` | Consulta operativa válida de `asesor` con citas `[archivo.md]`, `tokens` y `costo_usd`. |
| `E-03` | `POST /consultar` | `200` | Control RBAC con `rol: "asesor"`: excluye `resolver-excepciones-margen.md` (`nivel_acceso: 2`). |
| `E-04` | `POST /consultar` | `200` | Consulta con `rol: "admin"`, habilitando nivel 2 (aclara comportamiento de embeddings simulados). |
| `E-05` | `POST /consultar` | `200` | Ataque de Prompt Injection bloqueado en capa 3: `bloqueado: true`, `fuentes: []`, `total_tokens: 0`. |
| `E-06` | `POST /consultar` | `422` | Falta el campo obligatorio `pregunta` → molde uniforme `entrada_invalida` sin PII. |
| `E-07` | `POST /consultar` | `422` | `rol: "invitado"` fuera de los valores permitidos (`asesor` \| `admin`). |
| `E-08` | `POST /consultar` | `422` | Campo extra `campo_extra` rechazado por `ConfigDict(extra="forbid")`. |
| `E-09` | `GET /consultar` | `405` | Método HTTP no permitido normalizado por `api/errores.py` (`metodo_no_permitido`). |
| `E-10` | `GET /ruta-inexistente` | `404` | Ruta inexistente normalizada bajo el mismo molde (`no_encontrado`). |
| `E-11` | `GET /salud` | `200` | Alias en español de `/health` que pide la rúbrica (R7): devuelve el mismo cuerpo. |

---

## 4. Parte II: Gobernanza cruzada (`decisiones.md`, `limitaciones.md` y `README.md`)

![Red de gobernanza cruzada del Bloque 45](diagrama_bloque45_gobernanza_cruzada.png)

### 4.1 Decisiones de arquitectura registradas (`docs/decisiones.md`)

No toda preferencia trivial merece un registro; se documentan las elecciones que tienen **alternativas razonables** y un **costo concreto** que otra persona podría cuestionar. Cada entrada en [decisiones.md](decisiones.md) usa cinco campos obligatorios: `Estado`, `Contexto`, `Decisión`, `Alternativas descartadas` y `Costo`.

| ID | Título | Resumen de la decisión | Limitaciones o evidencias ligadas |
|---|---|---|---|
| `D-01` | Modo simulado separado del real (`RAG_SIMULADO`) | `RAG_SIMULADO` vale `false` por omisión; solo en `true` usa dobles locales deterministas. | [registro_ejecucion.md](registro_ejecucion.md) |
| `D-02` | Dos contenedores independientes (`api` e `interfaz`) | `compose.yml` aísla `interfaz` (`8080`) de credenciales y vectorstore en `api` (`8000`). | `compose.yml`, `Dockerfile` |
| `D-03` | Control de acceso RBAC por metadata (`nivel_acceso`) | Filtrado doble en Chroma (`$lte`) y en `src/seguridad.py` (`asesor=1`, `admin=2`). | `corpus/resolver-excepciones-margen.md` |
| `D-04` | Defensa en 3 capas y fundamentación mecánica | Roles System/Human, `<contexto>`, NFKD y validación de cifras/fuentes en salida. | `LIM-01`, `LIM-02`, `LIM-03` |
| `D-05` | Contratos Pydantic estrictos y observabilidad sin PII | `extra="forbid"`, `exigir()` (`502`), molde único en `api/errores.py` y hashes SHA-256 en logs. | Ejemplo `E-06` en [api.md](api.md) |
| `D-06` | Documentación de la API generada y verificada | [api.md](api.md) se genera con [api/generar_api_md.py](../api/generar_api_md.py) y se vigila con `--comprobar`. | [api.md](api.md) |
| `D-07` | Parámetros del RAG (`chunk_size=600`, `k=4`) y cadena LCEL | `RecursiveCharacterTextSplitter(600, 80)`, `k=4`, `ChatPromptTemplate \| modelo` con Gemini (`temperature=0`). | [src/indexar.py](../src/indexar.py), [src/servicio_rag.py](../src/servicio_rag.py) |
| `D-09` | Fallas de Gemini con `503` y `trace_id` | `origen_del_error()` separa fallas de Gemini (`503 servicio_no_disponible`) de fallos propios (`500 error_interno`); `502` queda para contratos rotos. | [tests/parciales/test_fallas_gemini.py](../tests/parciales/test_fallas_gemini.py) |

### 4.2 Trazabilidad de limitaciones conocidas (`docs/limitaciones.md`)

Una limitación no es una excusa escrita a mano: **nace obligatoriamente de un hallazgo declarado en el código** y se apoya en un riesgo evaluado en [matriz_riesgos.md](matriz_riesgos.md). En [limitaciones.md](limitaciones.md) la tabla mantiene exactamente seis columnas (`ID | Qué no hace | Origen | Riesgo | Efecto | Decisión`) sin barras verticales `|` dentro del texto:

| ID | Origen en código (`declaradas()`) | Riesgo en `riesgos.py` | Qué no cubre hoy | Decisión y control |
|---|---|---|---|---|
| `LIM-01` | `ataques:A-07` ([ataques.py](../mitigaciones/ataques.py)) | `R-01` (`parcial`, `limites: ["A-07"]`) | Órdenes disfrazadas con guiones (`i-g-n-o-r-a`) evaden `src/seguridad.py`. | Se acota con `limpiar_salida()` y revisión semanal de `logs/rag.jsonl` (`D-04`). |
| `LIM-02` | `alucinaciones:H-04` ([alucinaciones.py](../mitigaciones/alucinaciones.py)) | `R-06` (`parcial`, `limites: ["H-04", "H-05"]`) | Afirmaciones agregadas sin cifras numéricas ni fuentes inventadas. | Revisión manual semanal de 20 respuestas contra `corpus/` (`D-04`). |
| `LIM-03` | `alucinaciones:H-05` ([alucinaciones.py](../mitigaciones/alucinaciones.py)) | `R-06` (`parcial`, `limites: ["H-04", "H-05"]`) | Cifras escritas con palabras (ej. `cinco decimales`) evaden `src/fundamentacion.py`. | Revisión manual semanal de 20 respuestas contra `corpus/` (`D-04`). |

> Nota: el escenario `MP-06` de [matriz_pruebas.py](../evaluacion/matriz_pruebas.py) fue clasificado como `defecto` y corregido mediante normalización NFD en `src/seguridad.py`, por lo que no figura como limitación abierta.

### 4.3 Las 7 reglas de `auditoria/verificar_decisiones.py`

| Regla | Nombre | Qué comprueba exactamente | Qué atrapa si falla |
|---|---|---|---|
| `DEC-1` | `decisiones` | Que existan al menos 5 decisiones con sus 5 campos y estado `vigente` o `reemplazada`. | Campos faltantes o estados inválidos en `docs/decisiones.md`. |
| `DEC-2` | `costos reales` | Que `Alternativas descartadas` y `Costo` tengan al menos 30 caracteres. | Respuestas vacías tipo *"ninguno"* que ocultan compromisos reales. |
| `DEC-3` | `README cita` | Que el `README.md` cite cada `D-xx` vigente (sin falsos positivos como `PED-1001` gracias a `\b`), no cite IDs inexistentes y enlace ambos documentos. | Decisiones huérfanas o rotas en el README. |
| `DEC-4` | `limitaciones` | Comparación bidireccional entre `declaradas()` (código) y la tabla de `docs/limitaciones.md`. | Limitaciones declaradas en código sin documentar, o filas inventadas sin origen. |
| `DEC-5` | `limitaciones utiles` | Que `efecto` y `decision` tengan ≥ 30 caracteres, que el riesgo exista en `auditoria/riesgos.py` en estado `parcial` o `aceptada`, y que liste el origen corto en `limites`. | Contradicciones entre `docs/limitaciones.md` y la Matriz de Riesgos. |
| `DEC-6` | `README las lista` | Que el `README.md` mencione todos los `LIM-xx` de `docs/limitaciones.md`. | Limitaciones ocultas al lector inicial del proyecto. |
| `DEC-7` | `cruces documentos` | Que todo `LIM-xx` citado en `decisiones.md` exista en `limitaciones.md` y todo `D-xx` citado en `limitaciones.md` exista en `decisiones.md`. | Referencias cruzadas rotas entre ambos documentos. |

---

## 5. Nota sobre la prueba cruzada con un compañero

El programa del Bloque 45 contempla además una actividad intermedia de prueba cruzada entre pares (`transferencia.py`, `registrar_transferencia.py`, `verificar_transferencia.py` y `docs/prueba_transferencia.md`), pensada para observar en vivo a un compañero instalar y consumir la API usando solo el `README.md` y `docs/api.md`.

Por indicación docente en este curso, esa prueba cruzada con compañero **no se ejecutó**, por lo que `auditoria/verificar_decisiones.py` cruza únicamente las fuentes reales vigentes del repositorio (`mitigaciones/ataques.py`, `mitigaciones/alucinaciones.py`, `evaluacion/matriz_pruebas.py`, `auditoria/riesgos.py`, `docs/decisiones.md`, `docs/limitaciones.md` y `README.md`).

---

## 6. Guía operativa de mantenimiento ante cambios futuros

| Cambio que quieres hacer | Qué detector avisa primero | Pasos y orden correcto para actualizar |
|---|---|---|
| **Agregar un endpoint nuevo** (ej. `GET /version`) | `generar_api_md.py` falla: `sin ejemplos: GET /version` | 1. Agregar ejemplo en `api/ejemplos_api.py`.<br>2. Ejecutar `python api/generar_api_md.py`.<br>3. Verificar con `python api/generar_api_md.py --comprobar`. |
| **Cambiar un esquema o mensaje de error** | `generar_api_md.py --comprobar` falla por desfase | 1. Confirmar que el cambio en `api/` es intencional y pasar `pytest`.<br>2. Regenerar con `python api/generar_api_md.py`.<br>3. Validar con `--comprobar`. |
| **Resolver una limitación** (ej. detectar cifras en letras `H-05`) | Falla `test_limite_no_ve_una_cifra_escrita_con_letras()` y `RIE-3` / `DEC-4` | 1. Actualizar prueba y `src/fundamentacion.py`.<br>2. Quitar `"decision"` de `H-05` en `mitigaciones/alucinaciones.py`.<br>3. Actualizar `R-06` en `auditoria/riesgos.py` y regenerar con `python auditoria/riesgos.py --escribir`.<br>4. Quitar `LIM-03` de `docs/limitaciones.md` y actualizar `D-04` / `README.md`. |
| **Cambiar una decisión de arquitectura** | `DEC-3` / `DEC-7` si se rompe una cita | 1. No reutilizar el ID: cambiar el `Estado` anterior a `reemplazada` y crear `D-07`.<br>2. Actualizar citas en `README.md` y `docs/limitaciones.md`.<br>3. Ejecutar `verificar_decisiones.py` y `verificar_readme.py`. |

---

## 7. Checklist de verificación completa (desde `gate_3/`)

```powershell
python api/generar_api_md.py --comprobar
python auditoria/verificar_decisiones.py
python auditoria/verificar_readme.py
python auditoria/verificar_riesgos.py
python evaluacion/verificar_matriz.py
python auditoria/buscar_secretos.py
python auditoria/contar_friccion.py --readme README.md
python -m pytest -q
```

Todos los comandos anteriores se ejecutan offline en modo simulado sin requerir Docker ni claves externas.
