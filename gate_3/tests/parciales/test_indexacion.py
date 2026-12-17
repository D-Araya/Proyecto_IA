"""R6: indexar dos veces no duplica chunks y la búsqueda de prueba respeta el rol.

Usa Chroma real en una carpeta temporal con ``DeterministicFakeEmbedding``
(modo simulado): sin red ni consumo de tokens.
"""

from pathlib import Path
import sys

RUTA_GATE_3 = Path(__file__).resolve().parents[2]
if str(RUTA_GATE_3) not in sys.path:
    sys.path.insert(0, str(RUTA_GATE_3))

from src.indexar import (
    buscar_chunks,
    cargar_documentos_corpus,
    cargar_o_crear_indice,
    dividir_en_chunks,
)


def chunks_esperados() -> int:
    """Cuenta los chunks que produce el corpus real, la fuente de verdad."""
    chunks, _ = dividir_en_chunks(cargar_documentos_corpus())
    return len(chunks)


def test_indexar_dos_veces_no_duplica(tmp_path):
    destino = tmp_path / "indice"
    esperados = chunks_esperados()

    vs1, estado1 = cargar_o_crear_indice(persist_directory=destino, simulado=True)
    ids1 = vs1.get()["ids"]
    vs2, estado2 = cargar_o_crear_indice(persist_directory=destino, simulado=True)
    ids2 = vs2.get()["ids"]

    assert estado1 == "indice_creado"
    assert estado2 == "indice_reutilizado"
    assert len(ids1) == len(ids2) == len(set(ids2)) == esperados
    assert sorted(ids1) == sorted(ids2)


def test_reindexar_forzado_tampoco_duplica(tmp_path):
    destino = tmp_path / "indice"
    esperados = chunks_esperados()

    cargar_o_crear_indice(persist_directory=destino, simulado=True)
    vs, estado = cargar_o_crear_indice(
        persist_directory=destino, simulado=True, forzar_reindex=True
    )

    ids = vs.get()["ids"]
    assert estado == "indice_creado"
    assert len(ids) == len(set(ids)) == esperados


def test_busqueda_de_prueba_devuelve_chunks_con_fuente_y_distancia(tmp_path):
    vs, _ = cargar_o_crear_indice(persist_directory=tmp_path / "indice", simulado=True)

    resultados = buscar_chunks(vs, "Como se calcula el margen?", k=3, nivel_acceso=1)

    assert len(resultados) == 3
    for doc, distancia in resultados:
        assert doc.page_content.strip()
        assert doc.metadata["fuente"].endswith(".md")
        assert doc.metadata["chunk_id"]
        assert isinstance(distancia, float)


def test_busqueda_de_asesor_nunca_trae_chunks_de_admin(tmp_path):
    vs, _ = cargar_o_crear_indice(persist_directory=tmp_path / "indice", simulado=True)
    total = len(vs.get()["ids"])

    # k igual al total: si el filtro fallara, aparecerían los chunks de nivel 2.
    asesor = buscar_chunks(vs, "excepcion de margen", k=total, nivel_acceso=1)
    admin = buscar_chunks(vs, "excepcion de margen", k=total, nivel_acceso=2)

    assert asesor and all(d.metadata["nivel_acceso"] == 1 for d, _ in asesor)
    assert any(d.metadata["nivel_acceso"] == 2 for d, _ in admin)
    assert len(admin) == total > len(asesor)
