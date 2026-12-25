"""Aritmética modular en Z_p; todas las funciones devuelven valores en [0, p).

El primo p no es una constante: lo genera el administrador al azar en cada
votación (``generar_primo``) y se publica en opciones.json, así que todas las
funciones lo reciben como argumento.
"""

import secrets

from Crypto.Util.number import getPrime, isPrime


def generar_primo(bits):
    """Primo aleatorio de exactamente ``bits`` bits (generador seguro y Miller-Rabin)."""
    p = getPrime(bits)
    if p.bit_length() != bits or not isPrime(p):
        raise ValueError("No se ha podido generar un primo válido")
    return p


def es_primo(n):
    """True si n es primo (test probabilístico con error despreciable)."""
    return isinstance(n, int) and not isinstance(n, bool) and n > 1 and bool(isPrime(n))


def reducir(a, p):
    """a mod p."""
    return a % p


def sumar(a, b, p):
    """(a + b) mod p."""
    return (a + b) % p


def restar(a, b, p):
    """(a - b) mod p, nunca negativo."""
    return (a - b) % p


def multiplicar(a, b, p):
    """(a * b) mod p."""
    return (a * b) % p


def inverso(a, p):
    """Inverso multiplicativo; ZeroDivisionError si a ≡ 0."""
    a %= p
    if a == 0:
        raise ZeroDivisionError("0 no tiene inverso módulo p")
    return pow(a, -1, p)


def aleatorio(p):
    """Elemento aleatorio seguro de [0, p)."""
    return secrets.randbelow(p)


def aleatorio_no_nulo(p):
    """Elemento aleatorio seguro de [1, p)."""
    return 1 + secrets.randbelow(p - 1)


def aleatorios_distintos(n, p):
    """n elementos no nulos y distintos de Z_p (los alfas de la fila 1)."""
    if n > p - 1:
        raise ValueError("No hay suficientes valores no nulos en Z_p")
    valores = set()
    while len(valores) < n:
        valores.add(aleatorio_no_nulo(p))
    lista = list(valores)
    secrets.SystemRandom().shuffle(lista)
    return lista
