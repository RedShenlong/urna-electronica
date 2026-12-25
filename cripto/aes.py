"""AES-256-GCM. Formato: Base64(nonce(12) + texto cifrado + etiqueta(16))."""

import base64
import binascii

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

import config


def _comprobar_clave(clave):
    """Lanza ValueError si la clave no mide config.AES_TAM_CLAVE bytes."""
    if not isinstance(clave, (bytes, bytearray)) or len(clave) != config.AES_TAM_CLAVE:
        raise ValueError("La clave AES debe medir 32 bytes")


def cifrar(datos, clave, aad=b""):
    """Cifra bytes con un nonce nuevo y autentica también el AAD."""
    _comprobar_clave(clave)
    nonce = get_random_bytes(config.AES_TAM_NONCE)
    cifrador = AES.new(clave, AES.MODE_GCM, nonce=nonce, mac_len=config.AES_TAM_TAG)
    cifrador.update(aad)
    texto, etiqueta = cifrador.encrypt_and_digest(datos)
    return base64.b64encode(nonce + texto + etiqueta).decode("ascii")


def descifrar(cifrado, clave, aad=b""):
    """Descifra y verifica la etiqueta; ValueError si algo no cuadra."""
    _comprobar_clave(clave)
    try:
        crudo = base64.b64decode(cifrado, validate=True)
    except (binascii.Error, TypeError) as error:
        raise ValueError("Texto cifrado mal formado") from error
    if len(crudo) < config.AES_TAM_NONCE + config.AES_TAM_TAG:
        raise ValueError("Texto cifrado demasiado corto")
    nonce = crudo[:config.AES_TAM_NONCE]
    texto = crudo[config.AES_TAM_NONCE:-config.AES_TAM_TAG]
    etiqueta = crudo[-config.AES_TAM_TAG:]
    descifrador = AES.new(clave, AES.MODE_GCM, nonce=nonce, mac_len=config.AES_TAM_TAG)
    descifrador.update(aad)
    return descifrador.decrypt_and_verify(texto, etiqueta)


def cifrar_entero(n, clave, aad=b""):
    """Cifra un entero como su texto decimal."""
    return cifrar(str(n).encode(config.CODIFICACION), clave, aad)


def descifrar_entero(cifrado, clave, aad=b""):
    """Inversa de cifrar_entero."""
    return int(descifrar(cifrado, clave, aad).decode(config.CODIFICACION))
