# Escrituras que se pisan en `logs/rag.jsonl`

Análisis del 2026-12-17. Explica qué procesos escribían en el log, por qué unas escrituras pisaban a otras, qué incidentes hubo (los anteriores y los de hoy) y cómo se corrigió con la decisión D-10. Todas las cifras salen de leer `logs/rag.jsonl` y `logs/rag.jsonl.1`, o de experimentos que se describen en la sección 4 y se pueden repetir.

---

## 1. Resumen

> **Estado: corregido con D-10** (sección 7). Desde ese cambio, el contenedor `api` es el único que escribe en `logs/rag.jsonl`, y cada script que corre en el equipo escribe en su propio archivo de `logs/local/`, uno por proceso (`<script>-<fecha UTC>-<pid>.jsonl`). El campo `ts` va en UTC en todos. Las secciones 2 a 6 describen cómo era antes del cambio.

- `logs/rag.jsonl` lo escribían **dos lados a la vez**: el contenedor `api`, que lo ve como `/app/logs/rag.jsonl` a través del volumen `./logs:/app/logs` de `compose.yml`, y varios scripts que corren directamente en Windows (en este documento, "el equipo").
- El contenedor abre el archivo una vez al arrancar y lo deja abierto (eso no cambió). Al agregar una línea, la escribe en la posición donde **él cree** que termina el archivo. No se entera de lo que agregó el equipo entretanto. Por eso escribe encima de las líneas del equipo.
- El resultado son **líneas del equipo perdidas sin aviso** y, en el borde, **una línea cortada** que ya no es JSON válido. Las líneas del contenedor siempre quedan completas.
- En los dos archivos hay **7 líneas malformadas**. Cinco tienen la firma de este mecanismo. Las otras dos (en `rag.jsonl.1`) aparecieron en un tramo escrito solo por el equipo y su causa no está confirmada.
- Desde `ae70140`, `pytest` ya no escribe en este archivo. Seis scripts del equipo siguieron escribiendo hasta D-10 (tabla de la sección 3). El 17 de diciembre a las 18:25 UTC, uno de ellos, `mitigaciones/verificar_mitigaciones.py`, perdió unas 56 líneas y dejó la línea cortada 2997.
- El archivo ya ocupa el **81,5 %** de su límite de rotación (1 MB). Con dos escritores, la rotación traía otros dos problemas (sección 4.6). Con D-10, el único que lo rota es el contenedor.

---

## 2. Cómo está armado el log

| Pieza | Valor | Dónde |
|---|---|---|
| Archivo | `logs/rag.jsonl` (el anterior, `logs/rag.jsonl.1`) | `src/logs.py`, `ARCHIVO_LOG_JSONL` |
| Cuándo se abre | Al **importar** `src/logs.py`: la línea `logger = configurar_logger()` corre en la importación. Cualquier proceso que importe el servicio (`src.servicio_rag`, `api.main`) abre el archivo, aunque no escriba nada. | `src/logs.py` |
| Manejador | `RotatingFileHandler(maxBytes=1_000_000, backupCount=3)`, en modo agregar (`a`), abierto mientras dura el proceso | `configurar_logger()` |
| Contenedor | `./logs:/app/logs` (carpeta de Windows montada en el contenedor Linux por Docker Desktop) | `compose.yml` |
| Campo `ts` | Hora **local de quien escribe**: el contenedor no tiene `TZ` y escribe en UTC; el equipo escribe en hora de Chile (UTC−3). La misma hora real aparece como `18:25` (contenedor) o `15:25` (equipo). | `JsonFormatter.format()` |
| Campo `fecha` | Solo en `consulta_completada`, siempre en UTC | `registrar_cierre()` |
| Fin de línea | El equipo escribe `\r\n` (Python en Windows traduce `\n` en modo texto); el contenedor escribe `\n` | — |

Desde D-10 cambian tres filas: el archivo depende de `RAG_LOG_ARCHIVO` (el contenedor escribe en `logs/rag.jsonl` y cada proceso del equipo en su propio archivo de `logs/local/`), `configurar_logger()` resuelve la ruta al llamarse y abre el archivo recién con la primera línea (`delay=True`), y `ts` va en UTC con `Z` en los dos lados (`converter = time.gmtime` en `JsonFormatter`).

Dos consecuencias prácticas para leer las líneas anteriores al cambio:

1. **El fin de línea identifica con certeza quién escribió cada línea**: CRLF es el equipo y LF es el contenedor. En este análisis se usa ese criterio y no la hora, porque `ts` mezcla dos zonas horarias.
2. Los relojes del equipo y del contenedor coinciden. Se midió una diferencia de 0,5 s ± 0,4 s, así que el orden en el tiempo se puede comparar después de pasar `ts` a UTC.

---

## 3. Quién escribía en `logs/rag.jsonl` (antes de D-10)

### 3.1 El contenedor `api`

Escribe una entrada por cada consulta que le llega por HTTP: interfaz web, `api/cliente_externo.py`, `evaluacion/ejecutar_escenarios.py`, `auditoria/registrar_ejecucion.py` y `evaluacion/ejecutar_matriz.py --url ...`. Es **un solo proceso** (uvicorn con un worker), así que sus líneas nunca se cortan entre sí.

### 3.2 Scripts que corren en el equipo

Desde D-10, cada script de esta tabla escribe en su propio archivo de `logs/local/` y no toca `logs/rag.jsonl` (comprobado en las secciones 7.1 y 7.2).

Las 177 líneas de `verificar_riesgos.py` incluyen las 18 de `generar_api_md.py --comprobar`, que ese script corre como subproceso para comprobar una de sus evidencias. Con un archivo por proceso quedan separadas: 159 en el archivo de `verificar_riesgos.py` y 18 en el de `generar_api_md.py`.

Cada script se ejecutó sobre una **copia aislada** de `gate_3/` (sin `.env`, con `logs/` vacío y `RAG_SIMULADO=true`), y se contaron las líneas que dejó en el `logs/rag.jsonl` de la copia. El log real no cambió durante la medición.

| Script | Líneas por corrida | ¿Escribe en el log? |
|---|---:|---|
| `auditoria/verificar_riesgos.py` | 177 | Sí |
| `mitigaciones/verificar_mitigaciones.py` | 97 | Sí |
| `api/generar_api_md.py` (con o sin `--comprobar`) | 18 | Sí |
| `evaluacion/ejecutar_matriz.py` (sin `--url`, en memoria) | 13 | Sí |
| `src/servicio_rag.py --simulado` | 5 | Sí |
| `herramientas/mirar.py POST /consultar ...` | 5 por consulta | Sí |
| `python -m pytest -q` | 0 | No, desde `ae70140` (antes: 127 por corrida) |
| `herramientas/diagnostico.py` | 0 | No (recorre las etapas sin `registrar_evento`) |
| `python -c "import src.logs"` | 0 | Abre el archivo, pero no escribe |
| `auditoria/probar_en_frio.py` | — | Escribe en el `logs/` de su propio clon, no en este |

Nota sobre la medición: en Git Bash, `mirar.py POST /consultar` primero dio 0 líneas, porque Git Bash convirtió `/consultar` en una ruta de Windows y la API respondió 404. Con `MSYS_NO_PATHCONV=1` dio 5 líneas.

**Solo hay riesgo cuando el contenedor está arriba.** Si `api` está detenido, el equipo es el único que escribe y no se pierde nada. El riesgo aparece al correr cualquiera de los scripts marcados "Sí" con `docker compose up` activo, que es lo habitual mientras se trabaja.

---

## 4. Por qué se pisan: experimentos

Todos los experimentos usaron archivos de prueba aparte (`logs/_prueba_*.txt`, `logs/_prueba_handler.jsonl`, `logs/_rot.txt`), que se borraron al terminar; `logs/rag.jsonl` no se tocó. "C" son líneas del contenedor y "H", líneas del equipo.

### 4.1 Experimento A: el contenedor deja el archivo abierto

1. El contenedor abre el archivo en modo agregar, escribe `C1` (22 bytes) y lo deja abierto.
2. El equipo agrega `H1`, `H2` y `H3`. Desde el equipo, el archivo muestra `C1 H1 H2 H3`.
3. El contenedor escribe `C2`.

Resultado final:

```
C1 contenedor linea 1
C2 contenedor linea 2
equipo linea 2          <- quedó el final de H2: el principio lo pisó C2
H3 equipo linea 3
```

`C2` (22 bytes) se escribió en el byte 22, justo después de `C1`, como si `H1`–`H3` no existieran. Pisó `H1` completa (19 bytes con `\r\n`) y los 3 primeros bytes de `H2`. **`H1` se perdió sin aviso y `H2` quedó cortada.**

### 4.2 Experimento E: el tiempo no lo arregla

Se repitió A con 5, 15, 30 y 60 segundos entre la escritura del equipo y `C2`. **En los cuatro casos el resultado fue el mismo que en A.** No se trata de un caché de pocos segundos: mientras el contenedor tenga el archivo abierto y nada lo obligue a consultar su tamaño, sigue escribiendo en la posición vieja.

### 4.3 Experimentos B, C y D: qué no produce el daño

- **B (el caso inverso):** el equipo mantiene el archivo abierto y el contenedor escribe en medio. Resultado: `H1 C1 H2`, sin daño. El equipo, al agregar, siempre va al final real del archivo.
- **C:** el contenedor abre y cierra el archivo en cada escritura. Resultado: `C1 H1 H2 C2`, sin daño. Al abrir, ve el tamaño real.
- **D:** el contenedor consulta el tamaño del archivo (`os.fstat`, `os.path.getsize`) antes de escribir. Resultado: escribe al final, sin daño. Consultar el tamaño refresca el dato.

### 4.4 Experimento F: con el manejador real de la API

El contenedor y el equipo usaron `configurar_logger()` de `src/logs.py` (el mismo `RotatingFileHandler` y el mismo formato JSON) sobre `logs/_prueba_handler.jsonl`. El contenedor escribió una línea, el equipo tres y, 20 s después, el contenedor otra:

```
1 ok          contenedor_1
2 ok          contenedor_2
3 MALFORMADA  's": "2026-12-17T16:01:49", "level": "INFO", "event...'
4 ok          equipo_3
```

Es exactamente la firma de las líneas cortadas del log real: la línea empieza a mitad de un JSON (`s": "2026-...`) y termina en CRLF, porque es el resto de una línea del equipo.

### 4.5 Por qué el manejador nunca consulta el tamaño real

En el Python del contenedor (3.13.18), `RotatingFileHandler.shouldRollover()` decide la rotación con `self.stream.tell()`, que es **su propia posición**, y solo revisa el archivo en disco cuando cree que superó `maxBytes`. Ninguna escritura normal lo obliga a refrescar el tamaño. Por eso, en el log real, el contenedor llegó a escribir en una posición vieja durante casi 3 horas (incidente 2 de la sección 6).

Que el contenedor escriba en una posición vieja de un archivo que modificó otro sistema es un comportamiento del montaje de carpetas de Windows en Docker Desktop. Este documento no lo explica por dentro: lo mide (A, E y F) y describe sus efectos.

### 4.6 Rotación: dos problemas más, todavía sin daño observado

- **Experimento H, el equipo rota mientras el contenedor tiene el archivo abierto:** el equipo renombró el archivo a `.1` y creó uno nuevo. Las escrituras siguientes del contenedor **fueron al `.1`**, no al nuevo. El contenedor sigue al archivo renombrado hasta que se reinicia o rota por su cuenta.
- **Experimento G, dos procesos del equipo escriben y rotan el mismo archivo:** cada uno escribió 3000 líneas con el manejador de la API, en la carpeta temporal. No quedó ninguna línea cortada, pero **sobrevivieron 5493 de 6000: se perdieron 507**. Cada proceso rota por su cuenta, y uno sobrescribe el respaldo que dejó el otro.

`logs/rag.jsonl` ocupa hoy 814 923 bytes de 1 000 000. Quedan unas 700 líneas para la próxima rotación.

---

## 5. Cómo reconocer un incidente en el archivo

Un incidente de este tipo deja tres señales:

1. **Una línea que empieza a mitad de un JSON** (`20:11", "level"...`, `T15:25:00", ...`) y termina en CRLF. Es el resto de una línea del equipo.
2. **El orden del archivo contradice el orden del tiempo:** justo antes de la línea cortada hay líneas del contenedor (LF) con hora UTC **posterior** a la de las líneas del equipo (CRLF) que vienen después. Si nadie escribiera encima, sería imposible.
3. **El archivo crece menos de lo esperado**, o no crece: las líneas del contenedor ocupan un lugar que ya tenía el archivo. Eso explica que en la corrida de hoy un conteo de "líneas nuevas" diera 0 aunque el contenedor escribió 53.

---

## 6. Inventario de incidentes

Las 7 líneas malformadas de los dos archivos, de la más antigua a la más reciente. Las horas están en UTC. "Contenedor" y "equipo" se identifican por el fin de línea.

| # | Archivo:línea | Cuándo (UTC) | Qué pasó | Certeza |
|---|---|---|---|---|
| 1 | `rag.jsonl.1:77` | 15-dic 21:35–21:39 | El contenedor (líneas 65–76, de 21:35:38 a 21:39:26) escribió encima del inicio de líneas del equipo que empiezan a las 21:35:52. | Firma completa |
| 2 | `rag.jsonl.1:299` | 16-dic 03:46–06:29 | El contenedor (líneas 131–298) escribió entre 01:05 y 06:29. Desde las 03:46:30, cuando empiezan las líneas del equipo, hasta las 06:29:35, siguió escribiendo en una posición vieja: **casi 3 horas** sin enterarse de lo que agregaba el equipo. | Firma completa |
| 3 | `rag.jsonl.1:3019` | 16-dic 21:47:13 | Línea cortada **dentro de un tramo escrito solo por el equipo**. En ese segundo se entremezclan líneas de 46 consultas distintas: había dos o más procesos del equipo escribiendo a la vez. El experimento G con dos procesos no reprodujo líneas cortadas. | Causa no confirmada |
| 4 | `rag.jsonl.1:3112` | 16-dic 21:47:13 | Línea vacía terminada en LF, en el mismo tramo y segundo que la #3. | Causa no confirmada |
| 5 | `rag.jsonl:1511` | 17-dic 06:20–06:21 | El contenedor (líneas 1421–1510, de 06:18:30 a 06:21:05) escribió encima del inicio del tramo del equipo que empieza a las 06:20:11 (líneas 1512–2306, varios scripts durante 6,5 minutos). | Firma completa |
| 6 | `rag.jsonl:2393` | 17-dic 06:28–06:29 | El contenedor (líneas 2307–2392, hasta 06:29:25) escribió encima de una ráfaga del equipo: 108 líneas en 3 segundos (06:28:57–06:29:00), con preguntas de los ejemplos de `docs/api.md`. Es compatible con una corrida de `pytest` anterior a `tests/conftest.py`, que escribía 127 líneas: se habrían perdido unas 19. | Firma completa; autor probable |
| 7 | `rag.jsonl:2997` | 17-dic 18:24–18:25 | Detalle abajo. | Firma completa, autor confirmado |

**Detalle del incidente 7 (hoy):**

1. 18:24:19: el contenedor arranca tras la reconstrucción del commit `b1db623` y abre el archivo, que en ese momento termina en la línea 2925.
2. 18:24:47–18:24:55: el cliente externo hace sus consultas y el contenedor escribe 18 líneas (2926–2943), en el lugar correcto, porque nadie más había escrito.
3. 18:25:00: `verificar_mitigaciones.py` corre en el equipo y agrega sus líneas al final real del archivo, después de la 2943. Sus 8 preguntas coinciden con las de ese script.
4. 18:25:07–18:25:38: `registrar_ejecucion.py` envía los escenarios y el contenedor escribe 53 líneas (14 543 bytes) **desde el final de su línea 2943**, encima de las líneas de las mitigaciones.
5. Quedan 40 líneas completas de las mitigaciones (2998–3037) y una cortada (2997). En la copia aislada, ese script escribe 97 líneas por corrida, así que **se perdieron unas 56**.

**Pérdidas sin línea cortada:** en cada incidente se perdieron líneas del equipo sin dejar rastro, salvo la del borde. Para los incidentes 1, 2 y 5 no se puede saber cuántas.

**Un incidente relacionado, causado en la sesión anterior.** Para quitar las 127 líneas que dejó la prueba de `pytest` sin `conftest.py`, se reemplazó `logs/rag.jsonl` por una versión recortada a 2501 líneas. El contenedor siguió escribiendo en el archivo anterior, que tenía abierto (el mismo efecto del experimento H), y hubo que reiniciarlo con `docker compose restart api`. Se perdió la línea de una consulta de prueba. Por eso, entre la línea 2501 (06:29:00) y la 2502 (06:41:50) del archivo actual hay un salto.

---

## 7. Qué está corregido y qué no

**Corregido**

- `ae70140`: `tests/conftest.py` manda los registros de cada prueba a un archivo temporal. Se midió dos veces: el log real conservó el mismo hash antes y después de `pytest`, y la copia aislada no recibió ninguna línea. Esto cerró la fuente del incidente 6.
- **D-10**: un archivo por escritor y `ts` en UTC (opciones A y D de la sección 8).
  - `src/logs.py` lee `RAG_LOG_ARCHIVO`. Vacía o ausente, cada proceso escribe en su propio archivo, `logs/local/<script>-<fecha UTC>-<pid>.jsonl`. `.env.example` la trae vacía.
  - Se aplicó en dos pasos. La primera versión mandaba todo el equipo a un solo `logs/rag_local.jsonl`, y dos scripts que corrían a la vez lo compartían. Ese archivo se borró el 2026-12-17, después de la comprobación de la sección 7.2; las cifras de la sección 7.1 se midieron antes.
  - `compose.yml` la fija en `/app/logs/rag.jsonl` para el servicio `api`. Es un valor fijo, no se toma de `.env`, para que ninguna configuración local lo cambie. El `Dockerfile` la fija igual, para quien levante la imagen sin Compose.
  - `JsonFormatter` escribe `ts` en UTC con `Z` en los dos lados.
  - El nombre del script sale de `sys.argv[0]` y la ruta se elige una vez por proceso. El manejador se abre con `delay=True`: un proceso que importa el servicio sin escribir nada no deja un archivo vacío.
  - Con un solo escritor por archivo dejan de aplicar el incidente 7, el experimento H (que el equipo rote el archivo del contenedor) y el G, tanto entre el equipo y el contenedor como entre dos scripts del equipo.

**Sin corregir**

- El contenedor sigue sin consultar el tamaño real del archivo (sección 4.5). Ya no hace daño, porque nadie más escribe en `rag.jsonl`.
- Las 7 líneas malformadas siguen en los archivos, y las líneas anteriores a D-10 conservan `ts` en hora local. Quien lea el log debe saltarse las líneas que no son JSON válido.

### 7.1 Comprobación de D-10

- **Pruebas:** `tests/parciales/test_archivo_log.py` tiene 8 pruebas: ruta por omisión, variable vacía o con espacios, variable con valor, `compose.yml`, `Dockerfile` y `ts` en UTC. Detectan los 6 mutantes probados: volver a `rag.jsonl` por omisión, no recortar espacios, `ts` en hora local, quitar la variable de `compose.yml`, quitarla del `Dockerfile` y que `configurar_logger()` ignore la variable. La suite completa pasa: 117 pruebas.
Esta comprobación es de la primera versión, con `logs/rag_local.jsonl` compartido por el equipo. La del archivo por proceso está en la sección 7.2.

- **Equipo:** se corrieron `verificar_mitigaciones.py` y `verificar_riesgos.py` sobre el proyecto real. Escribieron 274 líneas en `logs/rag_local.jsonl` (97 + 177, lo mismo que en la copia aislada), todas JSON válido y con `ts` en UTC. `logs/rag.jsonl` no cambió ni un byte (3037 líneas y 814 923 bytes, antes y después).
- **En vivo con el contenedor:** con la imagen reconstruida (`RAG_LOG_ARCHIVO=/app/logs/rag.jsonl` dentro del contenedor), se repitió la secuencia del incidente 7, intercalando escrituras de los dos lados: `cliente_externo.py`, `verificar_mitigaciones.py` en el equipo, `cliente_externo.py`, `verificar_riesgos.py` en el equipo y `cliente_externo.py`.
  - `logs/rag.jsonl` recibió 54 líneas nuevas, todas del contenedor (LF), JSON válido y con `ts` en UTC: 12 consultas y 12 líneas `consulta_completada`, 18 líneas por corrida del cliente, como antes del cambio.
  - `logs/rag_local.jsonl` recibió las 274 líneas del equipo (97 + 177), todas válidas.
  - En los dos archivos, el hash de los bytes que ya existían antes de la secuencia no cambió: nadie escribió encima de nada.

### 7.2 Comprobación del archivo por proceso

- **Pruebas:** `tests/parciales/test_archivo_log.py` pasó de 8 a 16 pruebas. Las nuevas cubren la ruta por omisión dentro de `logs/local/` con el pid en el nombre, que la ruta no cambie durante el proceso, que otro pid reciba otro archivo, el nombre del script en 5 casos (`python script.py`, `python -m`, `python -c`, sin nombre y con caracteres raros) y que el manejador no cree el archivo antes de la primera línea. Detectan los 5 mutantes probados: quitar el pid del nombre, recalcular la ruta en cada llamada, abrir sin `delay`, escribir fuera de `logs/local/` y dejar `__main__` como nombre con `python -m`. La suite completa pasa (132 pruebas) y deja `logs/local/` vacía.
- **Experimento G repetido, con la configuración por omisión:** dos procesos escribieron 6000 líneas cada uno a la vez, sin `RAG_LOG_ARCHIVO`, en la copia aislada. Cada uno creó su archivo y lo rotó una vez (dos archivos por proceso). Sobrevivieron las 12 000 líneas, sin índices repetidos ni faltantes, ninguna malformada, y cada archivo tiene líneas de un solo proceso. En el experimento G original se perdieron 507 de 6000.
- **En vivo, tres a la vez:** con el contenedor arriba, se lanzaron juntos `verificar_mitigaciones.py` y `verificar_riesgos.py` en el equipo y `cliente_externo.py` contra el contenedor. Los tres terminaron bien (el cliente, 12 de 12).
  - `logs/local/` recibió tres archivos, todos con fin de línea CRLF y JSON válido: `verificar_mitigaciones` 97 líneas, `verificar_riesgos` 159 y `generar_api_md` 18 (el subproceso de `verificar_riesgos`).
  - `logs/rag.jsonl` recibió 18 líneas, todas del contenedor (LF): las 4 consultas del cliente que llegan al servicio, con sus 4 líneas `consulta_completada`.
  - El hash de los bytes que `logs/rag.jsonl` tenía antes no cambió, y `logs/rag.jsonl.1` y `logs/rag_local.jsonl` quedaron idénticos byte a byte.

**Correcciones a lo dicho antes**

- El registro de ejecución sobre `ae70140` decía que las 2 líneas cortadas de entonces (#5 y #6) se debían a que "`pytest` en el host escribía en el mismo archivo que el contenedor". Es incompleto: `pytest` aportaba las líneas, pero quien las cortó fue el contenedor al escribir encima. Con `conftest.py` desapareció esa fuente, no el mecanismo.
- Esas no eran las únicas líneas dañadas: `rag.jsonl.1` tiene 4 más (#1 a #4).

---

## 8. Opciones que se evaluaron

| Opción | Qué resuelve | Costo |
|---|---|---|
| **A. Los scripts del equipo escriben en su propio archivo** (según `RAG_LOG_ARCHIVO`; el contenedor sigue en `rag.jsonl`). Primero fue un solo `logs/rag_local.jsonl` para todo el equipo; después, un archivo por proceso en `logs/local/`. **Aplicada (D-10).** | Cada archivo tiene un solo escritor: desaparecen las escrituras encima y los problemas de rotación entre los dos lados y entre dos scripts del equipo | Un cambio chico en `src/logs.py`. Las consultas simuladas del equipo dejan de mezclarse con las reales, que además es más claro para leer el log. Cada corrida deja un archivo en `logs/local/`, que hay que vaciar a mano |
| B. Que el contenedor abra y cierre el archivo en cada escritura (experimento C) | Las escrituras encima | Más lento; dos procesos que rotan siguen pudiendo pisarse (G) |
| C. Detener `api` antes de correr scripts del equipo | Todo, mientras se cumpla | Depende de acordarse; no hay nada que lo obligue |
| **D. Escribir `ts` en UTC en los dos lados. Aplicada (D-10).** | Solo la confusión de horas (no el daño) | Mínimo; conviene combinarlo con A |

Se aplicaron **A** y **D**. B y C quedaron descartadas por los costos de la tabla (ver también D-10 en `docs/decisiones.md`).

---

## 9. Cómo revisar el log uno mismo

Este script lista los tramos de cada archivo según quién escribió (CRLF o LF), con la hora UTC de la primera y la última línea de cada tramo, y marca las líneas que no son JSON válido. Las líneas posteriores a D-10 traen `ts` con `Z` y ya están en UTC. Se corre desde `gate_3/`:

```python
import json, pathlib, datetime as dt


def imprimir(tramo):
    quien, desde, hasta, primera, ultima = tramo
    print(f"  {desde:>5}-{hasta:<5} {quien:<10} UTC {primera:%m-%d %H:%M:%S} .. {ultima:%m-%d %H:%M:%S}")


archivos = ["logs/rag.jsonl.1", "logs/rag.jsonl", "logs/rag_local.jsonl"]
archivos += sorted(str(p) for p in pathlib.Path("logs/local").glob("*.jsonl*"))
for nombre in archivos:
    if not pathlib.Path(nombre).exists():
        continue
    lineas = pathlib.Path(nombre).read_bytes().split(b"\n")[:-1]
    print("==", nombre, len(lineas), "lineas")
    tramo = None
    for i, crudo in enumerate(lineas, 1):
        equipo = crudo.endswith(b"\r")
        quien = "equipo" if equipo else "contenedor"
        try:
            d = json.loads(crudo)
        except ValueError:
            if tramo:
                imprimir(tramo)
            print(f"  {i:>5}       MALFORMADA ({quien}): {crudo[:60]!r}")
            tramo = None
            continue
        utc = d["ts"].endswith("Z")  # desde D-10
        hora = dt.datetime.fromisoformat(d["ts"].rstrip("Z")) + dt.timedelta(hours=0 if utc or not equipo else 3)
        if tramo and tramo[0] == quien:
            tramo[2], tramo[4] = i, hora
        else:
            if tramo:
                imprimir(tramo)
            tramo = [quien, i, i, hora, hora]
    if tramo:
        imprimir(tramo)
```

Una línea del contenedor con hora posterior a la de la línea del equipo que viene después indica que el contenedor escribió encima (sección 5). Desde D-10, `logs/rag.jsonl` solo debería recibir tramos `contenedor`, y cada archivo de `logs/local/`, un solo tramo `equipo`. El script también lee `logs/rag_local.jsonl`, de la primera versión de D-10, si todavía existe en el equipo; en este proyecto se borró el 2026-12-17.

Para contar fines de línea conviene Python en modo binario, como este script. En la comprobación de la sección 7.2, `grep -c $'\r$'` en Git Bash contó como CRLF 18 líneas del contenedor que terminaban en LF.

---

## 10. Límites de este análisis

- El mecanismo se midió con archivos de prueba y con el manejador real de la API, en este equipo (Windows 11, Docker Desktop). No se probó en Linux ni en macOS, donde el montaje de carpetas funciona distinto.
- La causa de los incidentes 3 y 4 no se confirmó.
- El archivo por proceso se probó con dos y tres procesos a la vez, no con más. El nombre lleva el pid, y dos procesos vivos no comparten pid; dos procesos que no corren a la vez sí pueden recibir el mismo pid, pero el nombre también lleva la hora de inicio, con resolución de un segundo, y aunque coincidieran escribirían uno después del otro.
- La autoría de los tramos del equipo antes de hoy se deduce de las preguntas, que se repiten entre varios scripts, y de la cantidad y la velocidad de las líneas. Solo el incidente 7 tiene autor confirmado.
- La pérdida de unas 56 líneas en el incidente 7 supone que la corrida real de `verificar_mitigaciones.py` escribió lo mismo que en la copia (97 líneas).
