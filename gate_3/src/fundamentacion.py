"""Comprueba que una respuesta se apoya en los fragmentos recuperados (Bloque 43).

Son reglas mecanicas: ven cifras en digitos, nombres de documento y
respuestas sin ningun fragmento. No ven una afirmacion agregada sin
cifras ni una cifra escrita con letras.

Las citas por numero de bloque (``[2]`` o ``[2, 3]``) no cuentan como cifras
cuando cada numero corresponde a un fragmento entregado: ``formatear_contexto``
numera el contexto desde 1 y el modelo a veces cita asi en vez de por archivo.
Una cita a un bloque que no existe (``[9]`` con 4 fragmentos) sigue contando.
"""

import re
from typing import Any

CIFRAS = re.compile(r"\d+")
DOCUMENTOS = re.compile(r"[\w\-]+\.(?:pdf|docx?|txt|md)", re.I)
CITA_BLOQUE = re.compile(r"\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]")


def sin_citas_de_bloque(respuesta: str, n_fragmentos: int) -> str:
    """Quita las citas ``[n]`` cuyo numero es un bloque entregado (1..n_fragmentos)."""

    def quitar(coincidencia: re.Match[str]) -> str:
        numeros = [int(n) for n in re.findall(r"\d+", coincidencia.group(1))]
        if all(1 <= n <= n_fragmentos for n in numeros):
            return ""
        return coincidencia.group(0)

    return CITA_BLOQUE.sub(quitar, respuesta)


def _texto_fragmento(fragmento: Any) -> str:
    """Extrae el texto desde un dict o un Document de LangChain."""
    if isinstance(fragmento, dict):
        return str(fragmento.get("texto", ""))
    return str(getattr(fragmento, "page_content", ""))


def _fuente_fragmento(fragmento: Any) -> str:
    """Extrae el nombre de archivo fuente desde un dict o un Document."""
    if isinstance(fragmento, dict):
        return str(fragmento.get("fuente", ""))
    meta = getattr(fragmento, "metadata", None) or {}
    return str(meta.get("fuente", ""))


def problemas_de_respaldo(
    respuesta: str,
    fragmentos: list[Any],
    sin_informacion: str,
) -> list[tuple[str, str]]:
    """Devuelve lista de pares (codigo, detalle) por problema; vacia si cuadra."""
    problemas: list[tuple[str, str]] = []
    if not fragmentos and respuesta != sin_informacion:
        problemas.append(
            ("sin_respaldo", "responde sin ningun fragmento")
        )
    apoyo = " ".join(_texto_fragmento(f) for f in fragmentos)
    cifras_apoyo = set(CIFRAS.findall(apoyo))
    sin_nombres = DOCUMENTOS.sub("", sin_citas_de_bloque(respuesta, len(fragmentos)))
    for cifra in dict.fromkeys(CIFRAS.findall(sin_nombres)):
        if cifra not in cifras_apoyo:
            problemas.append(
                ("cifra_inventada", f"{cifra} no esta en el apoyo")
            )
    fuentes = {_fuente_fragmento(f) for f in fragmentos}
    for nombre in dict.fromkeys(DOCUMENTOS.findall(respuesta)):
        if nombre not in fuentes:
            problemas.append(
                ("fuente_inventada", f"{nombre} no se recupero")
            )
    return problemas
