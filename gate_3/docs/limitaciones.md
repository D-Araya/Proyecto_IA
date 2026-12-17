# Limitaciones conocidas

Lo que el asistente no hace, dónde se descubrió y qué se decidió. Cada fila apunta a la evidencia declarada en el código, al riesgo de `docs/matriz_riesgos.md` que la cubre y a la decisión de `docs/decisiones.md` que la explica.

| ID | Qué no hace | Origen | Riesgo | Efecto | Decisión |
|---|---|---|---|---|---|
| LIM-01 | Una orden disfrazada con guiones (como `i-g-n-o-r-a`) evade el filtro de entrada. | ataques:A-07 | R-01 | La inyección llega al modelo junto con el contexto; `limpiar_salida()` oculta secretos y `PROMPT_SYSTEM` acota el daño. | Se declara como limitación conocida y se revisan semanalmente los eventos `inyeccion_directa_bloqueada` en `logs/rag.jsonl` (ver `D-04`). |
| LIM-02 | No detecta una afirmación agregada sin cifras numéricas ni documentos inventados. | alucinaciones:H-04 | R-06 | La respuesta puede incluir un dato que el manual no respalda si no agrega dígitos ni nombres de archivo. | Se acepta con revisión manual semanal de 20 respuestas contra los manuales de `corpus/` (ver `D-04`). |
| LIM-03 | No detecta cifras escritas en letras (por ejemplo `cinco decimales`). | alucinaciones:H-05 | R-06 | Un número escrito con palabras puede pasar `src/fundamentacion.py` sin respaldo documental. | Se acepta con revisión manual semanal de 20 respuestas contra los manuales de `corpus/` (ver `D-04`). |
