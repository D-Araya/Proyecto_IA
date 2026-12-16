"""Muestra la respuesta del servicio a una peticion, sin red (Bloque 42).

Uso:
    python mirar.py GET /health
    python mirar.py POST /consultar '{"pregunta": "Como se calcula el margen?", "rol": "asesor"}'
El cuerpo es JSON; admite escapes como \\u0301.
"""

import json
import os
from pathlib import Path
import sys

RAIZ_GATE_3 = Path(__file__).resolve().parents[1]
if str(RAIZ_GATE_3) not in sys.path:
    sys.path.insert(0, str(RAIZ_GATE_3))


def main(argumentos: list[str]) -> int:
    """Ejecuta una peticion aislada contra TestClient en modo simulado."""
    if len(argumentos) < 2:
        print(__doc__)
        return 2
    os.environ["RAG_SIMULADO"] = "true"
    from fastapi.testclient import TestClient
    from api.main import app

    metodo, ruta = argumentos[0].upper(), argumentos[1]
    cuerpo = None
    if len(argumentos) > 2:
        cuerpo = json.loads(argumentos[2])
    r = TestClient(app).request(metodo, ruta, json=cuerpo)
    print(f"estado {r.status_code}")
    print(json.dumps(r.json(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
