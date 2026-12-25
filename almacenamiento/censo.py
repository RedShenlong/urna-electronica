"""Lista de votantes, censo.txt y comprobantes privados de cada votante.

censo.txt: una línea ``dni;nombre;marca`` por persona (marca ``-`` si no ha votado).
"""

import copy

import config
from almacenamiento import comun


def dni_valido(dni):
    """True si el DNI tiene 8 cifras y la letra de control correcta."""
    return (isinstance(dni, str) and len(dni) == 9 and dni[:8].isdigit()
            and dni[8] == config.LETRAS_DNI[int(dni[:8]) % 23])


def cargar_lista_votantes(ruta=None):
    """Lee la lista de votantes de entrada (``dni;nombre`` por línea)."""
    ruta = config.RUTA_LISTA_VOTANTES if ruta is None else ruta
    personas = []
    for linea in comun.leer_lineas_utiles(ruta):
        campos = [c.strip() for c in linea.split(config.TXT_SEPARADOR)]
        if len(campos) != 2:
            raise ValueError(f"Línea de la lista de votantes mal formada: {linea!r}")
        personas.append({"dni": campos[0].upper(), "nombre": campos[1]})
    return personas


def _validar_personas(personas):
    """ValueError si sobran personas o algún DNI o nombre rompe el formato o se repite."""
    if len(personas) > config.NUM_COLUMNAS:
        raise ValueError(f"El censo admite como máximo {config.NUM_COLUMNAS} personas "
                         "(una columna de la urna por votante)")
    vistos = set()
    for persona in personas:
        dni, nombre = persona.get("dni"), persona.get("nombre")
        if not comun.campo_valido(dni) or not comun.campo_valido(nombre):
            raise ValueError(f"DNI o nombre no válido: {persona!r}")
        if not dni_valido(dni):
            raise ValueError(f"DNI con formato o letra incorrectos: {dni}")
        if dni in vistos:
            raise ValueError(f"DNI repetido en el censo: {dni}")
        vistos.add(dni)


def _a_texto(censo):
    """Convierte el censo en memoria al formato de censo.txt."""
    lineas = ["# dni;nombre;marca"]
    for v in censo["votantes"]:
        marca = config.TXT_SIN_MARCA if v["marca"] is None else v["marca"]
        lineas.append(config.TXT_SEPARADOR.join([v["dni"], v["nombre"], marca]))
    return "\n".join(lineas) + "\n"


def crear_censo(personas, quien):
    """Crea censo.txt con todas las marcas vacías."""
    comun.comprobar_permiso(quien, config.ESCRITORES_CENSO, "censo.txt")
    _validar_personas(personas)
    votantes = [{"dni": p["dni"], "nombre": p["nombre"], "marca": None} for p in personas]
    comun.escribir_atomico(config.RUTA_CENSO, _a_texto({"votantes": votantes}))


def cargar_censo():
    """Lee censo.txt y lo devuelve como {"votantes": [...]}."""
    votantes = []
    for linea in comun.leer_lineas_utiles(config.RUTA_CENSO):
        dni, nombre, marca = linea.split(config.TXT_SEPARADOR)
        votantes.append({
            "dni": dni,
            "nombre": nombre,
            "marca": None if marca == config.TXT_SIN_MARCA else marca,
        })
    return {"votantes": votantes}


def guardar_censo(censo, quien):
    """Sobrescribe censo.txt completo (para deshacer la operación atómica)."""
    comun.comprobar_permiso(quien, config.ESCRITORES_CENSO, "censo.txt")
    comun.escribir_atomico(config.RUTA_CENSO, _a_texto(censo))


def buscar(censo, dni):
    """Entrada del DNI dentro de un censo en memoria; KeyError si no está."""
    for votante in censo["votantes"]:
        if votante["dni"] == dni:
            return votante
    raise KeyError(dni)


def esta_en_censo(dni):
    """True si el DNI aparece en el censo."""
    return any(v["dni"] == dni for v in cargar_censo()["votantes"])


def ya_voto(dni):
    """True si el DNI ya tiene marca; KeyError si no está en el censo."""
    return buscar(cargar_censo(), dni)["marca"] is not None


def leer_marca(dni):
    """Marca cifrada del DNI o None si aún no ha votado."""
    return buscar(cargar_censo(), dni)["marca"]


def con_marca(censo, dni, marca_cifrada):
    """Copia del censo con la marca del DNI escrita; ValueError si ya tenía."""
    nuevo = copy.deepcopy(censo)
    votante = buscar(nuevo, dni)
    if votante["marca"] is not None:
        raise ValueError(f"{dni} ya tiene marca en el censo")
    if not comun.campo_valido(marca_cifrada):
        raise ValueError("Marca no válida")
    votante["marca"] = marca_cifrada
    return nuevo


def escribir_marca(dni, marca_cifrada, quien):
    """Escribe la marca E_Kb(h) de un votante en censo.txt."""
    comun.comprobar_permiso(quien, config.ESCRITORES_CENSO, "censo.txt")
    guardar_censo(con_marca(cargar_censo(), dni, marca_cifrada), quien)


def guardar_comprobante(comprobante, quien):
    """Guarda el comprobante privado de un votante (solo él puede)."""
    comun.comprobar_permiso(quien, {comprobante["dni"]}, "su comprobante")
    comun.escribir_json(config.DIR_COMPROBANTES / f"{comprobante['dni']}.json", comprobante)


def cargar_comprobante(dni):
    """Lee el comprobante privado de un votante."""
    return comun.leer_json(config.DIR_COMPROBANTES / f"{dni}.json")
