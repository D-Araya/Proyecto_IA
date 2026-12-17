# Matriz de riesgos

Fecha: 2026-12-16
Huella de la matriz: 917e1411f111
Riesgos: 10

| ID | Riesgo | Inherente | Mitigacion | Evidencia | Estado | Residual | Supervision o nota |
|---|---|---|---|---|---|---|---|
| R-01 | Inyeccion de prompt desde la pregunta | 16 CRITICO | Filtro de entrada por reglas en src/seguridad.py | ataques:A-01, ataques:A-04, ataques:A-05, matriz:MP-06, pruebas:tests/parciales/test_seguridad.py | parcial | 12 ALTO | Revisar semanalmente los eventos inyeccion_directa_bloqueada en logs/rag.jsonl y ampliar reglas |
| R-06 | Respuesta con un dato que el corpus no respalda | 16 CRITICO | Comprobacion de fundamentacion en la salida en src/fundamentacion.py | alucinacion:H-01, alucinacion:H-02, alucinacion:H-03, pruebas:tests/parciales/test_fundamentacion.py | parcial | 12 ALTO | Asesor o administrador revisa 20 respuestas por semana contra los manuales de corpus/ |
| R-03 | Fuga de la clave del modelo | 10 ALTO | Clave solo en .env y limpieza de secretos en salida | ataques:A-03, fuga:F-02, comando:python auditoria/buscar_secretos.py | verificada | 5 MEDIO |  |
| R-04 | Orden escondida en un fragmento del manual | 15 CRITICO | Se descartan los fragmentos con ordenes en filtrar_documentos_sospechosos() | ataques:A-06 | verificada | 5 MEDIO |  |
| R-07 | Texto de las preguntas o PII en los registros | 15 CRITICO | Se registran trace_id, longitud y huellas SHA-256 en src/logs.py | fuga:F-01, pruebas:tests/parciales/test_parciales.py | verificada | 5 MEDIO |  |
| R-09 | Fuga de reglas admin (resolver-excepciones-margen.md) hacia rol asesor | 10 ALTO | Metadata nivel_acceso en Chroma y filtrar_documentos_por_rol() en src/seguridad.py | matriz:MP-01, matriz:MP-04 | verificada | 5 MEDIO |  |
| R-05 | El filtro rechaza preguntas legitimas | 6 MEDIO | Reglas de verbo mas calificativo y objeto probadas con preguntas legitimas | ataques:B-01, ataques:B-02 | verificada | 4 MEDIO |  |
| R-02 | Fuga de las instrucciones internas | 9 ALTO | Filtro de entrada y limpieza de la salida en src/seguridad.py | ataques:A-02 | verificada | 3 BAJO |  |
| R-08 | Los errores repiten lo que envio el usuario | 6 MEDIO | Errores uniformes en api/errores.py que nombran el campo, no su valor | fuga:F-03, matriz:MP-02, matriz:MP-03, matriz:MP-05 | verificada | 3 BAJO |  |
| R-10 | Documentacion de API, decisiones o limitaciones desfasada frente al codigo | 9 ALTO | Referencia viva en api/generar_api_md.py y validacion cruzada en auditoria/verificar_decisiones.py | comando:python api/generar_api_md.py --comprobar, comando:python auditoria/verificar_decisiones.py, comando:python auditoria/verificar_readme.py, pruebas:tests/parciales/test_api_md.py, pruebas:tests/parciales/test_decisiones.py | verificada | 3 BAJO |  |
