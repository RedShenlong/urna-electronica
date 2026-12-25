"""Interfaz de terminal: menús, pantallas y narrador de eventos. Solo muestra y pide datos."""

import base64
import os
import sys
import textwrap
import time

import config
from cripto import sobres
from proceso import eventos
from proceso.votacion import VotacionTerminada

if os.name == "nt":
    os.system("")

_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
ANCHO = 78
ANCHO_FICHA = 100
_SUPERINDICES = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _c(codigo, texto):
    """Aplica un color ANSI si la terminal lo admite."""
    return f"\033[{codigo}m{texto}\033[0m" if _COLOR else str(texto)


def negrita(t):
    """Texto en negrita."""
    return _c("1", t)


def tenue(t):
    """Texto atenuado."""
    return _c("2", t)


def verde(t):
    """Texto verde."""
    return _c("32", t)


def rojo(t):
    """Texto rojo."""
    return _c("31", t)


def cian(t):
    """Texto cian."""
    return _c("36", t)


def violeta(t):
    """Texto violeta (bloques de Kyber)."""
    return _c("95", t)


def amarillo(t):
    """Texto amarillo."""
    return _c("33", t)


def azul(t):
    """Texto azul."""
    return _c("36", t)


def magenta(t):
    """Texto magenta."""
    return _c("35", t)


COLOR_RESULTADO = {
    config.RESULTADO_SI: verde,
    config.RESULTADO_NO: rojo,
    config.RESULTADO_ABSTENCION: tenue,
    config.RESULTADO_NULO: amarillo,
}


def recortar(texto, n=14):
    """Acorta un texto largo dejando principio y final."""
    texto = str(texto)
    return texto if len(texto) <= n else f"{texto[:n // 2]}…{texto[-(n - n // 2 - 1):]}"


def miles(n):
    """Entero con punto como separador de miles."""
    return f"{n:,}".replace(",", ".")


def partes_gcm(cifrado):
    """Separa un Base64 de AES-GCM en (nonce, texto cifrado, etiqueta) en hexadecimal."""
    crudo = base64.b64decode(cifrado)
    n, t = config.AES_TAM_NONCE, config.AES_TAM_TAG
    return crudo[:n].hex(), crudo[n:-t].hex(), crudo[-t:].hex()


def campo(etiqueta, valor, color=str, sangria=6, ancho_etiqueta=22):
    """Imprime ``etiqueta  valor`` partiendo los valores largos en varias líneas."""
    prefijo = " " * sangria + etiqueta.ljust(ancho_etiqueta)
    trozos = textwrap.wrap(str(valor), ANCHO_FICHA - len(prefijo),
                           break_long_words=True, break_on_hyphens=False) or [""]
    print(prefijo + color(trozos[0]))
    for trozo in trozos[1:]:
        print(" " * len(prefijo) + color(trozo))


def seccion(texto):
    """Subtítulo dentro de la ficha de un voto."""
    print(azul(f"  ── {texto} " + "─" * max(0, ANCHO_FICHA - len(texto) - 6)))


def limpiar_pantalla():
    """Borra la consola."""
    if os.name == "nt":
        os.system("cls")
    else:
        print("\033[H\033[J", end="")


def pausa(segundos=1.0):
    """Espera para que se lean los mensajes."""
    time.sleep(segundos)


def titulo(texto):
    """Cabecera enmarcada."""
    print()
    print(azul("╔" + "═" * (ANCHO - 2) + "╗"))
    print(azul("║") + negrita(texto.center(ANCHO - 2)) + azul("║"))
    print(azul("╚" + "═" * (ANCHO - 2) + "╝"))


def menu_principal():
    """Muestra el menú principal y devuelve la opción elegida."""
    opciones = {
        "1": "Votación automática (ejemplo: 5 Sí, 3 No, 1 nulo, 1 abstención)",
        "2": "Votación interactiva (tú rellenas cada papeleta)",
        "3": "Interfaz gráfica (ventana animada)",
        "4": "Ver urna",
        "5": "Ver censo",
        "6": "Ver registro de mensajes cifrados",
        "7": "Ver claves Kyber (públicas y privadas)",
        "0": "Salir",
    }
    while True:
        titulo("URNA ELECTRÓNICA · Borrell y Rifà")
        for clave, texto in opciones.items():
            print(f"  {negrita('[' + clave + ']')} {texto}")
        eleccion = input("\nElige una opción: ").strip()
        if eleccion in opciones:
            return eleccion
        print(rojo("Opción no válida."))
        pausa()


def menu_entre_votos():
    """Pausa entre dos votos manuales; devuelve "seguir", "censo", "urna", "claves", "registro" o "terminar"."""
    teclas = {"": "seguir", "c": "censo", "u": "urna", "k": "claves", "r": "registro", "0": "terminar"}
    while True:
        print(negrita("\n  Pausa entre votos"))
        print(f"  {negrita('[Enter]')} Seguir votando   {negrita('[K]')} Ver claves Kyber   "
              f"{negrita('[R]')} Ver registro de la red")
        print(f"  {negrita('[C]')} Ver censo   {negrita('[U]')} Ver urna   {negrita('[0]')} Terminar la votación")
        eleccion = input("  ¿Qué quieres hacer? ").strip().lower()
        if eleccion in teclas:
            return teclas[eleccion]
        print(rojo("  Pulsa Enter, K, R, C, U o 0."))


def pedir_votante(pendientes):
    """Pide un votante por número de la lista o por DNI; '' para cerrar la urna."""
    print(negrita("\nMesa electoral") + tenue("  (Enter vacío o Ctrl+C = terminar la votación)"))
    for i, persona in enumerate(pendientes, start=1):
        print(f"  [{i:>2}] {persona['dni']}  {persona['nombre']}")
    texto = input("Número de la lista o DNI: ").strip().upper()
    if texto.isdigit() and 1 <= int(texto) <= len(pendientes):
        return pendientes[int(texto) - 1]["dni"]
    return texto


def pedir_opcion_voto(votante, papeleta):
    """Muestra la papeleta recibida y pregunta la opción de voto."""
    lineas = [
        f"Votante: {votante.nombre} ({votante.dni})",
        f"Polinomio de grado {papeleta['grado']}, columna secreta h = {papeleta['h'] + 1}",
        f"p(α_h) = {recortar(papeleta['p_alfa_h'], 30)}",
        "",
        "[1] Sí    [2] No    [3] Abstención    [4] Nulo",
        "[0] Terminar la votación (este votante se va sin votar)",
    ]
    ancho = max(len(l) for l in lineas) + 2
    print(amarillo("\n  ┌─ PAPELETA " + "─" * (ancho - 11) + "┐"))
    for linea in lineas:
        texto = negrita(linea.ljust(ancho - 2)) if linea.startswith("[1]") else linea.ljust(ancho - 2)
        print(amarillo("  │ ") + texto + amarillo(" │"))
    print(amarillo("  └" + "─" * ancho + "┘"))
    teclas = {"1": config.OPCION_SI, "2": config.OPCION_NO,
              "3": config.OPCION_ABSTENCION, "4": config.OPCION_NULO}
    while True:
        texto = input("  Tu voto: ").strip()
        if texto in teclas:
            return teclas[texto]
        if texto == "0":
            raise VotacionTerminada()
        print(rojo("  Elige 1, 2, 3, 4 o 0."))


def mostrar_urna(urna):
    """Muestra urna.txt como tabla con columnas 1..10."""
    titulo("URNA (urna.txt)")
    ancho = 10
    cabecera = "Fila".ljust(10) + "".join(f"{m + 1}".rjust(ancho) for m in range(config.NUM_COLUMNAS))
    print(negrita(cabecera))

    def fila(nombre, valores, color=str):
        """Imprime una fila de la tabla."""
        print(nombre.ljust(10) + "".join(color(recortar(v, ancho - 1).rjust(ancho)) for v in valores))

    fila("1 · alfas", urna["alfas"])
    fila("2 · E_Kb", urna["control"], magenta)
    for i, voto in enumerate(urna["votos"], start=3):
        fila(f"{i} · voto", voto)
    if urna["resultado"]:
        print(negrita("Resultado".ljust(10)) + "".join(
            COLOR_RESULTADO[r](r[:ancho - 1].rjust(ancho)) for r in urna["resultado"]["columnas"]))
        mostrar_totales(urna["resultado"]["totales"])


def mostrar_censo(censo):
    """Muestra DNI, nombre y si ha votado (la marca sigue cifrada)."""
    titulo("CENSO (censo.txt)")
    for v in censo["votantes"]:
        estado = verde("votó  ") + magenta(recortar(v["marca"], 20)) if v["marca"] else tenue("sin votar")
        print(f"  {v['dni']}  {v['nombre']:<22} {estado}")


def mostrar_totales(totales):
    """Barras de los totales."""
    total = max(1, sum(totales.values()))
    for nombre in config.RESULTADOS:
        n = totales.get(nombre, 0)
        barra = "█" * round(30 * n / total)
        print(f"  {nombre:<11} {COLOR_RESULTADO[nombre](barra):<30} {n}")


def mostrar_resultados(resultado):
    """Resultado por columna y totales."""
    titulo("ESCRUTINIO")
    print("  " + "  ".join(f"{m + 1}:{COLOR_RESULTADO[r](r)}" for m, r in enumerate(resultado["columnas"])))
    print()
    mostrar_totales(resultado["totales"])
    si, no = resultado["totales"][config.RESULTADO_SI], resultado["totales"][config.RESULTADO_NO]
    veredicto = "GANA EL SÍ" if si > no else "GANA EL NO" if no > si else "EMPATE"
    print("\n  " + negrita(veredicto))


def mostrar_registro(lineas):
    """Muestra el registro del canal, acortando los Base64."""
    titulo("REGISTRO DEL CANAL (solo lo que viaja por la red)")
    if not lineas:
        print(tenue("  (vacío)"))
    for linea in lineas:
        partes = [p.strip() for p in linea.split("|")]
        if len(partes) == 5 and partes[2] == "KYBER":
            fecha, ruta, _, kem, clave = partes
            kem, clave = kem.removeprefix("kem="), clave.removeprefix("clave=")
            print(f"  {tenue(fecha[11:])} {ruta:<24} {violeta(negrita('KYBER'))}   "
                  f"kem={magenta(recortar(kem, 16))} clave AES cifrada={magenta(recortar(clave, 16))}")
        elif len(partes) == 4 and partes[2].startswith("seq="):
            fecha, ruta, seq, cifrado = partes
            print(f"  {tenue(fecha[11:])} {ruta:<24} {seq:<7} AES={magenta(recortar(cifrado, 40))}")
        else:
            print(f"  {tenue(linea[11:19])} {tenue(' · '.join(partes[2:]))}")


def censo_dni(nombre):
    """True si el nombre de entidad es un DNI (un votante)."""
    return len(nombre) == 9 and nombre[:8].isdigit()


def caja_fichero_claves(directorio, resaltar=None, sangria=2, ancho_hex=40):
    """Dibuja datos/claves_publicas.json tal como está en disco (hex recortado)."""
    nombre = config.RUTA_CLAVES_PUBLICAS.name
    margen = " " * sangria
    ancho = ancho_hex + 34
    print(margen + cian("┌─ datos/" + nombre + " " + "─" * max(0, ancho - len(nombre) - 10) + "┐"))
    print(margen + cian("│ ") + "{".ljust(ancho - 1) + cian("│"))
    if not directorio:
        print(margen + cian("│ ") + tenue("   (vacío)".ljust(ancho - 1)) + cian("│"))
    entradas = list(directorio.items())
    for i, (entidad, publica) in enumerate(entradas):
        coma = "," if i < len(entradas) - 1 else " "
        clave = f'"{entidad}":'.ljust(13)
        valor = f'"{recortar(publica, ancho_hex)}"{coma}'
        tam = f"{len(publica) // 2} B"
        relleno = " " * max(0, ancho - 1 - len(f"   {clave} {valor}") - len(tam) - 1)
        if entidad == resaltar:
            linea = amarillo(negrita(f"   {clave} ")) + amarillo(valor) + relleno + amarillo(tam) + " "
            print(margen + cian("│ ") + linea + cian("│") + amarillo("  ◀ pública que se usa"))
        else:
            print(margen + cian("│ ") + f"   {negrita(clave)} {magenta(valor)}" + relleno + tenue(tam) + " "
                  + cian("│"))
    print(margen + cian("│ ") + "}".ljust(ancho - 1) + cian("│"))
    print(margen + cian("└" + "─" * ancho + "┘"))


def mostrar_claves_kyber(directorio, pares):
    """Fichero público de claves y, para la exposición, el par completo de cada entidad."""
    titulo(f"CLAVES KYBER DE ESTA VOTACIÓN ({config.KYBER_NOMBRE})")
    print(tenue("  Todos los pares los ha creado el ADMIN (Entidad Certificadora), que solo guarda el suyo."))
    print(negrita("  1. Fichero PÚBLICO que usa el protocolo (lo escribe la Entidad Certificadora)"))
    caja_fichero_claves(directorio)
    print()
    print(negrita(f"  2. Par que guarda cada participante (copia para la exposición en "
                  f"datos/{config.DIR_CLAVES_KYBER.name}/)"))
    if not pares:
        print(tenue("     (todavía no hay claves: empieza una votación)"))
    for entidad, par in pares.items():
        print(f"     {negrita(entidad.ljust(10))} pública {cian(recortar(par['publica'], 34))} "
              + tenue(str(len(par["publica"]) // 2) + " B"))
        print(f"     {'':10} privada {rojo(recortar(par['privada'], 34))} "
              + tenue(str(len(par["privada"]) // 2) + " B"))
    print(tenue(f"\n  Ficheros completos: datos/{config.DIR_CLAVES_KYBER.name}/publicas/<entidad>.txt y "
                f".../privadas/<entidad>.txt"))
    print(tenue("  En un sistema real la privada nunca saldría de la memoria de su entidad; "
                "el programa no la lee de esos ficheros."))


class Narrador:
    """Suscriptor del bus que cuenta en la terminal lo que hace la lógica."""

    def __init__(self, detalle=True):
        """Con ``detalle`` muestra también cada canal y cada sobre cifrado."""
        self.detalle = detalle
        self._sobres = {}
        self._fichas = {}
        self._alfas = None
        self._kb = None
        self._nombres = {}
        self._votos = 0
        self._directorio = {}
        self._fase_actual = 0
        self._p = None
        self._sesiones = {}

    def __call__(self, evento, d):
        """Traduce un evento a una línea de texto."""
        metodo = getattr(self, f"_{evento}", None)
        if metodo:
            metodo(d)

    def _linea(self, quien, texto):
        """Línea con la entidad que actúa a la izquierda."""
        print(f"  {azul(quien[:9].ljust(9))} {texto}")

    def _fase(self, d):
        """Cabecera de una fase."""
        self._fase_actual = d["numero"]
        titulo(f"FASE {d['numero']} · {d['titulo'].upper()}")

    def _lista_cargada(self, d):
        """El administrador carga la lista de votantes."""
        self._linea("ADMIN", f"carga la lista de votantes ({d['total']} personas)")

    def _censo_inscrito(self, d):
        """Una persona entra en el censo."""
        self._linea("", f"{verde('+')} {d['dni']}  {d['nombre']:<22} → censo.txt (marca '-')")

    def _primo_generado(self, d):
        """El administrador genera el primo p de esta votación."""
        self._p = d["p"]
        self._linea("ADMIN", f"genera el primo p de ESTA votación al azar ({d['bits']} bits, "
                             f"Miller-Rabin): cambia cada vez que se inicializa el sistema")
        self._linea("", f"  p = {amarillo(negrita(str(d['p'])))}")

    def _opciones_creadas(self, d):
        """Opciones publicadas con el primo p y sus conjuntos C_i."""
        self._p = d["opciones"].get("p", self._p)
        self._linea("ADMIN", "sortea los conjuntos C_i de esta votación en Z_p y publica opciones.json (p y C_i):")
        for o in d["opciones"]["opciones"]:
            self._linea("", f"  C_{o['nombre']} = [{miles(o['rango'][0])}, {miles(o['rango'][1])}]")

    # --- Kyber: Entidad Certificadora y acuerdo de la clave AES ---------------

    def _directorio_vaciado(self, d):
        """Empieza la votación: claves nuevas para todos, emitidas por la Entidad Certificadora."""
        print()
        self._linea("KYBER", negrita(f"Claves de ESTA votación ({config.KYBER_NOMBRE}): el ADMIN, como "
                                     f"ENTIDAD CERTIFICADORA, crea el par de cada participante"))
        self._linea("", tenue(f"se vacían {d['fichero']} y datos/{d['carpeta']}/: las claves de la votación "
                              "anterior ya no sirven"))

    def _par_generado(self, d):
        """La Entidad Certificadora genera un par (el suyo o el de un participante)."""
        quien = self._nombres.get(d["entidad"], d["entidad"])
        if d["propio"]:
            texto = f"genera {negrita('SU')} par Kyber (es la única pareja que guarda):"
        else:
            texto = f"genera el par Kyber de {negrita(quien)}:"
        self._linea("ADMIN", f"🏛 {violeta(negrita('Entidad Certificadora'))} {texto}")

    def _clave_publicada(self, d):
        """La Entidad Certificadora publica la pública del par recién generado."""
        self._directorio[d["entidad"]] = d["publica"]
        propio = d["entidad"] == d.get("certificadora")
        self._linea("", f"   pública {cian(recortar(d['publica'], 40))} ({d['tam_publica']} B) "
                        f"→ la publica en {cian(d['fichero'])}")
        destino = ("se la queda en su memoria" if propio
                   else f"es de {d['entidad']}: el ADMIN no se la queda")
        self._linea("", f"   privada {rojo(recortar(d['privada'], 40))} ({d['tam_privada']} B) → {rojo(destino)}")

    def _par_entregado(self, d):
        """La Entidad Certificadora entrega el par fuera de la red."""
        self._linea("", f"   ✉ entrega el par a {negrita(d['entidad'])} por un canal seguro "
                        f"{tenue('(fuera de la red: no pasa por registro_canal.log)')}")

    def _par_guardado(self, d):
        """El participante pasa a custodiar su par."""
        quien = d["entidad"]
        self._linea(quien, f"guarda su par: la privada {rojo('solo en su memoria')} "
                           f"{tenue('(ficheros: ' + d['ruta_publica'] + ' y ' + d['ruta_privada'] + ')')}")
        if self._fase_actual == 3:
            self._linea("", tenue(f"   {config.RUTA_CLAVES_PUBLICAS.name} tiene ahora "
                                  f"{len(self._directorio)} claves públicas"))

    def _par_olvidado(self, d):
        """La Entidad Certificadora no se queda con la pareja de nadie."""
        self._linea("ADMIN", tenue(f"olvida el par de {d['entidad']}: solo conserva el suyo"))

    def _certificado_denegado(self, d):
        """La Entidad Certificadora no emite par a quien no está en el censo."""
        self._linea("ADMIN", rojo(f"✕ Entidad Certificadora: no emite par Kyber a {d['entidad']} ({d['motivo']})"))

    def _directorio_claves(self, d):
        """Contenido del fichero de claves públicas tras publicar las entidades fijas."""
        self._directorio = dict(d["directorio"])
        self._linea("KYBER", f"así queda el fichero público {cian(d['fichero'])}:")
        caja_fichero_claves(self._directorio, sangria=12, ancho_hex=34)

    def _kyber_consulta(self, d):
        """① Al abrir la conversación, el emisor busca en el fichero la pública del receptor."""
        print()
        cabecera = f" KYBER · {d['emisor']} abre conversación con {d['receptor']}: acuerdan la clave AES "
        print(" " * 12 + violeta(negrita("┌─" + cabecera + "─" * max(0, ANCHO_FICHA - 16 - len(cabecera)))))
        self._kyber_linea(f"① {negrita(d['emisor'])} abre {cian(d['fichero'])} y lee la clave pública de "
                          f"{negrita(d['receptor'])}:")
        self._kyber_linea(f"     {cian(d['fichero'])} = {{ {self._resumen_directorio(d['receptor'])} }}")
        detalle = f"({len(d['publica']) // 2} B, huella {d['huella']})"
        self._kyber_linea(f'     "{d["receptor"]}": {cian(recortar(d["publica"], 44))}  {tenue(detalle)}')

    def _kyber_cifrado(self, d):
        """②-④ Clave AES de la conversación en claro, encapsulado y cifrado de la clave."""
        self._kyber_linea(f"② genera la clave AES de la conversación, {amarillo(negrita('EN TEXTO PLANO'))}:")
        self._kyber_linea(f"     K_AES = {amarillo(negrita(d['clave_aes']))}")
        self._kyber_linea(f"③ Kyber.Encapsular(pública de {d['receptor']}) → secreto compartido s y su cifrado kem:")
        self._kyber_linea(f"     s   = {verde(d['secreto'])}")
        tam_kem = f"({config.KYBER_TAM_CIFRADO} B)"
        self._kyber_linea(f"     kem = {magenta(recortar(d['kem'], 60))} {tenue(tam_kem)}")
        self._kyber_linea(f"④ cifra K_AES con s (AES-256-GCM) → {negrita('la clave AES pasa a ir cifrada')}:")
        self._kyber_linea(f"     {amarillo(recortar(d['clave_aes'], 24))}  ══▶  K' = {magenta(d['clave_cifrada'])}")
        self._kyber_linea(f"✉ viaja por la red UNA sola vez: kem + K'   {rojo('(K_AES y s NO viajan)')}")

    def _kyber_descifrado(self, d):
        """⑤-⑥ El receptor usa su privada para recuperar s y la clave AES."""
        self._kyber_linea(f"⑤ {negrita(d['receptor'])} usa {rojo(negrita('SU CLAVE PRIVADA'))} "
                          f"{tenue('(solo en su memoria)')}:")
        self._kyber_linea(f"     privada = {rojo(recortar(d['privada'], 60))} " + tenue(f"({d['tam_privada']} B)"))
        self._kyber_linea(f"     Kyber.Desencapsular(privada, kem) → s = {verde(d['secreto'])} "
                          f"{verde('✔ el mismo secreto')}")
        self._kyber_linea(f"⑥ descifra K' con s → K_AES = {amarillo(negrita(d['clave_aes']))} "
                          f"{verde('✔ la misma clave')}")
        self._sesiones[frozenset((d["emisor"], d["receptor"]))] = d["clave_aes"]

    def _kyber_linea(self, texto):
        """Línea dentro del bloque de Kyber."""
        print(" " * 12 + violeta("│ ") + texto)

    def _resumen_directorio(self, resaltar):
        """Entradas del fichero de claves en una línea, con la buscada resaltada."""
        fijas = [n for n in self._directorio if not censo_dni(n)]
        votantes = [n for n in self._directorio if censo_dni(n)]
        partes = [amarillo(negrita(f"▶{n}◀")) if n == resaltar else n for n in fijas]
        if resaltar in votantes:
            partes.append(amarillo(negrita(f"▶{resaltar}◀")))
            otros = len(votantes) - 1
        else:
            otros = len(votantes)
        if otros:
            partes.append(tenue(f"+{otros} votante{'s' if otros > 1 else ''}"))
        return ", ".join(partes)

    def _canal_abierto(self, d):
        """Cierra el bloque de Kyber: a partir de aquí solo AES con la clave acordada."""
        print(" " * 12 + violeta("└─ ") + verde(negrita(f"conversación {d['a']} ↔ {d['b']} abierta")) +
              f": todos sus mensajes van con AES y K_AES {tenue('(huella ' + d['huella'] + ')')}, "
              f"{negrita('sin volver a usar Kyber')}")

    def _canal_cerrado(self, d):
        """Fin de la conversación: los dos olvidan la clave AES."""
        self._sesiones.pop(frozenset((d["a"], d["b"])), None)
        if self.detalle:
            self._linea("", tenue(f"✕ conversación {d['a']} ↔ {d['b']} cerrada: los dos olvidan K_AES"))

    def _mensaje_enviado(self, d):
        """Guarda el sobre hasta que el receptor lo descifre."""
        self._sobres[(d["sobre"]["emisor"], d["sobre"]["receptor"], d["sobre"]["seq"])] = d["sobre"]

    def _mensaje_recibido(self, d):
        """Mensaje de la conversación: solo AES con K_AES."""
        sobre = self._sobres.pop((d["emisor"], d["receptor"], d["seq"]), None)
        claro = sobres.serializar({"tipo": d["tipo"], "datos": d["datos"]}).decode(config.CODIFICACION)
        if sobre and d["tipo"] == config.MSG_VOTO:
            ficha = self._ficha(d["emisor"])
            ficha["sobre"] = sobre
            ficha["claro"] = claro
            ficha["clave_aes"] = self._sesiones.get(frozenset((d["emisor"], d["receptor"])))
        cifrado = recortar(sobre["cifrado"], 22) if sobre else "?"
        self._linea("", f"✉ {d['emisor']} → {d['receptor']} seq={d['seq']}  "
                        f"AES_K({amarillo(d['tipo'])}) = {magenta(cifrado)}  "
                        f"{tenue('⇒ descifrado con K_AES ' + d['huella'])} {verde('✔')}")

    def _kb_generada(self, d):
        """El SKGA genera Kb."""
        self._kb = d["kb"]
        self._linea("SKGA", f"genera Kb = {negrita(magenta(d['kb']))}")

    def _urna_creada(self, d):
        """El SKGA inicializa la urna."""
        self._alfas = d["alfas"]
        self._linea("SKGA", f"crea urna.txt: fila 1 con {len(d['alfas'])} alfas y fila 2 = E_Kb(0) "
                            f"({recortar(d['control'][0], 16)} …)")

    def _kb_recibida(self, d):
        """Una entidad recibe Kb."""
        self._linea(d["entidad"], verde(f"recibe Kb (huella {d['huella']})"))

    def _kb_olvidada(self, d):
        """Una entidad borra Kb."""
        if self.detalle:
            self._linea(d["entidad"], tenue("olvida Kb"))

    def _turno_votante(self, d):
        """Empieza el turno de un votante."""
        self._nombres[d["dni"]] = d["nombre"]
        print()
        self._linea("VOTANTE", negrita(f"{d['nombre']} ({d['dni']})"))

    def _censo_consultado(self, d):
        """Resultado de la consulta al censo."""
        if self.detalle:
            estado = "ya votó" if d["ya_voto"] else "puede votar" if d["en_censo"] else "no está"
            self._linea("RECOGIDA", f"consulta el censo: {estado}")

    def _columna_asignada(self, d):
        """Columna secreta h del votante (se muestra en su ficha)."""
        self._ficha(d["dni"])["h"] = d["h"]

    def _polinomio_generado(self, d):
        """Polinomio aleatorio del votante."""
        self._ficha(d["dni"])["coeficientes"] = d["coeficientes"]
        if self.detalle:
            self._linea("RECOGIDA", f"genera p(x) de grado {len(d['coeficientes']) - 1}: "
                                    f"{recortar(d['coeficientes'][0], 12)} + "
                                    f"{recortar(d['coeficientes'][1], 12)}·x + …")

    def _polinomio_resuelto(self, d):
        """El votante evalúa p(alfa_h)."""
        self._ficha(d["dni"]).update(alfa_h=d["alfa_h"], p_alfa_h=d["p_alfa_h"])
        if self.detalle:
            self._linea("VOTANTE", f"resuelve p(α_{d['h'] + 1}) = {recortar(d['p_alfa_h'], 22)}")

    def _error_elegido(self, d):
        """Opción y error c del votante."""
        self._ficha(d["dni"]).update(opcion=d["opcion"], c=d["c"], rango=d["rango"])
        nombre = config.NOMBRE_OPCION[d["opcion"]]
        texto = {config.OPCION_SI: f"dentro de C_{nombre}", config.OPCION_NO: f"dentro de C_{nombre}",
                 config.OPCION_ABSTENCION: "abstención"}.get(d["opcion"], "fuera de todo C_i")
        self._linea("VOTANTE", f"elige {config.NOMBRE_OPCION[d['opcion']]}: error c = {miles(d['c']) if d['c'] < 10**7 else recortar(d['c'], 18)} ({texto})")

    def _voto_calculado(self, d):
        """Valor que envía el votante."""
        self._ficha(d["dni"])["valor"] = d["valor"]
        if self.detalle:
            self._linea("VOTANTE", f"envía p(α_h) + c = {recortar(d['valor'], 22)}")

    def _voto_registrado(self, d):
        """La recogida guarda el voto."""
        self._linea("RECOGIDA", verde(f"guarda la fila {d['indice'] + 3} y vuelve a cifrar la fila 2 "
                                      f"({recortar(d['control'][0], 16)} …)"))
        self._imprimir_ficha(d["dni"], d)

    # --- Transparencia criptográfica: una ficha completa por voto -------------

    def _ficha(self, dni):
        """Datos del voto de ``dni`` que se van juntando hasta imprimir su ficha."""
        return self._fichas.setdefault(dni, {})

    def _imprimir_ficha(self, dni, registrado):
        """Polinomio, puntos evaluados y cifrado AES de un voto ya registrado."""
        f = self._fichas.pop(dni, {})
        if "coeficientes" not in f or "h" not in f:
            return
        self._votos += 1
        nombre = self._nombres.get(dni, "")
        print()
        print(magenta(negrita(f"=== VOTO #{self._votos} · {nombre} ({dni}) ".ljust(ANCHO_FICHA, "="))))
        self._ficha_polinomio(f)
        self._ficha_puntos(f, registrado)
        self._ficha_aes(f, registrado)
        print(magenta("=" * ANCHO_FICHA))

    def _ficha_polinomio(self, f):
        """Bloque 1: expresión, grado, término independiente y coeficientes."""
        coeficientes, h = f["coeficientes"], f["h"]
        grado = len(coeficientes) - 1
        terminos = ["a0", "a1·x"] + [f"a{k}·x{str(k).translate(_SUPERINDICES)}" for k in range(2, grado + 1)]
        expresion = " + ".join(terminos if grado <= 3 else terminos[:3] + ["…", terminos[-1]])
        seccion("1. POLINOMIO DEL VOTO")
        campo("expresión", f"P(x) = {expresion}  (mod p)")
        if self._p is not None:
            campo("módulo p", f"{self._p}  (primo aleatorio de {self._p.bit_length()} bits, nuevo en cada votación)")
        campo("grado", grado)
        campo("término independiente", f"a0 = {coeficientes[0]}")
        for k, a in enumerate(coeficientes):
            campo(f"  a{k}", a, tenue if k else str)
        campo("secreto del voto", f"el error c, sumado solo en la columna secreta h = {h + 1}", amarillo)

    def _ficha_puntos(self, f, registrado):
        """Bloque 2: (α_m, P(α_m)) en cada columna y lo que se guarda en la urna."""
        h, fila = f["h"], registrado["fila"]
        seccion("2. PUNTOS EVALUADOS (α_m, P(α_m)) · una columna de la urna por punto")
        print(negrita(f"      {'m':>3}     {'α_m':<40} P(α_m)"))
        for m, en_urna in enumerate(fila):
            alfa = self._alfas[m] if self._alfas else (f.get("alfa_h", "?") if m == h else "?")
            p_alfa = f.get("p_alfa_h", "?") if m == h else en_urna
            marca = amarillo("◀ h") if m == h else "   "
            print(f"      {m + 1:>3} {marca} {str(alfa):<40} {p_alfa}")
            if m == h:
                print(amarillo(f"            └─ en la urna se guarda P(α_{m + 1}) + c = {en_urna}"))
        print(tenue("      El resto de columnas se guardan tal cual: sin conocer P no se distingue la h."))

    def _ficha_aes(self, f, registrado):
        """Bloque 3: voto en claro, sobre AES-GCM enviado y lo cifrado con Kb."""
        seccion("3. CIFRADO AES-256-GCM")
        print(negrita("    Voto en claro"))
        rango = f.get("rango")
        texto_rango = f"C = [{miles(rango[0])}, {miles(rango[1])}]" if rango else "fuera de todo C_i"
        campo("opción", config.NOMBRE_OPCION.get(f.get("opcion"), "?"))
        c = f.get("c", 0)
        campo("error c", f"{miles(c) if c < 10**7 else c}  ({texto_rango})")
        campo("P(α_h) + c  (mod p)", f.get("valor"))
        campo("mensaje en claro", f.get("claro", "?"), amarillo)

        sobre = f.get("sobre")
        if sobre:
            nonce, texto, etiqueta = partes_gcm(sobre["cifrado"])
            aad = sobres.cabecera(sobre["emisor"], sobre["receptor"], sobre["seq"]).decode(config.CODIFICACION)
            print(negrita(f"    Voto cifrado en tránsito  ({sobre['emisor']} → {sobre['receptor']}, seq={sobre['seq']})"))
            campo("clave AES (Kyber)", f.get("clave_aes") or "?", amarillo)
            campo("nonce / IV (hex)", nonce, magenta)
            campo("AAD (cabecera)", aad)
            campo("texto cifrado (hex)", texto, magenta)
            campo("etiqueta GCM (hex)", etiqueta, magenta)
            campo("sobre tal como viaja", sobre["cifrado"], magenta)

        print(negrita("    Lo que se almacena cifrado con Kb"))
        campo("Kb (hex)", self._kb or "(no visto en esta sesión)", magenta)
        nonce, texto, etiqueta = partes_gcm(registrado["marca"])
        campo("marca censo E_Kb(h)", registrado["marca"], magenta)
        campo("  nonce / IV (hex)", nonce, tenue)
        campo("  etiqueta GCM (hex)", etiqueta, tenue)
        for m, celda in enumerate(registrado["control"]):
            campo(f"fila 2 · columna {m + 1}", celda, magenta)
        print(tenue("      La fila del voto va en claro en la urna: su secreto lo da el polinomio, no el cifrado."))

    def _rechazo(self, d):
        """La recogida rechaza una petición."""
        self._linea("RECOGIDA", rojo(f"rechaza: {d['motivo']}"))

    def _fila_verificada(self, d):
        """El votante comprueba su fila."""
        self._linea("VOTANTE", verde("verifica su fila en la urna ✔") if d["correcta"]
                    else rojo("¡su fila NO coincide! ✘"))

    def _reinicio(self, d):
        """La recogida se reinicia."""
        self._linea("RECOGIDA", amarillo(f"reinicio ({d['motivo']}); columnas ocupadas: {d['usadas']}"))

    def _votacion_terminada(self, d):
        """Se termina la votación antes de que vote todo el censo."""
        print()
        self._linea("ADMIN", amarillo(f"termina la votación: {d['sin_votar']} sin votar "
                                      "(sus columnas saldrán como abstención)"))

    def _urna_cerrada(self, d):
        """Cierre de la urna."""
        self._linea("RECOGIDA", negrita("cierra la urna y entrega Kb al recuento"))

    def _control_descifrado(self, d):
        """Fila 2 descifrada."""
        self._linea("RECUENTO", "descifra la fila 2: " + ", ".join(recortar(v, 10) for v in d["valores"][:3]) + " …")

    def _columnas_sumadas(self, d):
        """Suma de cada columna."""
        self._linea("RECUENTO", "suma cada columna de votos: " + ", ".join(recortar(v, 10) for v in d["sumas"][:3]) + " …")

    def _diferencias(self, d):
        """Diferencias por columna (errores c)."""
        self._linea("RECUENTO", "diferencias (= error c de cada columna): " +
                    ", ".join(miles(v) if v < 10**7 else recortar(v, 10) for v in d["diferencias"]))


def narrar(detalle=True):
    """Gestor de contexto que imprime los eventos mientras dura el bloque."""
    return eventos.Escucha(Narrador(detalle))
