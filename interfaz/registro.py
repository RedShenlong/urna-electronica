"""Registro de la red (datos/registro_canal.log): solo lo que viaja.

Formatos de línea:
    <fecha> | E -> R | KYBER | kem=<cifrado Kyber Base64> | clave=<clave AES cifrada Base64>
    <fecha> | E -> R | seq=<n> | <mensaje cifrado con la clave AES de la conversación, Base64>
    <fecha> | EVENTO | <texto>
"""

import threading
from datetime import datetime

import config

_cerrojo = threading.Lock()


def _apuntar(texto):
    """Añade una línea con la fecha actual."""
    fecha = datetime.now().isoformat(timespec="seconds")
    config.RUTA_REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    with _cerrojo, open(config.RUTA_REGISTRO, "a", encoding=config.CODIFICACION) as f:
        f.write(f"{fecha} | {texto}\n")


def registrar_acuerdo(acuerdo):
    """Apunta el acuerdo Kyber de una conversación: kem y clave AES cifrada."""
    _apuntar(f"{acuerdo['emisor']} -> {acuerdo['receptor']} | KYBER | "
             f"kem={acuerdo['kem']} | clave={acuerdo['clave']}")


def registrar_mensaje(sobre):
    """Apunta un sobre tal como viaja: cabecera y datos cifrados."""
    _apuntar(f"{sobre['emisor']} -> {sobre['receptor']} | seq={sobre['seq']} | {sobre['cifrado']}")


def registrar_evento(texto):
    """Apunta un suceso (apertura o cierre de una conversación)."""
    _apuntar(f"EVENTO | {texto}")


def leer_registro():
    """Líneas del registro (lista vacía si no existe)."""
    try:
        with open(config.RUTA_REGISTRO, encoding=config.CODIFICACION) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


def borrar_registro():
    """Vacía el registro al empezar una votación nueva."""
    with _cerrojo:
        config.RUTA_REGISTRO.unlink(missing_ok=True)
