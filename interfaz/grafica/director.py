"""Convierte cada evento de la lógica en una secuencia animada, una tras otra.

Cada guion es un generador que cede segundos de espera o una función que
indica cuándo puede continuar (por ejemplo, cuando el usuario ha votado).
"""

from collections import deque

import config
from interfaz.grafica import estilo as e
from interfaz.grafica.escena import Burbuja, Rotulo, Viajero, Volador, corto

EVENTOS_KYBER = {
    "directorio_vaciado", "par_generado", "clave_publicada", "par_entregado", "par_guardado", "par_olvidado",
    "certificado_denegado", "directorio_claves", "kyber_consulta", "kyber_cifrado",
    "mensaje_enviado", "kyber_descifrado", "mensaje_recibido", "canal_abierto", "canal_cerrado",
}

TIPO_CORTO = {
    config.MSG_PETICION_PAPELETA: "PETICIÓN DE PAPELETA",
    config.MSG_CLAVE_KB: "CLAVE Kb",
}


def resumen_mensaje(tipo, datos):
    """Líneas que ve el receptor tras descifrar un mensaje."""
    if tipo == config.MSG_CLAVE_KB:
        return [f"kb = {datos['kb'][:10]}…{datos['kb'][-6:]}"]
    if tipo == config.MSG_PAPELETA:
        return [f"p(x): {len(datos['coeficientes'])} coeficientes", f"10 alfas · h = {datos['h'] + 1}"]
    if tipo == config.MSG_VOTO:
        return [f"valor = {corto(datos['valor'], 18)}"]
    if tipo == config.MSG_CONFIRMACION:
        return [f"fila {datos['fila'] + 3} guardada"]
    if tipo == config.MSG_PETICION_PAPELETA:
        return [f"dni = {datos['dni']}"]
    if "motivo" in datos:
        return [datos["motivo"]]
    return []


class Director:
    """Reproduce en orden los eventos de la votación con animaciones."""

    def __init__(self, escena, app):
        """Director sobre una escena; ``app`` abre la papeleta y el final."""
        self.escena = escena
        self.app = app
        self.pendientes = deque()
        self.guion = None
        self.espera = 0.0
        self.condicion = None
        self.votos_vistos = 0
        self.conjuntos = {}
        self.p = None
        self.kyber_detallado = True
        self.nombres = {}

    @property
    def kyber(self):
        """Panel protagonista: fichero de claves públicas y proceso Kyber."""
        return self.escena.paneles["kyber"]

    def _k(self, segundos):
        """Duración de un paso de Kyber según el modo (detallado o rápido)."""
        return segundos if self.kyber_detallado else segundos * 0.3

    @property
    def ocupado(self):
        """True mientras queda algo por reproducir."""
        return bool(self.guion or self.pendientes or self.espera > 0 or self.condicion)

    def recibir(self, evento, datos):
        """Encola un evento de la lógica."""
        self.pendientes.append((evento, datos))

    def update(self, dt):
        """Avanza el guion actual y empieza los siguientes."""
        self.espera -= dt
        for _ in range(200):
            if self.espera > 0:
                return
            if self.condicion:
                if not self.condicion():
                    return
                self.condicion = None
            if self.guion is None:
                if not self.pendientes:
                    self.espera = max(self.espera, 0)
                    return
                evento, datos = self.pendientes.popleft()
                if evento not in EVENTOS_KYBER:
                    self.kyber.ocultar()
                metodo = getattr(self, f"_{evento}", None)
                if metodo is None:
                    continue
                self.guion = metodo(datos)
                if self.guion is None:
                    continue
            try:
                paso = next(self.guion)
            except StopIteration:
                self.guion = None
                continue
            if callable(paso):
                self.condicion = paso
            else:
                self.espera += paso

    def _est(self, entidad):
        """Estación de una entidad."""
        return self.escena.estacion(entidad)

    def _fase(self, d):
        """Rótulo de fase y recolocación de paneles."""
        self.escena.poner_fase(d["numero"])
        self.escena.anadir(Rotulo(d["numero"], d["titulo"]), encima=True)
        textos = {
            1: "El Administrador inicia la votación: carga la lista de votantes y crea el censo.",
            2: "Claves Kyber nuevas para esta votación; después el SKGA genera Kb y la entrega a la recogida.",
            3: "Cada votante pide su papeleta a la recogida, la rellena y la deposita cifrada.",
            4: "Se cierra la urna, Kb pasa al recuento y se descifra la fila 2 para el escrutinio.",
        }
        self.escena.narrar(textos[d["numero"]])
        yield 2.0

    def _lista_cargada(self, d):
        """El administrador empieza a leer la lista."""
        self._est("ADMIN").pulsar(1.5)
        self.escena.narrar(f"El Administrador lee la lista de votantes ({d['total']} personas).")
        yield 0.5

    def _votante_leido(self, d):
        """Una persona vuela del administrador a la lista."""
        lista = self.escena.paneles["lista"]
        admin = self._est("ADMIN")
        admin.pulsar(0.5)
        self.escena.anadir(Volador(d["dni"], admin.rect.midbottom, lista.posicion_fila(d["indice"]), 0.45, e.AMARILLO))
        yield 0.22
        lista.anadir(d)
        yield 0.06

    def _censo_inscrito(self, d):
        """Una persona pasa de la lista al censo."""
        if d["indice"] == 0:
            yield 0.3
            self.escena.narrar("…y la copia en el censo (censo.txt). La marca «-» indica que aún no ha votado.")
        lista, censo = self.escena.paneles["lista"], self.escena.paneles["censo"]
        self.escena.anadir(Volador(d["dni"], lista.posicion_fila(d["indice"]), censo.posicion_fila(d["indice"]),
                                   0.4, e.CIAN))
        yield 0.2
        censo.anadir(d)
        yield 0.06

    def _primo_generado(self, d):
        """El administrador genera el primo p aleatorio de esta votación."""
        self._est("ADMIN").pulsar(1.5)
        self.p = d["p"]
        self.escena.anadir(Burbuja(self._est("ADMIN"), [
            (f"primo p aleatorio ({d['bits']} bits)", e.AMARILLO, False),
            (f"p = {e.recortar(d['p'], 22)}", e.AMARILLO, True),
        ], 2.0, e.AMARILLO))
        self.escena.narrar(f"El Administrador genera al azar el primo p de esta votación ({d['bits']} bits). "
                           "Cada vez que se inicializa el sistema sale un p distinto.")
        yield 2.0

    def _opciones_creadas(self, d):
        """Burbuja con el primo p y los conjuntos C_i publicados."""
        self._est("ADMIN").pulsar(1.5)
        self.p = d["opciones"].get("p", self.p)
        self.conjuntos = {o["codigo"]: tuple(o["rango"]) for o in d["opciones"]["opciones"]}
        lineas = [("opciones.json publicado (p y C_i sorteados)", e.TEXTO, False),
                  (f"p = {e.recortar(self.p, 22)}", e.AMARILLO, True)]
        for o in d["opciones"]["opciones"]:
            lineas.append((f"{o['nombre']}: C = [{e.recortar(o['rango'][0], 12)}, {e.recortar(o['rango'][1], 12)}]",
                           e.CIAN, True))
        lineas.append(("Abstención: c = 0", e.GRIS, True))
        self.escena.anadir(Burbuja(self._est("ADMIN"), lineas, 2.2, e.AMARILLO))
        self.escena.narrar("Sortea y publica los conjuntos C de esta votación: cambian en cada votación.")
        yield 2.0

    # --- Kyber: protagonista de la Actividad 4 ---------------------------------

    def _directorio_vaciado(self, d):
        """Votación nueva: claves nuevas para todos."""
        self.kyber.vaciar()
        self.kyber.modo_directorio()
        self.escena.narrar("KYBER: en cada votación el Administrador, como ENTIDAD CERTIFICADORA, crea un par de "
                           "claves NUEVO para cada participante. Las de la votación anterior ya no sirven.")
        yield self._k(2.4)

    def _par_generado(self, d):
        """La Entidad Certificadora genera un par (el suyo o el de un participante)."""
        self.kyber.modo_directorio()
        admin = self._est("ADMIN")
        admin.pulsar(1.2)
        quien = self.nombres.get(d["entidad"], d["entidad"])
        propio = d["propio"]
        self.escena.anadir(Burbuja(admin, [
            ("Entidad Certificadora", e.VIOLETA, False),
            ("genera SU par Kyber" if propio else f"genera el par de {quien}", e.TEXTO, True),
            (f"privada {d['privada'][:10]}…: " + ("se la queda" if propio else "no se la queda"), e.ROJO, True),
        ], self._k(2.0) + 0.4, e.VIOLETA))
        if propio:
            self.escena.narrar("El Administrador es la Entidad Certificadora: primero genera su propio par Kyber, "
                               "el único que guarda.")
        else:
            self.escena.narrar(f"La Entidad Certificadora (Administrador) crea el par Kyber de {quien}: "
                               f"pública de {d['tam_publica']} B y privada de {d['tam_privada']} B.")
        yield self._k(0.8)

    def _clave_publicada(self, d):
        """La Entidad Certificadora publica la pública: vuela del ADMIN al fichero."""
        self.kyber.modo_directorio()
        admin = self._est("ADMIN")
        destino = self.kyber.posicion_fila(d["entidad"])
        vuelo = self._k(0.7)
        self.escena.anadir(Volador(f"pública de {d['entidad']}", admin.rect.midbottom, destino, vuelo, e.CIAN),
                           encima=True)
        yield vuelo
        self.kyber.publicar(d["entidad"], d["publica"], d["privada"], d["huella"])
        self.escena.particulas.emitir(*destino, e.CIAN, 16, 120)
        yield self._k(0.5)

    def _par_entregado(self, d):
        """El par viaja del ADMIN al participante por un canal seguro fuera de la red."""
        admin, est = self._est("ADMIN"), self._est(d["entidad"])
        quien = self.nombres.get(d["entidad"], d["entidad"])
        self.escena.narrar(f"La Entidad Certificadora entrega el par a {quien} por un canal seguro, fuera de la red.")
        vuelo = self._k(0.8)
        self.escena.anadir(Volador(f"par Kyber de {d['entidad']}", admin.rect.center, est.rect.center, vuelo,
                                   e.VIOLETA), encima=True)
        yield vuelo
        est.pulsar(1.0)

    def _par_guardado(self, d):
        """El participante custodia su par: privada en memoria y sus ficheros .txt."""
        if d["entidad"] == d["certificadora"]:
            yield self._k(0.3)
            return
        est = self._est(d["entidad"])
        self.escena.anadir(Burbuja(est, [
            ("guarda su par Kyber", e.VIOLETA, False),
            ("privada: solo en su memoria", e.ROJO, True),
            (f"ficheros {d['entidad']}.txt", e.TENUE, True),
        ], self._k(1.6) + 0.3, e.VIOLETA))
        yield self._k(0.9)

    def _par_olvidado(self, d):
        """La Entidad Certificadora no guarda la pareja de nadie."""
        self.escena.anadir(Burbuja(self._est("ADMIN"), [
            (f"olvida el par de {d['entidad']}", e.GRIS, False),
        ], self._k(1.0) + 0.2, e.GRIS))
        yield self._k(0.5)

    def _certificado_denegado(self, d):
        """No se emite par a quien no está en el censo."""
        self._est("ADMIN").pulsar(1.0)
        self.escena.anadir(Burbuja(self._est("ADMIN"), [
            ("Entidad Certificadora", e.VIOLETA, False),
            (f"no emite par a {d['entidad']}", e.ROJO, True),
            (d["motivo"], e.ROJO, True),
        ], 2.0, e.ROJO))
        self.escena.narrar(f"La Entidad Certificadora no emite par Kyber a {d['entidad']}: {d['motivo']}.")
        yield 1.4

    def _directorio_claves(self, d):
        """Ya están las claves de las entidades fijas."""
        self.kyber.modo_directorio()
        self.escena.narrar(f"Claves de esta votación: las públicas las publica la Entidad Certificadora en "
                           f"{d['fichero']} (lo lee cualquiera); cada privada la guarda solo su dueño. "
                           "C para volver a verlas.")
        yield self._k(3.2)

    def _kyber_consulta(self, d):
        """① Al abrir una conversación, el que la abre busca la pública del otro."""
        self.kyber.empezar_acuerdo(d)
        self._est(d["emisor"]).pulsar(1.0)
        self.escena.narrar(f"{d['emisor']} quiere hablar con {d['receptor']}. Primero acuerdan una clave AES con Kyber. "
                           f"① Busca en {d['fichero']} la clave PÚBLICA de {d['receptor']}.")
        yield self._k(1.4)
        vuelo = self._k(0.8)
        self.escena.anadir(Volador(f"pk {d['receptor']}", self.kyber.posicion_fila(d["receptor"]),
                                   self.kyber.posicion_paso(1), vuelo, e.AMARILLO), encima=True)
        yield vuelo
        self.kyber.paso(1)
        yield self._k(0.8)

    def _kyber_cifrado(self, d):
        """②-④ Clave AES en claro, encapsulado y cifrado de la clave; viajan kem y K'."""
        self.kyber.anotar(clave_aes=d["clave_aes"], secreto=d["secreto"], kem=d["kem"],
                          clave_cifrada=d["clave_cifrada"])
        self.kyber.paso(2)
        self.escena.narrar("② Genera la clave AES que usará toda la conversación. Está en TEXTO PLANO: así no puede viajar.")
        yield self._k(1.6)
        self.kyber.paso(3)
        self.escena.narrar(f"③ Kyber.Encapsular con la pública de {d['receptor']}: sale un secreto s y su cifrado kem. "
                           f"Solo {d['receptor']} podrá sacar s del kem.")
        yield self._k(1.9)
        self.kyber.paso(4)
        self.escena.narrar("④ Cifra la clave AES con s: la clave en texto plano se convierte en la clave cifrada K'.")
        yield self._k(2.2)
        a, b = self._est(d["emisor"]), self._est(d["receptor"])
        dur = self._k(1.0) + 0.3
        self.escena.anadir(Viajero(a, b, dur, "kem + K'", e.VIOLETA, False, "", self.escena.particulas))
        self.escena.anadir(Volador("✉ kem + K'", self.kyber.posicion_paso(4), self.kyber.posicion_paso(5),
                                   dur, e.MAGENTA), encima=True)
        self.escena.al_cable(f"⇄ {d['emisor']} → {d['receptor']}  KYBER  kem={e.recortar(d['kem'], 16)}  "
                             f"K'={e.recortar(d['clave_cifrada'], 16)}   (la clave AES y s no viajan)", e.VIOLETA)
        self.escena.narrar("✉ Por la red viajan UNA sola vez kem y K'. Ni la clave AES ni s viajan.")
        yield dur
        self.kyber.paso(5)
        yield self._k(0.8)

    def _kyber_descifrado(self, d):
        """⑥-⑧ El que acepta usa su privada para recuperar s y la clave AES."""
        self.kyber.anotar(privada=d["privada"], huella_privada=d["huella_privada"], tam_privada=d["tam_privada"])
        self.kyber.paso(6)
        self._est(d["receptor"]).pulsar(1.0)
        self.escena.narrar(f"⑥ {d['receptor']} usa SU clave PRIVADA, que nunca ha salido de su memoria.")
        yield self._k(1.6)
        self.kyber.paso(7)
        self.escena.narrar("⑦ Kyber.Desencapsular(privada, kem): recupera el mismo secreto s que calculó el otro.")
        yield self._k(1.7)
        self.kyber.paso(8)
        self.escena.narrar("⑧ Descifra K' con s: ya tiene la clave AES en texto plano, la misma que generó el otro.")
        yield self._k(2.2)

    def _canal_abierto(self, d):
        """La conversación queda abierta: a partir de aquí solo AES."""
        self.escena.abrir_enlace(d["a"], d["b"], d["huella"])
        if self.kyber.msg is not None:
            self.kyber.anotar(huella_sesion=d["huella"])
            self.kyber.paso(9)
            self.kyber.colocar()
        self.escena.narrar(f"Conversación {d['a']} ↔ {d['b']} abierta: todos sus mensajes irán cifrados con AES y esa "
                           "clave. Kyber no se vuelve a usar en esta conversación.")
        yield self._k(2.0)

    def _canal_cerrado(self, d):
        """El enlace se desvanece: los dos olvidan la clave AES."""
        self.escena.cerrar_enlace(d["a"], d["b"])
        yield 0.05

    def _mensaje_enviado(self, d):
        """Sobre cifrado con la clave AES de la conversación volando entre estaciones."""
        sobre = d["sobre"]
        a, b = self._est(sobre["emisor"]), self._est(sobre["receptor"])
        a.pulsar(0.6)
        dur = 0.8
        viajero = Viajero(a, b, dur, f"seq={sobre['seq']}", e.MAGENTA, True,
                          e.recortar(sobre["cifrado"], 14), self.escena.particulas)
        viajero.al_llegar = lambda: (b.pulsar(0.6), self.escena.particulas.emitir(*b.salida, e.MAGENTA, 14, 140))
        self.escena.anadir(viajero)
        self.escena.al_cable(f"✉ {sobre['emisor']} → {sobre['receptor']}  seq={sobre['seq']}  "
                             f"AES con K_AES {d['huella']}: {e.recortar(sobre['cifrado'], 40)}")
        if self.kyber.es_conversacion(sobre["emisor"], sobre["receptor"]):
            self.kyber.mensaje_enviado(sobre["emisor"], sobre["receptor"], sobre["seq"])
            self.escena.narrar(f"✉ {sobre['emisor']} envía un mensaje cifrado SOLO con AES y la clave de la "
                               "conversación (sin Kyber).")
        yield dur

    def _mensaje_recibido(self, d):
        """El receptor lo descifra con la clave AES de la conversación."""
        lineas = [(f"descifra con K_AES: {TIPO_CORTO.get(d['tipo'], d['tipo'])}", e.VERDE, False)]
        lineas += [(l, e.TEXTO, True) for l in resumen_mensaje(d["tipo"], d["datos"])]
        importante = d["tipo"] in (config.MSG_CLAVE_KB, config.MSG_PAPELETA, config.MSG_RECHAZO)
        self.escena.anadir(Burbuja(self._est(d["receptor"]), lineas, 1.5 if importante else 1.0, e.VERDE))
        if self.kyber.es_conversacion(d["emisor"], d["receptor"]):
            self.kyber.mensaje_recibido(d["emisor"], d["receptor"], d["seq"], d["tipo"])
        yield 0.9 if importante else 0.6

    def _kb_generada(self, d):
        """Generación de Kb byte a byte en el SKGA."""
        skga = self._est("SKGA")
        skga.pulsar(2.0)
        self.escena.paneles["kb"].generar(d["kb"], d["huella"], 1.8)
        self.escena.narrar("El SKGA genera Kb: 32 bytes aleatorios, la clave AES-256 que protegerá la urna.")
        yield 1.9
        skga.kb.ir(1, 0.4)
        skga.huella = d["huella"]
        self.escena.particulas.emitir(skga.rect.right - 20, skga.rect.y + 22, e.AMARILLO, 30, 160)
        yield 0.6

    def _urna_creada(self, d):
        """Fila 1 y fila 2 cifrada apareciendo en la urna."""
        urna = self.escena.paneles["urna"]
        self._est("SKGA").pulsar(2.5)
        self.escena.narrar("Escribe la fila 1 de la urna: diez valores α distintos de Z_p, públicos.")
        urna.poner_alfas(d["alfas"], 1.0)
        yield 1.5
        self.escena.narrar("Y la fila 2: cada celda es E_Kb(0), cifrada con AES-GCM y un nonce distinto.")
        urna.poner_control(d["control"], 1.2)
        yield 2.0

    def _kb_recibida(self, d):
        """La llave aparece en la entidad que recibe Kb."""
        est = self._est(d["entidad"])
        est.kb.ir(1, 0.4)
        est.huella = d["huella"]
        self.escena.particulas.emitir(est.rect.right - 20, est.rect.y + 22, e.AMARILLO, 30, 160)
        if d["entidad"] == config.ENTIDAD_RECOGIDA:
            est.subtitulo = "urna abierta"
            self.escena.paneles["kb"].anotar_destino("✔ Kb entregada a la recogida por canal cifrado")
            self.escena.narrar("La recogida ya tiene Kb: la urna queda abierta y empieza la votación.")
            yield 1.2
        else:
            est.subtitulo = "tiene Kb"
            self.escena.paneles["escrutinio"].completar(2)
            self.escena.narrar("El recuento recibe Kb por un canal cifrado. Solo él puede abrir la urna.")
            yield 1.0

    def _kb_olvidada(self, d):
        """La llave se desvanece."""
        est = self._est(d["entidad"])
        if est.kb.v > 0.5:
            self.escena.particulas.emitir(est.rect.right - 20, est.rect.y + 22, e.TENUE, 20, 90)
        est.kb.ir(0, 0.5)
        if d["entidad"] == config.ENTIDAD_SKGA:
            self.escena.paneles["kb"].olvidar()
            self.escena.narrar("El SKGA olvida Kb en cuanto la entrega.")
            yield 1.0
        else:
            yield 0.3

    def _turno_votante(self, d):
        """Entra el siguiente votante."""
        self.nombres[d["dni"]] = d["nombre"]
        votante = self._est("VOTANTE")
        votante.poner_persona(d["dni"], d["nombre"])
        votante.pulsar(1.0)
        panel = self.escena.paneles["votante"]
        panel.reiniciar(d["dni"], d["nombre"])
        self.escena.paneles["censo"].resaltar(d["dni"], e.NARANJA, 2.0)
        self.escena.narrar(f"Turno de {d['nombre']} ({d['dni']}).")
        yield 0.7

    def _censo_consultado(self, d):
        """La recogida revisa el censo."""
        self._est("RECOGIDA").pulsar(0.8)
        ok = d["en_censo"] and not d["ya_voto"]
        self.escena.paneles["censo"].resaltar(d["dni"], e.VERDE if ok else e.ROJO, 1.2)
        self.escena.narrar("La recogida comprueba en el censo que el DNI existe y que todavía no ha votado.")
        yield 0.7

    def _columna_asignada(self, d):
        """Se ilumina la columna h."""
        self.escena.paneles["urna"].resaltar_columna(d["h"])
        self.escena.paneles["votante"].columna = d["h"]
        self.escena.narrar(f"Asigna al votante una columna libre al azar (h = {d['h'] + 1}). "
                           "Solo la conocen el votante y la recogida.")
        yield 1.0

    def _polinomio_generado(self, d):
        """Coeficientes del polinomio en el panel del votante."""
        self.escena.paneles["votante"].poner_polinomio(d["coeficientes"])
        self.escena.narrar(f"Genera un polinomio aleatorio p(x) de grado {len(d['coeficientes']) - 1} "
                           "y se lo envía cifrado junto con los α de la fila 1.")
        yield 0.9

    def _polinomio_resuelto(self, d):
        """Cálculo de p(alfa_h)."""
        self._est("VOTANTE").pulsar(1.0)
        self.escena.paneles["votante"].poner_p(d["p_alfa_h"])
        self.escena.narrar(f"El votante resuelve su polinomio en su columna: p(α_{d['h'] + 1}).")
        yield 1.1

    def _pedir_eleccion(self, d):
        """Abre la papeleta y espera a que el usuario vote."""
        self.escena.narrar("Rellena la papeleta: marca tu opción.")
        papeleta = self.app.abrir_papeleta(d)
        yield lambda: papeleta.terminada

    def _error_elegido(self, d):
        """Error c sobre la recta de conjuntos C_i."""
        panel = self.escena.paneles["votante"]
        panel.poner_c(d["opcion"], d["c"], d["rango"], self.conjuntos, self.p)
        nombre = config.NOMBRE_OPCION[d["opcion"]]
        if d["rango"] and d["opcion"] != config.OPCION_ABSTENCION:
            texto = f"[{e.recortar(d['rango'][0], 12)}, {e.recortar(d['rango'][1], 12)}]"
            self.escena.narrar(f"Opción «{nombre}»: el error c se toma al azar de su conjunto C = {texto}.")
        elif d["opcion"] == config.OPCION_ABSTENCION:
            self.escena.narrar("Abstención: el error es c = 0.")
        else:
            self.escena.narrar("Voto nulo: el error c queda fuera de todos los conjuntos C.")
        yield 1.4

    def _voto_calculado(self, d):
        """Valor p(alfa_h) + c que se envía."""
        self.escena.paneles["votante"].valor = d["valor"]
        self.escena.narrar("Calcula p(α_h) + c (mod p) y lo envía cifrado. Nadie más puede separar c de p(α_h).")
        yield 0.9

    def _voto_registrado(self, d):
        """Fila nueva, fila 2 recifrada y marca en el censo."""
        urna, censo = self.escena.paneles["urna"], self.escena.paneles["censo"]
        recogida = self._est("RECOGIDA")
        recogida.pulsar(2.0)
        self.escena.narrar("La recogida añade la fila del votante: p(α_m) en cada columna y su valor en la h.")
        urna.anadir_voto(d["fila"])
        yield 0.9
        self.escena.narrar("Suma p(α_m) a la fila 2 y la vuelve a cifrar con Kb: sigue siendo ilegible para todos.")
        urna.recifrar(d["control"])
        censo.marcar(d["dni"], d["marca"])
        yield 1.5
        urna.quitar_resalte()
        self.votos_vistos += 1

    def _rechazo(self, d):
        """Sello de rechazo sobre el votante."""
        votante = self._est("VOTANTE")
        votante.sellar("RECHAZADO", e.ROJO)
        votante.sacudida = 1.0
        votante.marca = [False, 1.6]
        self.escena.paneles["votante"].estado = (f"✘ {d['motivo']}", e.ROJO)
        self.escena.narrar(f"La recogida rechaza la petición: {d['motivo']}.")
        yield 1.6

    def _fila_verificada(self, d):
        """Tic o cruz de la verificación."""
        votante = self._est("VOTANTE")
        votante.marca = [d["correcta"], 1.4]
        self.escena.paneles["votante"].estado = (
            ("✔ Su fila está en la urna pública", e.VERDE) if d["correcta"] else ("✘ Su fila no coincide", e.ROJO))
        self.escena.narrar("Con su comprobante, el votante localiza y verifica su fila en la urna pública.")
        yield 1.0

    def _reinicio(self, d):
        """Aviso de reinicio de la recogida."""
        self.escena.anadir(Burbuja(self._est("RECOGIDA"), [(f"reinicio: {d['motivo']}", e.AMARILLO, False)], 1.6))
        yield 1.2

    def _votacion_terminada(self, d):
        """Aviso de que la votación se termina antes de que vote todo el censo."""
        self.escena.anadir(Burbuja(self._est("ADMIN"), [("¡fin de la votación!", e.AMARILLO, False)], 2.0, e.AMARILLO))
        self.escena.narrar(f"Se termina la votación antes de tiempo: {d['sin_votar']} sin votar. "
                           "Sus columnas quedan vacías y saldrán como abstención.")
        yield 2.0

    def _urna_cerrada(self, d):
        """La urna se cierra con candado."""
        recogida = self._est("RECOGIDA")
        recogida.cerrada = True
        recogida.subtitulo = "urna cerrada"
        recogida.sellar("URNA CERRADA", e.MAGENTA, 2.0)
        self.escena.paneles["escrutinio"].completar(1)
        self.escena.narrar("Fin de la votación: la recogida cierra la urna y entrega Kb al recuento.")
        yield 1.6

    def _control_descifrado(self, d):
        """Se abren los candados de la fila 2."""
        self._est("RECUENTO").pulsar(3.0)
        urna = self.escena.paneles["urna"]
        self.escena.narrar("El recuento abre la urna: descifra cada celda de la fila 2 con Kb.")
        for m, valor in enumerate(d["valores"]):
            urna.descifrar(m, valor)
            self.escena.particulas.emitir(urna.rect.x + 100 + m * 60, urna.rect.y + 90, e.VERDE, 8, 70)
            yield 0.2
        self.escena.paneles["escrutinio"].completar(3)
        yield 0.8

    def _columnas_sumadas(self, d):
        """Fila con la suma de cada columna."""
        self.escena.paneles["urna"].poner_extra("Σ votos", d["sumas"], e.CIAN)
        self.escena.paneles["escrutinio"].completar(4)
        self.escena.narrar("Suma, columna a columna, todas las filas de voto.")
        yield 1.2

    def _diferencias(self, d):
        """Fila con el error c de cada columna."""
        self.escena.paneles["urna"].poner_extra("Σ − fila 2", d["diferencias"], e.AMARILLO, pequeno=True)
        self.escena.paneles["escrutinio"].poner_conjuntos(self.conjuntos)
        self.escena.paneles["escrutinio"].completar(5)
        self.escena.narrar("Los p(α_m) se cancelan: en cada columna queda solo el error c de su votante.")
        yield 1.8

    def _resultado(self, d):
        """Resultado por columna y barras de totales."""
        self.escena.paneles["urna"].poner_resultado(d["columnas"])
        panel = self.escena.paneles["escrutinio"]
        panel.completar(6)
        self.escena.narrar("Cada c se traduce a su opción según el conjunto en el que cae.")
        yield 1.4
        panel.poner_totales(d["totales"])
        yield 1.8

    def _fin(self, d):
        """Pantalla final."""
        self.app.mostrar_final(d["resultado"])
        yield 0

    def _error(self, d):
        """Error de la lógica."""
        self.app.mostrar_error(d["mensaje"])
        yield 0

