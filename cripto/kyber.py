"""Kyber (ML-KEM-768, FIPS 203): par de claves de cada entidad y encapsulado.

Kyber es un KEM: con la clave PÚBLICA del receptor se encapsula un secreto de
32 bytes (se obtiene el secreto y su cifrado) y solo la clave PRIVADA del
receptor recupera ese secreto a partir del cifrado.
"""

from kyber_py.ml_kem import ML_KEM_768

import config


def _comprobar(valor, tam, que):
    """ValueError si ``valor`` no son bytes de ``tam`` de longitud."""
    if not isinstance(valor, (bytes, bytearray)) or len(valor) != tam:
        raise ValueError(f"{que} de Kyber no válida: deben ser {tam} bytes")


def generar_par():
    """Devuelve (clave_publica, clave_privada) nuevas."""
    publica, privada = ML_KEM_768.keygen()
    return publica, privada


def encapsular(publica):
    """Con la pública del receptor: (secreto de 32 bytes, cifrado Kyber para enviarle)."""
    _comprobar(publica, config.KYBER_TAM_PUBLICA, "Clave pública")
    try:
        secreto, cifrado = ML_KEM_768.encaps(bytes(publica))
    except ValueError as error:
        raise ValueError("Clave pública de Kyber no válida") from error
    return secreto, cifrado


def desencapsular(privada, cifrado):
    """Con la privada propia recupera el secreto que encapsuló el emisor.

    Si el cifrado está manipulado, ML-KEM devuelve otro secreto (rechazo implícito)
    y será el descifrado AES posterior el que falle.
    """
    _comprobar(privada, config.KYBER_TAM_PRIVADA, "Clave privada")
    _comprobar(cifrado, config.KYBER_TAM_CIFRADO, "Cifrado")
    try:
        return ML_KEM_768.decaps(bytes(privada), bytes(cifrado))
    except ValueError as error:
        raise ValueError("No se puede desencapsular el cifrado de Kyber") from error
