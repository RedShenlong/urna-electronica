"""Kyber para acordar la clave AES de una conversación y sobres AES con esa clave.

Kyber solo se usa UNA vez por conversación, al abrirla:

Emisor:   pública del receptor ← claves_publicas.json
          K_AES = clave AES nueva (texto plano)
          (s, kem) = Kyber.encapsular(pública del receptor)
          K' = AES_s(K_AES)                       → viaja {kem, K'}
Receptor: s = Kyber.desencapsular(su privada, kem)
          K_AES = AES⁻¹_s(K')

Después, todos los mensajes de esa conversación (en los dos sentidos) van en
sobres {emisor, receptor, seq, cifrado} con cifrado = AES_K_AES({tipo, datos}).
"""

import base64
import binascii
import json

import config
from cripto import aes, claves, kyber


CAMPOS_ACUERDO = ("emisor", "receptor", "kem", "clave")
CAMPOS_SOBRE = ("emisor", "receptor", "seq", "cifrado")


def serializar(objeto):
    """JSON compacto y ordenado para que ambos extremos generen los mismos bytes."""
    return json.dumps(
        objeto,
        separators=config.JSON_SEPARADORES,
        sort_keys=config.JSON_ORDENAR_CLAVES,
        ensure_ascii=False,
    ).encode(config.CODIFICACION)


def cabecera(emisor, receptor, seq):
    """AAD de un sobre: emisor, receptor y número de secuencia."""
    return serializar({"emisor": emisor, "receptor": receptor, "seq": seq})


def cabecera_acuerdo(emisor, receptor):
    """AAD del acuerdo Kyber: liga la clave cifrada a quién la envía y a quién."""
    return serializar({"emisor": emisor, "receptor": receptor, "kyber": config.KYBER_NOMBRE})


# --- Acuerdo de la clave AES con Kyber (una vez por conversación) ---------------

def acordar_clave(emisor, receptor, publica_receptor, traza=None):
    """Emisor: genera K_AES y la protege con la pública del receptor.

    Devuelve (K_AES, acuerdo) donde ``acuerdo`` = {emisor, receptor, kem, clave} es lo
    único que viaja. Si se pasa ``traza`` (dict) se rellena con K_AES y el secreto s
    para que las interfaces puedan enseñarlos; nunca van en el acuerdo.
    """
    clave_aes = claves.generar_clave()
    secreto, kem = kyber.encapsular(publica_receptor)
    if traza is not None:
        traza.update(clave_aes=clave_aes.hex(), secreto=secreto.hex())
    acuerdo = {
        "emisor": emisor,
        "receptor": receptor,
        "kem": base64.b64encode(kem).decode("ascii"),
        "clave": aes.cifrar(clave_aes, secreto, cabecera_acuerdo(emisor, receptor)),
    }
    return clave_aes, acuerdo


def recuperar_clave(acuerdo, privada_receptor, traza=None):
    """Receptor: con su privada saca s del kem y descifra K_AES; ValueError si algo no cuadra."""
    if not isinstance(acuerdo, dict) or set(acuerdo) != set(CAMPOS_ACUERDO):
        raise ValueError("Acuerdo Kyber mal formado")
    try:
        kem = base64.b64decode(acuerdo["kem"], validate=True)
    except (binascii.Error, TypeError, ValueError) as error:
        raise ValueError("Cifrado Kyber (kem) mal formado") from error
    secreto = kyber.desencapsular(privada_receptor, kem)
    clave_aes = aes.descifrar(acuerdo["clave"], secreto, cabecera_acuerdo(acuerdo["emisor"], acuerdo["receptor"]))
    if traza is not None:
        traza.update(clave_aes=clave_aes.hex(), secreto=secreto.hex())
    return clave_aes


# --- Mensajes de la conversación: solo AES con la clave acordada ---------------

def cerrar(emisor, receptor, seq, tipo, datos, clave_aes):
    """Cifra {tipo, datos} con la clave AES de la conversación."""
    return {
        "emisor": emisor,
        "receptor": receptor,
        "seq": seq,
        "cifrado": aes.cifrar(serializar({"tipo": tipo, "datos": datos}), clave_aes,
                              cabecera(emisor, receptor, seq)),
    }


def abrir(sobre, clave_aes):
    """Descifra un sobre con la clave AES de la conversación; ValueError si está manipulado."""
    if not isinstance(sobre, dict) or set(sobre) != set(CAMPOS_SOBRE):
        raise ValueError("Sobre mal formado")
    aad = cabecera(sobre["emisor"], sobre["receptor"], sobre["seq"])
    mensaje = json.loads(aes.descifrar(sobre["cifrado"], clave_aes, aad))
    return mensaje["tipo"], mensaje["datos"]
