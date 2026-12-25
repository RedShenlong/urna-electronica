"""Codificación de opciones en los conjuntos C_i y decodificación del recuento.

Ni el primo p ni los conjuntos C_i son fijos: en cada votación el administrador
genera un primo p aleatorio, sortea los C_i dentro de Z_p (tamaño y posición al
azar) y publica todo en opciones.json. El resto de entidades lo leen de ahí.
"""

import secrets

import config


def _al_azar_en(rango):
    """Entero aleatorio seguro del rango cerrado [inicio, fin]."""
    inicio, fin = rango
    return inicio + secrets.randbelow(fin - inicio + 1)


def _se_solapan(a, b):
    """True si los rangos cerrados a y b comparten algún valor."""
    return a[0] <= b[1] and b[0] <= a[1]


def sortear_conjuntos(p):
    """C_Sí y C_No nuevos: tamaño y posición al azar en [1, p-1], disjuntos y sin el 0."""
    while True:
        rangos = []
        for _ in range(config.NUM_OPCIONES):
            tam = _al_azar_en((config.TAM_MIN_CONJUNTO, config.TAM_MAX_CONJUNTO))
            inicio = _al_azar_en((1, p - tam))
            rangos.append((inicio, inicio + tam - 1))
        if not _se_solapan(*rangos):
            return rangos


def crear_opciones(p, rangos=None):
    """Contenido público de opciones.json: el primo p de la votación y los C_i.

    Sin ``rangos`` sortea unos C_i nuevos dentro de Z_p.
    """
    rango_si, rango_no = sortear_conjuntos(p) if rangos is None else rangos
    return {
        "p": p,
        "opciones": [
            {"codigo": config.OPCION_SI, "nombre": "Sí", "rango": list(rango_si)},
            {"codigo": config.OPCION_NO, "nombre": "No", "rango": list(rango_no)},
        ],
        "abstencion": config.VALOR_ABSTENCION,
    }


def primo(opciones):
    """Primo p de la votación a partir del contenido de opciones.json."""
    return opciones["p"]


def rangos_publicados(opciones):
    """{código de opción: (inicio, fin)} a partir del contenido de opciones.json."""
    return {o["codigo"]: tuple(o["rango"]) for o in opciones["opciones"]}


def _es_codigo_valido(valor, opciones):
    """True si valor es 0 o cae en algún C_i."""
    return (valor == config.VALOR_ABSTENCION
            or any(a <= valor <= b for a, b in rangos_publicados(opciones).values()))


def elegir_valor(opcion, opciones):
    """Error c que el votante suma a p(alfa_h) según su opción y los C_i publicados."""
    rangos = rangos_publicados(opciones)
    if opcion in (config.OPCION_SI, config.OPCION_NO):
        return _al_azar_en(rangos[opcion])
    if opcion == config.OPCION_ABSTENCION:
        return config.VALOR_ABSTENCION
    if opcion == config.OPCION_NULO:
        while True:
            valor = 1 + secrets.randbelow(primo(opciones) - 1)
            if not _es_codigo_valido(valor, opciones):
                return valor
    raise ValueError(f"Opción de voto desconocida: {opcion!r}")


def rango_de(opcion, opciones):
    """Rango C_i de una opción, (0, 0) para abstención y None para nulo."""
    if opcion == config.OPCION_ABSTENCION:
        return (config.VALOR_ABSTENCION, config.VALOR_ABSTENCION)
    return rangos_publicados(opciones).get(opcion)


def decodificar(diferencia, opciones):
    """Traduce la diferencia de una columna a uno de config.RESULTADOS."""
    if diferencia == config.VALOR_ABSTENCION:
        return config.RESULTADO_ABSTENCION
    rangos = rangos_publicados(opciones)
    a, b = rangos[config.OPCION_SI]
    if a <= diferencia <= b:
        return config.RESULTADO_SI
    a, b = rangos[config.OPCION_NO]
    if a <= diferencia <= b:
        return config.RESULTADO_NO
    return config.RESULTADO_NULO
