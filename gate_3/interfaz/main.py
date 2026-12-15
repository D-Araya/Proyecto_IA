"""Interfaz web mínima para consultar la API de Cotizador_Admin (Bloque 38)."""

import json
import os
import urllib.error
import urllib.request

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

API_URL = os.environ.get("API_URL", "http://api:8000").rstrip("/")
app = FastAPI(title="Cotizador_Admin — Interfaz Web", version="0.1.0")

PAGINA = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Cotizador_Admin — Asistente RAG</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; color: #1f2937; }
    .fila { display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap; }
    input { flex: 1; min-width: 260px; padding: 0.55rem; font-size: 1rem; }
    select, button { padding: 0.55rem 0.9rem; font-size: 1rem; }
    pre { background: #f3f4f6; padding: 1rem; border-radius: 6px; overflow-x: auto; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Cotizador_Admin — Asistente de Instructivos</h1>
  <p>M&amp;L Ingeniería Naval SpA · Servicio RAG con citas verificables y control por rol.</p>
  <div class="fila">
    <input id="q" placeholder="Ej: ¿Cómo se calcula el margen de una cotización?">
    <select id="rol" aria-label="Rol de usuario">
      <option value="asesor">asesor</option>
      <option value="admin">admin</option>
    </select>
    <button onclick="preguntar()">Preguntar</button>
  </div>
  <pre id="r">Ingresa una pregunta y presiona Preguntar.</pre>
  <script>
    async function preguntar() {
      const q = encodeURIComponent(document.getElementById("q").value);
      const rol = encodeURIComponent(document.getElementById("rol").value);
      const out = document.getElementById("r");
      out.textContent = "Consultando...";
      const res = await fetch(`/preguntar?texto=${q}&rol=${rol}`);
      out.textContent = JSON.stringify(await res.json(), null, 2);
    }
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def inicio() -> str:
    """Entrega la página HTML básica para enviar consultas a la API."""
    return PAGINA


@app.get("/salud")
def salud() -> dict[str, str]:
    """Confirma que la interfaz responde e informa la URL interna de la API."""
    return {"estado": "ok", "api": API_URL}


@app.get("/preguntar")
def preguntar(texto: str, rol: str = "asesor"):
    """Reenvía la consulta y el rol hacia POST {API_URL}/consultar."""
    datos = json.dumps({"pregunta": texto, "rol": rol}).encode("utf-8")
    peticion = urllib.request.Request(
        f"{API_URL}/consultar",
        data=datos,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=35) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        cuerpo = err.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(cuerpo)
        except json.JSONDecodeError:
            payload = {"codigo": "error_upstream", "mensaje": cuerpo}
        return JSONResponse(payload, status_code=err.code)
    except OSError:
        return JSONResponse(
            {"codigo": "api_no_disponible", "mensaje": "No se pudo contactar a la API."},
            status_code=502,
        )
