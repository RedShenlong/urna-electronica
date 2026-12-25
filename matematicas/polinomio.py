"""Polinomios en Z_p como lista de coeficientes en orden creciente [a0, ..., ad].

p es el primo de la votación (publicado en opciones.json), no una constante.
"""

import config
from matematicas import zp


def polinomio_aleatorio(p, grado=config.GRADO_POLINOMIO):
    """Polinomio aleatorio de grado exacto (coeficiente principal no nulo)."""
    return [zp.aleatorio(p) for _ in range(grado)] + [zp.aleatorio_no_nulo(p)]


def evaluar(coeficientes, x, p):
    """Evalúa en x con la regla de Horner módulo p."""
    resultado = 0
    for a in reversed(coeficientes):
        resultado = (resultado * x + a) % p
    return resultado


def evaluar_en_alfas(coeficientes, alfas, p):
    """Evalúa el polinomio en cada alfa de la fila 1."""
    return [evaluar(coeficientes, alfa, p) for alfa in alfas]
