"""Verificación previa del entorno y artefactos de gate_2."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import sys

from dotenv import load_dotenv

RUTA_GATE_2 = Path(__file__).resolve().parent
load_dotenv(RUTA_GATE_2 / ".env")

PAQUETES = [
    "langchain-core",
    "langchain-chroma",
    "langchain-google-genai",
    "langgraph",
    "python-dotenv",
    "pytest",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica entorno para Gate 2.")
    parser.add_argument(
        "--simulado",
        action="store_true",
        help="Permite validar usando indice_gate2_simulado y sin API key real.",
    )
    args = parser.parse_args()

    problemas = []
    print("Python:", sys.version.split()[0])
    if sys.version_info < (3, 10):
        problemas.append("usar Python 3.10 o superior")

    for paquete in PAQUETES:
        try:
            print(f"{paquete}: {version(paquete)}")
        except PackageNotFoundError:
            print(f"{paquete}: NO instalado")
            problemas.append(f"instalar {paquete}")

    tiene_key = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    print("API KEY (GEMINI_API_KEY/GOOGLE_API_KEY):", "definida" if tiene_key else "FALTA")
    if not tiene_key and not args.simulado:
        problemas.append("definir GEMINI_API_KEY o GOOGLE_API_KEY en gate_2/.env")

    carpeta_indice = RUTA_GATE_2 / ("indice_gate2_simulado" if args.simulado else "indice_gate2")
    if carpeta_indice.is_dir() and any(carpeta_indice.iterdir()):
        print(f"indice en {carpeta_indice.name}/: ok")
    else:
        print(f"indice en {carpeta_indice.name}/: NO existe o esta vacio")
        flag = " --simulado" if args.simulado else ""
        problemas.append(f"ejecutar python src/indexar.py{flag}")

    print()
    if problemas:
        print("Pendiente: " + "; ".join(problemas))
        return 1

    print("Entorno listo para ejecutar Gate 2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
