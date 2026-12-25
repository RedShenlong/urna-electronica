"""Utilidades de ficheros compartidas por censo y urna."""

import json
import os
import tempfile

import config


def comprobar_permiso(quien, permitidos, fichero):
    """Lanza PermissionError si ``quien`` no puede escribir ``fichero``."""
    if quien not in permitidos:
        raise PermissionError(f"{quien} no tiene permiso para escribir {fichero}")


def escribir_atomico(ruta, texto):
    """Escribe en un temporal y lo renombra, así nunca queda un fichero a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporal = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding=config.CODIFICACION, newline="\n") as f:
            f.write(texto)
        os.replace(temporal, ruta)
    except BaseException:
        if os.path.exists(temporal):
            os.unlink(temporal)
        raise


def leer_lineas_utiles(ruta):
    """Líneas del .txt sin comentarios ni líneas vacías."""
    with open(ruta, encoding=config.CODIFICACION) as f:
        lineas = f.read().splitlines()
    return [l for l in lineas if l.strip() and not l.startswith(config.TXT_COMENTARIO)]


def escribir_json(ruta, datos):
    """Guarda un JSON legible de forma atómica."""
    escribir_atomico(ruta, json.dumps(datos, indent=config.JSON_INDENT, ensure_ascii=False) + "\n")


def leer_json(ruta):
    """Lee un JSON del disco."""
    with open(ruta, encoding=config.CODIFICACION) as f:
        return json.load(f)


def campo_valido(texto):
    """True si el texto no está vacío y no rompe el formato por líneas."""
    return (isinstance(texto, str) and texto.strip() != ""
            and config.TXT_SEPARADOR not in texto
            and "\n" not in texto and "\r" not in texto)
