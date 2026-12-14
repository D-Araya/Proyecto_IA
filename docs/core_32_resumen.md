# Core Bloque 32 — Versionado de Prompts, Supervisión Humana y Matriz de Riesgos (`Cotizador_Admin`)

Resumen de la actividad core del Bloque 32 aplicada al asistente RAG de **Cotizador_Admin** (M&L Ingeniería Naval SpA) sobre `corpus/`.

---

## Scripts del Core 32

| Paso | Archivo | Descripción |
| --- | --- | --- |
| Paso 1 | [`src/registro_prompts_core_32.py`](../src/registro_prompts_core_32.py) | Registro inmutable con huella SHA-256 (`RegistroDePrompts`) y comparación palabra a palabra (`diff_prompts`) sobre 3 versiones reales del prompt de `Cotizador_Admin`. |
| Paso 2 | [`src/grafo_supervision_core_32.py`](../src/grafo_supervision_core_32.py) | Grafo de LangGraph (`proponer -> supervisar -> aplicar`) con `interrupt()` e `InMemorySaver` usando la huella real del Paso 1 (`af37ccaaea23`), probando aprobación (`Command(resume=True)`), rechazo (`Command(resume=False)`) y bloqueo contra doble resolución. |
| Paso 3 | [`src/matriz_riesgos_core_32.py`](../src/matriz_riesgos_core_32.py) | Matriz de riesgos con 7 riesgos concretos de `Cotizador_Admin`, cálculo `probabilidad x impacto`, clasificación (`CRITICO`, `ALTO`, `MEDIO`, `BAJO`), detección de filas al límite (`esta_en_el_limite`) y puntos de supervisión humana para riesgos `ALTO` y `CRITICO`. |

### Referencias de clase utilizadas
- [`src/prevencion_prompt_inyection.py`](../src/prevencion_prompt_inyection.py) — Defensa en 3 capas (`SystemMessage`/`HumanMessage`, delimitadores `<contexto>...</contexto>` y filtro regex con `IntentoDeInyeccionError`).
- [`src/versionado_prompt_langgraph.py`](../src/versionado_prompt_langgraph.py) — Patrón base de `RegistroDePrompts`, `diff_prompts`, `nuevo_thread_id` y `resolver`.

---

## Cómo ejecutar

```bash
.\venv\Scripts\python.exe src\registro_prompts_core_32.py
.\venv\Scripts\python.exe src\grafo_supervision_core_32.py
.\venv\Scripts\python.exe src\matriz_riesgos_core_32.py
```

---

## Resultados verificados

1. **Huellas registradas en Paso 1 (`prompt_cotizador_admin`):**
   - `972bbabb2fd2`: v1 inicial RAG con citas `[n]` y regla de no inventar (Bloque 28).
   - `4594c7d46bde`: v2 con rol de sistema, delimitador `<contexto>` y defensa indirecta (Bloque 30/31).
   - `af37ccaaea23`: v3 endurecida anti-fuga de instrucciones y control de acceso `asesor`/`admin` (Bloque 32).
2. **Supervisión humana en Paso 2:**
   - Pausa confirmada con `__interrupt__` en nodo `('supervisar',)` para la huella `af37ccaaea23`.
   - Flujo completo verificado tanto para aprobación (`aprobado=True`) como para rechazo en un `thread_id` distinto (`aprobado=False`).
3. **Matriz de riesgos en Paso 3:**
   - 2 riesgos `CRITICO` (16 y 15), 2 `ALTO` (12 y 12), 2 `MEDIO` (8 y 6) y 1 `BAJO` (3), todos con mitigaciones ligadas a bloques reales del programa y puntos de supervisión humana definidos para cada riesgo `ALTO` y `CRITICO`.
