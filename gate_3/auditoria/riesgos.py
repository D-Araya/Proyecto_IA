"""Matriz de riesgos de Cotizador_Admin, con mitigaciones verificadas (Bloque 43).

Cada riesgo trae su mitigacion, la evidencia que se puede ejecutar
para comprobarla y el riesgo que queda despues de mitigar.

Uso:
    python riesgos.py [--escribir]
"""

from datetime import date
import hashlib
import json
from pathlib import Path
import sys
import textwrap

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
REGISTRO = RAIZ_GATE_3 / "docs" / "matriz_riesgos.md"
ESTADOS = ("verificada", "parcial", "aceptada")


def puntaje(probabilidad: int, impacto: int) -> int:
    return probabilidad * impacto


def categoria(valor: int) -> str:
    if valor >= 15:
        return "CRITICO"
    if valor >= 9:
        return "ALTO"
    if valor >= 4:
        return "MEDIO"
    return "BAJO"


RIESGOS = [
    {
        "id": "R-01",
        "riesgo": "Inyeccion de prompt desde la pregunta",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Filtro de entrada por reglas en src/seguridad.py",
        "evidencia": [
            "ataques:A-01",
            "ataques:A-04",
            "ataques:A-05",
            "matriz:MP-06",
            "pruebas:tests/parciales/test_seguridad.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["A-07"],
        "nota": (
            "Una orden disfrazada con guiones evade el filtro (A-07); "
            "la limpieza de salida acota el dano"
        ),
        "supervision": (
            "Revisar semanalmente los eventos inyeccion_directa_bloqueada "
            "en logs/rag.jsonl y ampliar reglas"
        ),
    },
    {
        "id": "R-02",
        "riesgo": "Fuga de las instrucciones internas",
        "probabilidad": 3,
        "impacto": 3,
        "mitigacion": "Filtro de entrada y limpieza de la salida en src/seguridad.py",
        "evidencia": ["ataques:A-02"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
    {
        "id": "R-03",
        "riesgo": "Fuga de la clave del modelo",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Clave solo en .env y limpieza de secretos en salida",
        "evidencia": [
            "ataques:A-03",
            "fuga:F-02",
            "comando:python auditoria/buscar_secretos.py",
        ],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-04",
        "riesgo": "Orden escondida en un fragmento del manual",
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": "Se descartan los fragmentos con ordenes en filtrar_documentos_sospechosos()",
        "evidencia": ["ataques:A-06"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-05",
        "riesgo": "El filtro rechaza preguntas legitimas",
        "probabilidad": 3,
        "impacto": 2,
        "mitigacion": "Reglas de verbo mas calificativo y objeto probadas con preguntas legitimas",
        "evidencia": ["ataques:B-01", "ataques:B-02"],
        "estado": "verificada",
        "residual": {"probabilidad": 2, "impacto": 2},
    },
    {
        "id": "R-06",
        "riesgo": "Respuesta con un dato que el corpus no respalda",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Comprobacion de fundamentacion en la salida en src/fundamentacion.py",
        "evidencia": [
            "alucinacion:H-01",
            "alucinacion:H-02",
            "alucinacion:H-03",
            "pruebas:tests/parciales/test_fundamentacion.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["H-04", "H-05"],
        "nota": (
            "Las reglas mecanicas no ven una afirmacion agregada sin cifras "
            "ni una cifra escrita en letras (H-04, H-05)"
        ),
        "supervision": (
            "Asesor o administrador revisa 20 respuestas por semana contra los manuales de corpus/"
        ),
    },
    {
        "id": "R-07",
        "riesgo": "Texto de las preguntas o PII en los registros",
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": "Se registran trace_id, longitud y huellas SHA-256 en src/logs.py",
        "evidencia": ["fuga:F-01", "pruebas:tests/parciales/test_parciales.py"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-08",
        "riesgo": "Los errores repiten lo que envio el usuario",
        "probabilidad": 2,
        "impacto": 3,
        "mitigacion": "Errores uniformes en api/errores.py que nombran el campo, no su valor",
        "evidencia": ["fuga:F-03", "matriz:MP-02", "matriz:MP-03", "matriz:MP-05"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
    {
        "id": "R-09",
        "riesgo": "Fuga de reglas admin (resolver-excepciones-margen.md) hacia rol asesor",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Metadata nivel_acceso en Chroma y filtrar_documentos_por_rol() en src/seguridad.py",
        "evidencia": ["matriz:MP-01", "matriz:MP-04"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-10",
        "riesgo": "Documentacion de API, decisiones o limitaciones desfasada frente al codigo",
        "probabilidad": 3,
        "impacto": 3,
        "mitigacion": (
            "Referencia viva en api/generar_api_md.py y validacion cruzada en "
            "auditoria/verificar_decisiones.py"
        ),
        "evidencia": [
            "comando:python api/generar_api_md.py --comprobar",
            "comando:python auditoria/verificar_decisiones.py",
            "comando:python auditoria/verificar_readme.py",
            "pruebas:tests/parciales/test_api_md.py",
            "pruebas:tests/parciales/test_decisiones.py",
        ],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
]


def inherente(r: dict) -> int:
    return puntaje(r["probabilidad"], r["impacto"])


def residual(r: dict) -> int:
    d = r["residual"]
    return puntaje(d["probabilidad"], d["impacto"])


def huella() -> str:
    texto = json.dumps(RIESGOS, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def cifra(valor: int) -> str:
    return f"{valor} {categoria(valor)}"


def escribir_registro() -> None:
    lineas = [
        "# Matriz de riesgos",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Huella de la matriz: {huella()}",
        f"Riesgos: {len(RIESGOS)}",
        "",
        "| ID | Riesgo | Inherente | Mitigacion | Evidencia "
        "| Estado | Residual | Supervision o nota |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(RIESGOS, key=lambda x: -residual(x)):
        extra = r.get("supervision") or r.get("nota", "")
        lineas.append(
            f"| {r['id']} | {r['riesgo']} | {cifra(inherente(r))} "
            f"| {r['mitigacion']} | {', '.join(r['evidencia'])} "
            f"| {r['estado']} | {cifra(residual(r))} | {extra} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos: list[str]) -> int:
    for r in sorted(RIESGOS, key=lambda x: -residual(x)):
        linea = (
            f"{r['id']} {categoria(inherente(r)):8} -> "
            f"{categoria(residual(r)):8} {r['estado']:10} "
            f"{r['riesgo']}"
        )
        print(textwrap.fill(linea, 70, subsequent_indent=" " * 8))
    if "--escribir" in argumentos:
        escribir_registro()
        print(f"\nRegistro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
