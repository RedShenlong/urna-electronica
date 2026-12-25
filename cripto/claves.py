"""Generación de claves AES y huellas para mostrarlas."""

import hashlib

from Crypto.Random import get_random_bytes

import config


def generar_clave(tam=config.AES_TAM_CLAVE):
    """Devuelve una clave aleatoria criptográficamente segura."""
    return get_random_bytes(tam)


def huella(clave):
    """Huella corta y pública de una clave (8 primeros hex de su SHA-256)."""
    return hashlib.sha256(clave).hexdigest()[:8]
