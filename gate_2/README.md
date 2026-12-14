# Gate 2 — Servicio RAG Modular para `Cotizador_Admin` (M&L Ingeniería Naval SpA)

Proyecto autocontenido para la entrega del **Gate 2 (Módulo 2)**. Integra indexación persistida en Chroma, recuperación con control de acceso por rol (`asesor` vs `admin`), citación explícita de fuentes, defensa en 3 capas contra Prompt Injection, trazabilidad JSONL con `trace_id` y huellas SHA-256, métricas de recuperación, costo/latencia, matriz de riesgos y supervisión humana con LangGraph.

---

## 1. Estructura del proyecto

```text
gate_2/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── verificar_entorno.py           # Checklist pre-entrega (Python, librerías, .env, índice)
├── corpus/                        # 7 documentos operativos de Cotizador_Admin (.md con YAML)
├── docs/
│   ├── decision_personalizacion.md  # Justificación de RAG vs PEFT / Fine-Tuning
│   ├── GUIA_EJECUCION_MANUAL.md     # Checklist paso a paso con la API real de Gemini
│   ├── arquitectura_y_flujo_gate2.md # Explicación minuciosa del flujo y arquitectura
│   └── diagrama_flujo_gate2.png     # Diagrama detallado de arquitectura y flujo
├── src/
│   ├── indexar.py                 # Indexación persistida e incremental con metadata de acceso
│   ├── seguridad.py               # Defensa 3 capas contra Prompt Injection + filtro por rol
│   ├── logs.py                    # Logs JSONL con trace_id, SHA-256 (sin PII), latencia y costo
│   ├── servicio_rag.py            # Orquestador modular de punta a punta (real y --simulado)
│   ├── evaluacion.py              # Precision@k, Recall@k y F1 sobre corpus/
│   ├── matriz_riesgos.py          # Matriz de riesgos y puntos de supervisión humana
│   └── supervision.py             # Versionado de prompt + grafo LangGraph (interrupt/Command)
└── tests/
    └── test_gate2.py              # 9 tests pytest (4 no compensables + seguridad/roles/métricas)
```

---

## 2. Instalación limpia desde cero

Desde la carpeta `gate_2/`:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Configura tu clave de API copiando `.env.example` a `.env`:

```bash
Copy-Item .env.example .env
```

Completa `GEMINI_API_KEY` (o `GOOGLE_API_KEY`) dentro de `.env`. Verifica que Git ignore `.env`:

```bash
git check-ignore .env
```

---

## 3. Cómo indexar, ejecutar y verificar

### A. Modo real (usando `GEMINI_API_KEY`)

1. **Indexar el corpus (persistido en `indice_gate2/`):**
   ```bash
   python src/indexar.py
   ```
2. **Verificar el entorno:**
   ```bash
   python verificar_entorno.py
   ```
3. **Ejecutar una consulta de punta a punta:**
   ```bash
   python src/servicio_rag.py --rol asesor --pregunta "¿Cómo se calcula el margen y qué pasa bajo el piso duro?"
   python src/servicio_rag.py --rol admin --pregunta "¿Cómo resuelve Administración una excepción de margen?"
   ```
4. **Evaluar calidad de recuperación sobre `corpus/`:**
   ```bash
   python src/evaluacion.py
   ```

### B. Modo simulado (local, sin clave de API ni consumo de tokens)

```bash
python src/indexar.py --simulado
python verificar_entorno.py --simulado
python src/servicio_rag.py --simulado --rol asesor
python src/evaluacion.py --simulado
python src/matriz_riesgos.py
python src/supervision.py
```

### C. Pruebas automáticas (`pytest`)

```bash
python -m pytest tests/test_gate2.py -v
```

Las pruebas verifican automáticamente:
- **4 criterios no compensables:** pipeline sin excepciones, cita explícita de fuente, logs sin PII ni texto crudo (`ana.perez@example.com` nunca aparece en logs) y punto de supervisión humana pausando y reanudando (`interrupt`/`Command`).
- **Seguridad y calidad de `Cotizador_Admin`:** bloqueo de inyección directa, descarte de inyección indirecta con corte seguro (`RESPUESTA_SIN_CONTEXTO`), aislamiento de documentos `acceso: admin` frente a rol `asesor`, aislamiento de `trace_id` y métricas `Precision@k / Recall@k / F1`.

---

## 4. Cobertura de la rúbrica del Gate 2

| Dimensión | Peso | Implementación en `gate_2/` |
| --- | --- | --- |
| Pipeline RAG funcional | 25 % | `src/indexar.py` + `src/servicio_rag.py` |
| Seguridad, versionado y gobernanza | 20 % | `src/seguridad.py` + `src/matriz_riesgos.py` + `src/supervision.py` |
| Calidad de recuperación y citación | 15 % | `src/evaluacion.py` + citas `[archivo.md]` en `src/servicio_rag.py` |
| Personalización justificada | 15 % | `docs/decision_personalizacion.md` |
| Observabilidad y trazabilidad | 15 % | `src/logs.py` (`trace_id`, SHA-256, `logs/rag_gate2.jsonl`) |
| Costo, latencia y checklist | 10 % | `medir_etapa` + `calcular_costo_usd` (`src/logs.py`) + `verificar_entorno.py` |
