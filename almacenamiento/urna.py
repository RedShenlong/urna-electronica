"""urna.txt (matriz de la votación) y opciones.json.

urna.txt, una línea por fila: ALFAS (fila 1), CONTROL (fila 2 cifrada con Kb),
VOTO (una por voto) y, tras el recuento, RESULTADO y TOTALES.
"""

import copy
import shutil

import config
from almacenamiento import comun
from matematicas import zp


def preparar_directorios():
    """Crea datos/ y datos/comprobantes/ si no existen."""
    config.DIR_COMPROBANTES.mkdir(parents=True, exist_ok=True)


def limpiar_datos(quien):
    """Borra los ficheros de una votación anterior (solo el administrador)."""
    comun.comprobar_permiso(quien, config.ESCRITORES_DATOS, "datos/")
    for ruta in (config.RUTA_OPCIONES, config.RUTA_CENSO, config.RUTA_URNA):
        ruta.unlink(missing_ok=True)
    shutil.rmtree(config.DIR_COMPROBANTES, ignore_errors=True)
    preparar_directorios()


def guardar_opciones(opciones, quien):
    """Escribe opciones.json (primo p de la votación y conjuntos C_i)."""
    comun.comprobar_permiso(quien, config.ESCRITORES_OPCIONES, "opciones.json")
    if not zp.es_primo(opciones.get("p")):
        raise ValueError("opciones.json debe publicar un primo p válido")
    comun.escribir_json(config.RUTA_OPCIONES, opciones)


def cargar_opciones():
    """Lee opciones.json."""
    return comun.leer_json(config.RUTA_OPCIONES)


def primo_publicado():
    """Primo p de esta votación, tal como lo publicó el administrador en opciones.json."""
    return cargar_opciones()["p"]


def _vacia():
    """Urna en memoria recién creada."""
    return {"alfas": [], "control": [], "votos": [], "resultado": None}


def _linea(etiqueta, valores):
    """Une etiqueta y valores con el separador."""
    return config.TXT_SEPARADOR.join([etiqueta] + [str(v) for v in valores])


def _a_texto(urna):
    """Convierte la urna en memoria al formato de urna.txt."""
    lineas = ["# Urna electrónica", _linea(config.URNA_ALFAS, urna["alfas"]),
              _linea(config.URNA_CONTROL, urna["control"])]
    lineas += [_linea(config.URNA_VOTO, fila) for fila in urna["votos"]]
    if urna["resultado"] is not None:
        totales = urna["resultado"]["totales"]
        lineas.append(_linea(config.URNA_RESULTADO, urna["resultado"]["columnas"]))
        lineas.append(_linea(config.URNA_TOTALES, [f"{r}={totales[r]}" for r in config.RESULTADOS]))
    return "\n".join(lineas) + "\n"


def _desde_texto(lineas):
    """Interpreta las líneas útiles de urna.txt."""
    urna = _vacia()
    for linea in lineas:
        etiqueta, *valores = linea.split(config.TXT_SEPARADOR)
        if etiqueta == config.URNA_ALFAS:
            urna["alfas"] = [int(v) for v in valores]
        elif etiqueta == config.URNA_CONTROL:
            urna["control"] = list(valores)
        elif etiqueta == config.URNA_VOTO:
            urna["votos"].append([int(v) for v in valores])
        elif etiqueta == config.URNA_RESULTADO:
            urna["resultado"] = {"columnas": list(valores), "totales": {}}
        elif etiqueta == config.URNA_TOTALES:
            if urna["resultado"] is None:
                raise ValueError("TOTALES sin RESULTADO en urna.txt")
            urna["resultado"]["totales"] = {
                nombre: int(n) for nombre, n in (v.split("=") for v in valores)
            }
        else:
            raise ValueError(f"Etiqueta desconocida en urna.txt: {etiqueta}")
    return urna


def crear_urna(quien):
    """Crea urna.txt vacía."""
    guardar_urna(_vacia(), quien)


def cargar_urna():
    """Lee urna.txt completa."""
    return _desde_texto(comun.leer_lineas_utiles(config.RUTA_URNA))


def guardar_urna(urna, quien):
    """Sobrescribe urna.txt completa."""
    comun.comprobar_permiso(quien, config.ESCRITORES_URNA, "urna.txt")
    comun.escribir_atomico(config.RUTA_URNA, _a_texto(urna))


def _modificar(quien, cambio):
    """Carga la urna, aplica ``cambio`` sobre una copia y la guarda."""
    comun.comprobar_permiso(quien, config.ESCRITORES_URNA, "urna.txt")
    urna = cargar_urna()
    resultado = cambio(urna)
    guardar_urna(urna, quien)
    return resultado


def _validar_alfas(urna, alfas):
    """ValueError si los alfas no son NUM_COLUMNAS distintos o ya existían."""
    if urna["alfas"]:
        raise ValueError("La fila 1 ya está escrita")
    if len(alfas) != config.NUM_COLUMNAS or len(set(alfas)) != config.NUM_COLUMNAS:
        raise ValueError("La fila 1 necesita NUM_COLUMNAS alfas distintos")
    p = primo_publicado()
    if any(not isinstance(a, int) or not 0 < a < p for a in alfas):
        raise ValueError("Los alfas deben ser elementos no nulos de Z_p")


def escribir_fila_alfas(alfas, quien):
    """Escribe la fila 1 (solo una vez)."""
    def cambio(urna):
        """Cambio que se aplica sobre la urna cargada."""
        _validar_alfas(urna, alfas)
        urna["alfas"] = list(alfas)
    _modificar(quien, cambio)


def leer_fila_alfas():
    """Alfas de la fila 1."""
    return cargar_urna()["alfas"]


def _validar_control(celdas):
    """ValueError si la fila 2 no tiene NUM_COLUMNAS celdas de texto válidas."""
    if len(celdas) != config.NUM_COLUMNAS or not all(comun.campo_valido(c) for c in celdas):
        raise ValueError("La fila 2 necesita NUM_COLUMNAS celdas cifradas")


def escribir_fila_control(celdas, quien):
    """Sobrescribe la fila 2 con celdas ya cifradas."""
    def cambio(urna):
        """Cambio que se aplica sobre la urna cargada."""
        _validar_control(celdas)
        urna["control"] = list(celdas)
    _modificar(quien, cambio)


def leer_fila_control():
    """Celdas cifradas de la fila 2."""
    return cargar_urna()["control"]


def _validar_fila_voto(fila):
    """ValueError si la fila no son NUM_COLUMNAS enteros de Z_p."""
    p = primo_publicado()
    if len(fila) != config.NUM_COLUMNAS or any(
            not isinstance(v, int) or isinstance(v, bool) or not 0 <= v < p for v in fila):
        raise ValueError("Una fila de voto son NUM_COLUMNAS enteros de Z_p")


def con_voto(urna, fila, control):
    """Copia de la urna con una fila de voto más y la fila 2 nueva."""
    _validar_fila_voto(fila)
    _validar_control(control)
    nueva = copy.deepcopy(urna)
    nueva["votos"].append(list(fila))
    nueva["control"] = list(control)
    return nueva


def anadir_fila_voto(fila, quien):
    """Añade una fila de voto y devuelve su índice (0 el primero)."""
    def cambio(urna):
        """Cambio que se aplica sobre la urna cargada."""
        _validar_fila_voto(fila)
        urna["votos"].append(list(fila))
        return len(urna["votos"]) - 1
    return _modificar(quien, cambio)


def leer_filas_voto():
    """Todas las filas de voto."""
    return cargar_urna()["votos"]


def escribir_resultado(resultado, quien):
    """Escribe RESULTADO y TOTALES al final de la urna."""
    def cambio(urna):
        """Cambio que se aplica sobre la urna cargada."""
        if len(resultado["columnas"]) != config.NUM_COLUMNAS:
            raise ValueError("El resultado necesita NUM_COLUMNAS columnas")
        urna["resultado"] = copy.deepcopy(resultado)
    _modificar(quien, cambio)
