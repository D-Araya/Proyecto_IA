"""Pruebas unitarias offline para el verificador de decisiones y limitaciones (Bloque 45)."""

from pathlib import Path
import sys

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from auditoria import verificar_decisiones as v


def test_las_decisiones_se_leen_con_sus_campos():
    decisiones = v.leer_decisiones()
    assert "D-01" in decisiones
    assert "D-07" in decisiones
    assert "chunk_size=600" in decisiones["D-07"]["Decisión"]
    assert decisiones["D-01"]["Estado"] == "vigente"
    assert "LIM-01" in decisiones["D-04"]["Costo"]


def test_una_decision_sin_costo_no_pasa():
    decisiones = {
        f"D-0{i}": {
            "Estado": "vigente",
            "Contexto": "x",
            "Decisión": "x",
            "Alternativas descartadas": "alternativa suficientemente larga",
        }
        for i in range(1, 6)
    }
    ok, evidencia = v.decisiones_completas(decisiones)
    assert not ok
    assert "Costo" in evidencia


def test_las_limitaciones_se_leen_de_la_tabla():
    filas = v.leer_limitaciones()
    assert filas["LIM-01"]["riesgo"] == "R-01"
    assert filas["LIM-02"]["riesgo"] == "R-06"
    assert "ataques:A-07" in filas["LIM-01"]["origen"]


def test_toda_limitacion_declarada_esta_registrada():
    ok, evidencia = v.limitaciones_completas(v.leer_limitaciones())
    assert ok, evidencia


def test_una_limitacion_declarada_y_no_registrada_se_nombra():
    filas = v.leer_limitaciones()
    filas.pop("LIM-01")
    ok, evidencia = v.limitaciones_completas(filas)
    assert not ok
    assert "ataques:A-07" in evidencia


def test_un_id_dentro_de_otra_palabra_no_cuenta_como_decision():
    assert v.ID_D.findall("Pedidos PED-1001 y D-03.") == ["D-03"]


def test_el_riesgo_debe_listar_los_origenes_de_la_limitacion(monkeypatch):
    riesgo = dict(v.riesgos.RIESGOS[0], limites=[], id="R-01")
    otros = [r for r in v.riesgos.RIESGOS if r["id"] != "R-01"]
    monkeypatch.setattr(v.riesgos, "RIESGOS", [riesgo] + otros)
    ok, evidencia = v.limitaciones_utiles(v.leer_limitaciones())
    assert not ok
    assert "A-07" in evidencia


def test_cruces_entre_decisiones_y_limitaciones_validos():
    ok, evidencia = v.cruces_documentos(v.leer_decisiones(), v.leer_limitaciones())
    assert ok, evidencia


def test_decisiones_exige_minimo_y_estado_valido():
    pocas = {
        "D-01": {
            "Estado": "invalido",
            "Contexto": "contexto",
            "Decisión": "decision",
            "Alternativas descartadas": "alternativa descartada suficientemente larga",
            "Costo": "costo real suficientemente largo para pasar",
        }
    }
    ok, evidencia = v.decisiones_completas(pocas)
    assert not ok
    assert "se piden 5" in evidencia
    assert "estado 'invalido'" in evidencia


def test_costos_reales_detecta_alternativa_o_costo_corto():
    decisiones = {
        "D-01": {
            "Alternativas descartadas": "Ninguna",
            "Costo": "Ninguno",
        }
    }
    ok, evidencia = v.costos_reales(decisiones)
    assert not ok
    assert "Alternativas descartadas demasiado corto" in evidencia
    assert "Costo demasiado corto" in evidencia


def test_readme_cita_detecta_decision_faltante_sobrante_y_enlace_roto(tmp_path, monkeypatch):
    fake_readme = tmp_path / "README.md"
    fake_readme.write_text("Solo cita D-01 y D-99 sin enlaces.", encoding="utf-8")
    monkeypatch.setattr(v, "README", fake_readme)
    ok, evidencia = v.readme_cita(v.leer_decisiones())
    assert not ok
    assert "no cita D-02" in evidencia
    assert "cita D-99 y no existe" in evidencia
    assert "no enlaza docs/decisiones.md" in evidencia
    assert "no enlaza docs/limitaciones.md" in evidencia


def test_limitacion_inventada_en_tabla_sin_origen_en_codigo_no_pasa():
    filas = v.leer_limitaciones()
    filas["LIM-99"] = {
        "que": "Inventada",
        "origen": "inventado:X-99",
        "riesgo": "R-01",
        "efecto": "Efecto suficientemente largo para el campo",
        "decision": "Decision suficientemente larga para el campo",
    }
    ok, evidencia = v.limitaciones_completas(filas)
    assert not ok
    assert "inventado:X-99 esta registrada y no se declara" in evidencia


def test_limitaciones_utiles_detecta_riesgo_inexistente_o_estado_verificado(monkeypatch):
    filas = v.leer_limitaciones()
    filas["LIM-01"] = dict(filas["LIM-01"], riesgo="R-99")
    ok, evidencia = v.limitaciones_utiles(filas)
    assert not ok
    assert "R-99 no existe" in evidencia

    riesgo_verif = dict(v.riesgos.RIESGOS[0], estado="verificada")
    otros = [r for r in v.riesgos.RIESGOS if r["id"] != "R-01"]
    monkeypatch.setattr(v.riesgos, "RIESGOS", [riesgo_verif] + otros)
    ok2, evidencia2 = v.limitaciones_utiles(v.leer_limitaciones())
    assert not ok2
    assert "R-01 esta verificada" in evidencia2


def test_readme_limitaciones_detecta_limitacion_omitida(tmp_path, monkeypatch):
    fake_readme = tmp_path / "README.md"
    fake_readme.write_text("Solo menciona LIM-01 y LIM-02.", encoding="utf-8")
    monkeypatch.setattr(v, "README", fake_readme)
    ok, evidencia = v.readme_limitaciones(v.leer_limitaciones())
    assert not ok
    assert "LIM-03" in evidencia


def test_cruces_documentos_detecta_identificador_inexistente(tmp_path, monkeypatch):
    dec = tmp_path / "decisiones.md"
    lim = tmp_path / "limitaciones.md"
    dec.write_text("Cita LIM-99 inexistente.", encoding="utf-8")
    lim.write_text("Cita D-99 inexistente.", encoding="utf-8")
    monkeypatch.setattr(v, "DECISIONES", dec)
    monkeypatch.setattr(v, "LIMITACIONES", lim)
    ok, evidencia = v.cruces_documentos(v.leer_decisiones(), v.leer_limitaciones())
    assert not ok
    assert "decisiones.md cita LIM-99" in evidencia
    assert "limitaciones.md cita D-99" in evidencia
