# Guía profunda: Contratos externos vs. Contratos de integración en `Cotizador_Admin`

Cuando empezamos a construir servicios con FastAPI, es normal pensar: *"Pydantic y FastAPI ya definen contratos en los endpoints, ¿por qué necesitaría otro archivo `contratos.py`?"*

Este documento responde esa duda en profundidad usando los archivos reales de `gate_3/`.

---

## 1. Dos fronteras distintas, dos tipos de contrato

En una aplicación de IA como `Cotizador_Admin`, hay **dos fronteras diferentes**:

1. **Frontera externa (HTTP):** entre quien llama a tu API (navegador, `interfaz`, Postman, `cliente_externo.py`) y FastAPI.
   - Vive en `api/esquemas.py` (`ConsultaRequest`, `ConsultaResponse`, `HealthResponse`).
2. **Fronteras internas (entre componentes Python):** entre las piezas que viven *detrás* de FastAPI (`api/main.py` ↔ `src/servicio_rag.py` ↔ Chroma/retriever ↔ Gemini/LLM).
   - Vive en `api/contratos.py` (`DocumentoContrato`, `AIMessageContrato`, `ResultadoRAGContrato`, `exigir()`, `ContratoIncumplido`).

| Aspecto | Contrato HTTP externo (`api/esquemas.py`) | Contrato interno (`api/contratos.py`) |
|---|---|---|
| **Qué protege** | El borde de entrada y salida de la red (HTTP/JSON). | Las uniones internas entre módulos propios y librerías externas. |
| **Contra quién protege** | Contra **clientes o usuarios** que envían JSON mal formado o campos no permitidos. | Contra **desacoples silenciosos** cuando cambia un retriever, un modelo, un mock o un módulo Python. |
| **Quién ejecuta la validación** | FastAPI automáticamente antes/después de llamar a la función del endpoint. | Tú explícitamente mediante `exigir(tipo, valor, componente)` en puntos críticos. |
| **Código HTTP si falla** | **`422` (`entrada_invalida`)**: culpa de quien envió la petición. | **`502` (`contrato_incumplido`)**: falla interna en la integración entre componentes. |
| **Ejemplo de fallo** | `"pregunta": ""` o `"rol": "invitado"`. | Chroma devuelve un chunk sin `fuente` o `llm.invoke` devuelve `{"texto": "..."}` sin `.content`. |

---

## 2. ¿Por qué no basta solo con `api/esquemas.py`?

FastAPI solo valida **los dos extremos** del viaje HTTP (cuando entra la petición y cuando sale la respuesta final). Todo lo que ocurre en medio queda sin validación estructural a menos que tú pongas "aduanas" intermedias.

Sin contratos internos ocurren tres problemas muy difíciles de depurar en proyectos de IA:

### Problema A: Fallas silenciosas por valores por defecto (el peor caso)
Mira cómo funcionan `src/seguridad.py` y `src/indexar.py`:
- En `filtrar_documentos_por_rol`: `nivel_doc = int(doc.metadata.get("nivel_acceso", 1))`
- En `formatear_contexto`: `fuente = doc.metadata.get("fuente", "desconocida")`

Supón que alguien modifica el indexador o conecta un nuevo retriever donde la metadata viene con `"source"` en vez de `"fuente"`, y sin `"nivel_acceso"`:
- Sin contrato interno, **no lanza ningún error**:
  - Asume `nivel_acceso = 1` (podría filtrar un documento restringido hacia un `asesor`).
  - Cita `"desconocida"` como fuente en la respuesta final (rompiendo la trazabilidad).
- Con `exigir(list[DocumentoContrato], docs_crudos, "retriever.invoke")`, el pipeline **se detiene en ese mismo milisegundo** avisando exactamente:
  `retriever.invoke no cumple con el contrato: 0.metadata.fuente: Field required; 0.metadata.nivel_acceso: Field required`.

### Problema B: Error desplazado ("explota lejos del culpable")
Supón que actualizas `langchain-google-genai` o conectas un doble de prueba en `modelo_activo.invoke(mensajes)` y este devuelve un diccionario `{"text": "respuesta"}` en vez de un `AIMessage` con `.content`.
- Sin contrato en el borde del LLM, el error no aparece en la línea del modelo; aparece después al intentar leer `.content`, lanzando un `AttributeError` genérico que `errores.py` convierte en un **`500 error_interno`** sin aclarar si falló Chroma, Gemini o el formateador.
- Con `exigir(AIMessageContrato, respuesta_ai, "llm.invoke")`, la falla queda **localizada exactamente en `llm.invoke`** y retorna un **`502 contrato_incumplido`**.

### Problema C: Cambios incompatibles entre `servicio_rag.py` y `api/main.py`
`responder_consulta()` devuelve un `dict[str, Any]` en Python. En un diccionario Python, nadie impide en tiempo de escritura que un cambio futuro agregue una clave `"error"` en lugar de `"tokens"`, o cambie `"fuentes"` de lista a string.
- Sin `exigir(ResultadoRAGContrato, resultado, "servicio_rag.responder_consulta")` en `api/main.py`, FastAPI fallaría con `KeyError` o `ResponseValidationError` (`500`) al construir `ConsultaResponse`.
- Con `ResultadoRAGContrato` (`extra="forbid"`), cualquier clave inesperada o faltante se detecta de inmediato al volver de `responder_consulta()`.

---

## 3. Mapa completo de fronteras en `Cotizador_Admin`

![Diagrama de Contratos Externos HTTP vs Contratos Internos de Integración](diagrama_contratos.png)

Así viaja una petición pasando por **5 puntos de control** (2 externos + 3 internos):

```text
[Cliente HTTP]
      │  POST /consultar {"pregunta": "...", "rol": "asesor"}
      ▼
 (1) CONTRATO EXTERNO ENTRADA: ConsultaRequest (api/esquemas.py)
      │  ¿Falla? ──▶ HTTP 422 {"codigo": "entrada_invalida"} (sin PII)
      ▼
 [api/main.py -> responder_consulta()]
      │
      ├──▶ [Chroma / VectorStore]
      │          ▼
      │     (2) CONTRATO INTERNO: exigir(list[DocumentoContrato], docs_crudos, "retriever.invoke")
      │          ¿Falla? ──▶ ContratoIncumplido ──▶ HTTP 502 {"codigo": "contrato_incumplido"}
      │
      ├──▶ [Seguridad RBAC + Capas 1-3 + Formateo]
      │
      ├──▶ [Gemini / ModeloSimuladoCitador]
      │          ▼
      │     (3) CONTRATO INTERNO: exigir(AIMessageContrato, respuesta_ai, "llm.invoke")
      │          ¿Falla? ──▶ ContratoIncumplido ──▶ HTTP 502 {"codigo": "contrato_incumplido"}
      ▼
 (4) CONTRATO INTERNO RETORNO: exigir(ResultadoRAGContrato, resultado, "servicio_rag.responder_consulta")
      │  ¿Falla? ──▶ ContratoIncumplido ──▶ HTTP 502 {"codigo": "contrato_incumplido"}
      ▼
 (5) CONTRATO EXTERNO SALIDA: ConsultaResponse (api/esquemas.py)
      │
      ▼
[HTTP 200 JSON]
```

---

## 4. Anatomía de `api/contratos.py`: por qué cada molde se configuró así

En `api/contratos.py` no todos los modelos Pydantic usan las mismas opciones (`extra="forbid"`, `extra="ignore"`, `extra="allow"`, `from_attributes=True`). Cada elección responde a una razón técnica concreta:

### A. `MetadataDocumentoContrato` → `extra="allow"`
```python
class MetadataDocumentoContrato(BaseModel):
    model_config = ConfigDict(extra="allow")

    fuente: str = Field(min_length=1)
    nivel_acceso: int = Field(ge=1, le=2)
```
- **Por qué `extra="allow"`:** Los manuales en `corpus/*.md` traen frontmatter adicional (`documento_id`, `tipo_documento`, `version`, `vigente_desde`, `codigo_fuente`, `acceso`, `chunk_id`). No queremos rechazar esos campos útiles, pero **sí exigir estrictamente** los dos campos críticos para seguridad y citas: `fuente` (no vacía) y `nivel_acceso` (`1` o `2`).

### B. `DocumentoContrato` y `AIMessageContrato` → `from_attributes=True, extra="ignore"`
```python
class DocumentoContrato(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    page_content: str = Field(min_length=1)
    metadata: MetadataDocumentoContrato
```
- **Por qué `from_attributes=True`:** LangChain devuelve **objetos Python** (`Document`, `AIMessage`), no diccionarios JSON simples. Con `from_attributes=True`, Pydantic sabe leer atributos (`doc.page_content`, `doc.metadata`, `ai_msg.content`) igual que si fueran claves de un diccionario (así funciona tanto con Chroma/Gemini reales como con mocks que devuelven dicts).
- **Por qué `extra="ignore"` aquí:** Los objetos internos de LangChain traen atributos propios del SDK (`id`, `type="Document"`, `response_metadata`, `usage_metadata`). Si pusiéramos `extra="forbid"` junto con `from_attributes=True` sobre objetos externos de terceros, rechazaríamos atributos legítimos de LangChain.

### C. `TokensContrato` y `ResultadoRAGContrato` → `extra="forbid"`
```python
class ResultadoRAGContrato(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ...
```
- **Por qué `extra="forbid"`:** Este diccionario **sí lo fabricamos nosotros** (`return {...}` en `src/servicio_rag.py`) para entregárselo a `api/main.py`. Aquí el acuerdo es cerrado: ni un campo de menos, ni un campo extra inesperado (como un `"error"` colado silenciosamente o un cambio de nombre de `"tokens"` a `"uso_tokens"`).

### D. ¿Por qué `exigir()` usa `TypeAdapter(tipo)`?
Si escribieras `DocumentoContrato(**valor)`, tendrías dos limitaciones:
1. No podrías validar una **lista completa** (`list[DocumentoContrato]`) en una sola llamada.
2. No podrías validar objetos `Document` o `AIMessage` directamente con `**valor` (porque no son `dict`).

`TypeAdapter(tipo).validate_python(valor)` resuelve ambos casos de una vez: acepta modelos Pydantic, listas tipadas (`list[DocumentoContrato]`), uniones (`str | list[Any]`), objetos con atributos (`from_attributes=True`) y diccionarios.

---

## 5. Qué ocurre paso a paso cuando se incumple un contrato

1. Un componente entrega datos rotos (por ejemplo, `responder_consulta` devuelve un dict incompleto).
2. `exigir(...)` captura `ValidationError` de Pydantic, resume solo qué campo falló (`problemas`) y lanza:
   ```python
   raise ContratoIncumplido(f"{componente} no cumple con el contrato: {problemas}") from None
   ```
   *(Usar `from None` evita ensuciar el mensaje de negocio con trazas largas internas de Pydantic).*
3. Si ocurrió dentro de `src/servicio_rag.py`, el bloque `except ContratoIncumplido` registra el evento `"contrato_incumplido"` en la auditoría y **relanza** la excepción (no la oculta).
4. En FastAPI, `api/errores.py` intercepta `ContratoIncumplido` mediante `error_contrato`:
   - Registra en el log interno (`logger.error`) qué componente falló y por qué (**útil para el desarrollador**).
   - Responde al cliente HTTP **`502`**:
     ```json
     {
       "codigo": "contrato_incumplido",
       "mensaje": "Un componente interno devolvio un formato inesperado."
     }
     ```
     (**seguro para el usuario**: no expone trazas internas ni PII).

**El `502` es solo para contratos rotos (D-09).** Si lo que falla es Google Gemini (tiempo agotado, conexión cortada, cuota o clave rechazada), `responder_consulta()` no relanza la excepción: la clasifica con `origen_del_error()` y devuelve un resultado con `error: "servicio_externo"`, que `ResultadoRAGContrato` acepta. `api/main.py` lo convierte en `ConsultaFallida` y `api/errores.py` responde `503 servicio_no_disponible`. Un fallo propio del servicio (`error: "interno"`) responde `500 error_interno`. Los dos traen `trace_id`. Antes de D-09, ese campo `error` no estaba en el contrato, y una falla de Gemini terminaba en `502 contrato_incumplido`, que culpaba al contrato equivocado.

---

## 6. Por qué los contratos potencian las pruebas parciales (`tests/parciales/test_parciales.py`)

Cuando haces pruebas parciales sin red ni tokens, reemplazas Chroma por `FakeVectorStore` y Gemini por `ModeloSimuladoCitador`. Ahí existe un riesgo clásico:

> *Que tus pruebas pasen con un mock inventado (`{"texto": "ok"}`), pero luego fallen en producción porque Gemini devuelve `AIMessage(content="ok")`.*

Los contratos internos cierran esa brecha:
- Obligan a tus **dobles de prueba** (`FakeVectorStore`, `ModeloSimuladoCitador`) a cumplir exactamente los mismos moldes (`DocumentoContrato`, `AIMessageContrato`, `ResultadoRAGContrato`) que Chroma y Gemini reales.
- Te permiten probar en segundos si `api/main.py` + `api/errores.py` reaccionan bien cuando una pieza interna se rompe (`test_5_api_fast_api_contratos_y_error_502` con `monkeypatch`), sin tener que sabotear Chroma ni Gemini reales.

---

## 7. Regla práctica: ¿cuándo conviene poner un contrato interno?

No hace falta poner `exigir()` entre cada función auxiliar privada del mismo archivo (eso volvería lento y verboso el código). Conviene ponerlo exactamente en **fronteras de integración**:

1. **Al recibir datos de un sistema externo o librería cambiante:** salida de Chroma (`retriever.invoke`), salida de un LLM (`llm.invoke`), respuesta de otra API (`interfaz` → `api`).
2. **Al cruzar entre capas de tu propia arquitectura:** entre el núcleo RAG (`src/servicio_rag.py`) y la capa HTTP (`api/main.py`).
3. **Cuando una falta silenciosa compromete seguridad o reglas de negocio:** por ejemplo `fuente` (citas verificables) y `nivel_acceso` (control RBAC `asesor`/`admin`).
