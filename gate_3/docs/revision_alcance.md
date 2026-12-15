# Revisión del alcance
Revisor: Daniel Araya (autorrevisión)
Fecha: 2026-12-15

Acierto: Los criterios negativos (CA-03, CA-04, CA-05 y CA-06) cubren explícitamente las fallas críticas del dominio: consultas fuera del corpus, inyección de instrucciones, fuga de reglas admin hacia asesor y entradas HTTP inválidas.

- Hallazgo 1 (criterio 4): CA-09 inicialmente no especificaba el umbral cuantitativo de recuperación junto a la fracción de consultas evaluadas.
  Decisión: aceptado. Cambio: CA-09 ahora exige explícitamente `Recall >= 0.80` además de citar la fuente esperada en al menos 8 de 10 consultas del corpus.

- Hallazgo 2 (criterio 2): RF-05 (aprobación humana interactiva para cambios de prompt) podría moverse a Imprescindible reutilizando el módulo de supervisión del Gate 2.
  Decisión: rechazado. Motivo: el problema de negocio se resuelve consultando instructivos por rol en tiempo real sin requerir aprobación interactiva en cada consulta, y mantener 4 imprescindibles protege el margen del MVP.

- Hallazgo 3 (criterio 5): H3 asume que el índice Chroma montado como volumen sobrevive al reinicio del contenedor sin validar explícitamente escritura/lectura en contenedor limpio.
  Decisión: aplazado. Se verificará mediante la prueba de levantamiento limpio en H3 y el criterio CA-10 al implementar el Dockerfile en la unidad de contenedores.
