"""Claves Kyber en disco.

* ``datos/claves_publicas.json``: directorio PÚBLICO que usa el protocolo,
  {"<entidad>": "<clave pública en hexadecimal>", ...}. Solo lo escribe el
  administrador, que es la Entidad Certificadora: publica la pública de cada par
  que emite. Cualquiera puede leerlo.
* ``datos/claves_kyber/``: copia legible de cada par (pública y privada) SOLO
  para la exposición. La escribe cada participante con el par que le entrega la
  Entidad Certificadora (el administrador no guarda los pares de los demás). El
  programa nunca lee de aquí las privadas: cada entidad usa la que tiene en
  memoria. En un sistema real esta carpeta no existiría.

Las dos cosas se borran al empezar cada votación: las claves cambian de una a otra.
"""

import shutil
import threading

import config
from almacenamiento import comun

_cerrojo = threading.Lock()

AVISO_PRIVADA = ("# SOLO PARA LA EXPOSICIÓN: en un sistema real la clave privada nunca se escribe en disco.\n"
                 "# El programa no la lee de aquí; la entidad usa la que tiene en memoria.\n")


def cargar():
    """Todas las claves públicas como {entidad: hex} (vacío si aún no hay fichero)."""
    try:
        return comun.leer_json(config.RUTA_CLAVES_PUBLICAS)
    except FileNotFoundError:
        return {}


def publicar(entidad, publica, quien):
    """Añade o sustituye la clave pública de ``entidad``; solo la Entidad Certificadora."""
    comun.comprobar_permiso(quien, config.ESCRITORES_CLAVES_PUBLICAS, config.RUTA_CLAVES_PUBLICAS.name)
    if not isinstance(publica, (bytes, bytearray)) or len(publica) != config.KYBER_TAM_PUBLICA:
        raise ValueError("Clave pública de Kyber no válida")
    with _cerrojo:
        directorio = cargar()
        directorio[entidad] = bytes(publica).hex()
        comun.escribir_json(config.RUTA_CLAVES_PUBLICAS, directorio)


def vaciar(quien):
    """Deja vacíos el directorio y la carpeta de la exposición (solo el administrador)."""
    comun.comprobar_permiso(quien, {config.ENTIDAD_ADMIN}, config.RUTA_CLAVES_PUBLICAS.name)
    with _cerrojo:
        comun.escribir_json(config.RUTA_CLAVES_PUBLICAS, {})
        shutil.rmtree(config.DIR_CLAVES_KYBER, ignore_errors=True)


def clave_publica(entidad):
    """Clave pública (bytes) de ``entidad``; KeyError si no la ha publicado."""
    with _cerrojo:
        directorio = cargar()
    if entidad not in directorio:
        raise KeyError(f"{entidad} no tiene clave pública en {config.RUTA_CLAVES_PUBLICAS.name}")
    return bytes.fromhex(directorio[entidad])


# --- Copia para la exposición: datos/claves_kyber/ ------------------------------

def _trocear(hexadecimal, ancho=64):
    """Hex partido en líneas para que el fichero se lea bien."""
    return "\n".join(hexadecimal[i:i + ancho] for i in range(0, len(hexadecimal), ancho))


def ruta_publica(entidad):
    """datos/claves_kyber/publicas/<entidad>.txt"""
    return config.DIR_CLAVES_KYBER / "publicas" / f"{entidad}.txt"


def ruta_privada(entidad):
    """datos/claves_kyber/privadas/<entidad>.txt"""
    return config.DIR_CLAVES_KYBER / "privadas" / f"{entidad}.txt"


def exportar_par(entidad, publica, privada, quien):
    """Escribe el par de ``entidad`` en datos/claves_kyber/ para enseñarlo (solo la propia entidad)."""
    comun.comprobar_permiso(quien, {entidad}, config.DIR_CLAVES_KYBER.name)
    comun.escribir_atomico(
        ruta_publica(entidad),
        f"# Clave PÚBLICA Kyber ({config.KYBER_NOMBRE}) de {entidad} · {len(publica)} bytes\n"
        f"# Es la misma que aparece en {config.RUTA_CLAVES_PUBLICAS.name}.\n"
        f"{_trocear(bytes(publica).hex())}\n")
    comun.escribir_atomico(
        ruta_privada(entidad),
        f"# Clave PRIVADA Kyber ({config.KYBER_NOMBRE}) de {entidad} · {len(privada)} bytes\n"
        f"{AVISO_PRIVADA}"
        f"{_trocear(bytes(privada).hex())}\n")


def _leer_hex(ruta):
    """Hex de un fichero de la exposición (sin comentarios ni saltos de línea)."""
    return "".join(l.strip() for l in ruta.read_text(encoding=config.CODIFICACION).splitlines()
                   if l.strip() and not l.startswith("#"))


def cargar_exposicion():
    """{entidad: {"publica": hex, "privada": hex}} con el orden del directorio público."""
    pares = {}
    for entidad in cargar():
        try:
            pares[entidad] = {"publica": _leer_hex(ruta_publica(entidad)),
                              "privada": _leer_hex(ruta_privada(entidad))}
        except FileNotFoundError:
            continue
    return pares
