# Generador del video R13 (gate_3)

Graba automáticamente la demostración del requisito R13 sobre el **sistema real**: el stack de `docker compose`, la interfaz web (:8080) consultando la API con **Gemini real**, un ataque de prompt injection bloqueado y el registro `logs/rag.jsonl`. Agrega narración y subtítulos, y entrega un MP4 de casi 5 minutos.

Nada se simula:

- Los comandos de Docker, `curl` y `pytest` se ejecutan en vivo, y la terminal del video muestra su salida real.
- Chromium, controlado por Playwright, escribe en la interfaz y elige el rol.
- Si una respuesta no es la esperada, el video muestra lo que pasó y `salida/informe.json` lo marca con `"como_se_esperaba": false`.

Las preguntas son las de los escenarios E-01, E-02, E-03, E-05, E-07, E-11, E-12 y E-13 de `evaluacion/escenarios.py`. Antes de las consultas, el video muestra la documentación Swagger de la API (`/docs`).

## La voz

Por defecto la narración usa una **voz neuronal de Microsoft Edge** (`es-CL-LorenzoNeural`, chilena) a través de [edge-tts](https://github.com/rany2/edge-tts):

- Es gratis y no pide cuenta ni clave.
- Necesita internet, y **el texto del guion se envía a ese servicio** (solo el guion; nada del `.env` ni de las respuestas).
- Es un uso no oficial del servicio de lectura en voz alta de Edge: si un día deja de responder, usa `--motor piper`.

La alternativa es [Piper](https://github.com/OHF-Voice/piper1-gpl) (`--motor piper`): corre en este equipo y el texto no sale a ningún servicio, pero suena más robótica.

Cada voz lee un texto distinto (ver [guion.py](guion.py)):

- **Piper** lee la columna de pronunciación, con los términos en inglés escritos "a la española" («dóker», «yémini»).
- **La voz neuronal** lee el subtítulo, con unos pocos ajustes de `PRONUNCIACION_NEURONAL` para los términos que lee mal (por ejemplo «FastAPI», «README» o «tokens»). Cada ajuste se comprobó transcribiendo el audio con Whisper.

## Requisitos

- `gate_3/.env` con `GEMINI_API_KEY` e imágenes construidas (`docker compose build`).
- El entorno del curso (`../venv`) para la escena de pruebas.
- FFmpeg en el `PATH` y `curl.exe` (incluido en Windows 10 y 11).

## Instalación (una vez)

```powershell
cd herramientas\video_r13
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
```

Solo si vas a usar Piper (`--motor piper`), descarga su voz:

```powershell
mkdir voces; cd voces
..\.venv\Scripts\python -m piper.download_voices es_MX-ald-medium
cd ..
```

## Uso

Desde `gate_3`:

```powershell
herramientas\video_r13\.venv\Scripts\python herramientas\video_r13\generar_video.py
```

El script detiene el stack con `docker compose down` y lo levanta frente a la cámara. El índice y los logs están en carpetas montadas, así que se conservan. Al terminar, el stack queda corriendo.

| Opción | Para qué |
|---|---|
| `--voz es-CL-CatalinaNeural` | Otra voz neuronal: `es-CL-CatalinaNeural` (chilena), `es-MX-JorgeNeural`, `es-ES-AlvaroNeural`… (lista completa: `.venv\Scripts\edge-tts --list-voices`) |
| `--motor piper` | Voz local de Piper; con `--voz voces\otra-voz.onnx` eliges el modelo |
| `--velocidad 1.0` | Velocidad de la voz: por defecto 1.12 (11 % más lenta que la normal, para que el video dure cerca de 5 minutos); mayor que 1 habla más lento |
| `--sin-subtitulos` | Sin la franja de subtítulos |
| `--python-pruebas RUTA` | Otro intérprete para correr `pytest` |

## Detalles que conviene saber

- **El ataque bloqueado responde HTTP 200** con `"bloqueado": true` y 0 tokens. Es el diseño de gate_3 (escenario E-13), no un error.
- **Cada consulta deja varias líneas en el registro.** El video muestra solo las dos últimas `consulta_completada`, que resumen cada consulta.
- **Solo se leen las últimas 100 líneas del registro,** porque el archivo tiene 3 líneas malformadas antiguas.
- **La interfaz se muestra con zoom al 125 %,** igual que el zoom del navegador, para que se lea el JSON.

## Qué produce (`salida/`, ignorada por git)

| Archivo | Contenido |
|---|---|
| `video_r13_gate3.mp4` | El video final: 1280×810, H.264 y AAC |
| `informe.json` | Cada consulta (rol, estado HTTP, si se bloqueó, fuentes y tokens) y el momento en que empezó cada escena |
| `narracion.wav`, `subtitulos.ass` | La pista de voz y los subtítulos |
| `crudo/` | La grabación del navegador, sin audio |

El texto de la narración está en [guion.py](guion.py).
