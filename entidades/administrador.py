"""Administrador: carga la lista de votantes, genera el primo p, crea censo y
opciones, da las órdenes y actúa como Entidad Certificadora de las claves Kyber.

Como Entidad Certificadora crea el par Kyber de cada participante (cada entidad
y cada votante), publica la clave pública en claves_publicas.json, le entrega el
par y lo olvida: no guarda ninguna pareja salvo la suya.
"""

import config
from almacenamiento import censo, claves_publicas, urna
from cripto import claves, kyber
from entidades.entidad import Entidad
from interfaz import registro
from matematicas import codificacion, zp
from proceso import eventos


class Administrador(Entidad):
    """Organiza la votación y certifica las claves; no ve Kb ni puede escribir en la urna."""

    def __init__(self):
        """Crea el administrador (su propio par lo genera al empezar cada votación)."""
        super().__init__(config.ENTIDAD_ADMIN)

    # --- Entidad Certificadora -------------------------------------------------

    def emitir_claves(self, *participantes):
        """Claves de una votación nueva: directorio vacío, su par y el de cada ``participante``."""
        claves_publicas.vaciar(self.entidad)
        eventos.emitir(eventos.DIRECTORIO_VACIADO, fichero=config.RUTA_CLAVES_PUBLICAS.name,
                       carpeta=config.DIR_CLAVES_KYBER.name)
        self.generar_par_propio()
        for participante in participantes:
            self.certificar(participante)
        eventos.emitir(eventos.DIRECTORIO_CLAVES, fichero=config.RUTA_CLAVES_PUBLICAS.name,
                       directorio=claves_publicas.cargar())

    def generar_par_propio(self):
        """Genera SU par Kyber, publica su pública y lo guarda: es el único par que conserva."""
        publica, privada = kyber.generar_par()
        self._anunciar_par(self.entidad, publica, privada, propio=True)
        self._publicar(self.entidad, publica, privada)
        self.clave_publica, self._clave_privada = publica, privada
        self._guardar_par(self.entidad)

    def certificar(self, participante):
        """Crea el par Kyber de ``participante``, publica su pública, se lo entrega y lo olvida.

        A un votante solo le emite par si está en el censo. Devuelve True si lo ha emitido.
        """
        dni = getattr(participante, "dni", None)
        if dni is not None and not censo.esta_en_censo(dni):
            registro.registrar_evento(f"{self.entidad} (Entidad Certificadora) no emite par Kyber a {dni}: "
                                      f"{config.MOTIVO_FUERA_CENSO}")
            eventos.emitir(eventos.CERTIFICADO_DENEGADO, certificadora=self.entidad, entidad=dni,
                           motivo=config.MOTIVO_FUERA_CENSO)
            return False
        publica, privada = kyber.generar_par()
        try:
            self._anunciar_par(participante.entidad, publica, privada, propio=False)
            self._publicar(participante.entidad, publica, privada)
            self._entregar(participante, publica, privada)
        finally:
            # No se queda con la pareja: la custodia pasa al participante.
            publica = privada = None
            registro.registrar_evento(f"{self.entidad} (Entidad Certificadora) olvida el par de "
                                      f"{participante.entidad}")
            eventos.emitir(eventos.PAR_OLVIDADO, certificadora=self.entidad, entidad=participante.entidad)
        return True

    def _anunciar_par(self, entidad, publica, privada, propio):
        """Evento con el par recién generado (para enseñarlo en la exposición)."""
        eventos.emitir(eventos.PAR_GENERADO, certificadora=self.entidad, entidad=entidad, propio=propio,
                       publica=publica.hex(), privada=privada.hex(),
                       huella=claves.huella(publica), huella_privada=claves.huella(privada),
                       tam_publica=len(publica), tam_privada=len(privada))

    def _publicar(self, entidad, publica, privada):
        """Escribe la pública de ``entidad`` en el directorio (solo puede hacerlo la Entidad Certificadora)."""
        claves_publicas.publicar(entidad, publica, self.entidad)
        eventos.emitir(eventos.CLAVE_PUBLICADA, entidad=entidad, certificadora=self.entidad,
                       publica=publica.hex(), privada=privada.hex(),
                       huella=claves.huella(publica), huella_privada=claves.huella(privada),
                       tam_publica=len(publica), tam_privada=len(privada),
                       fichero=config.RUTA_CLAVES_PUBLICAS.name)

    def _entregar(self, participante, publica, privada):
        """Entrega el par al participante por un canal seguro fuera de la red.

        El par no puede viajar por una conversación cifrada con Kyber porque el
        participante todavía no tiene claves: se entrega en mano (en la
        simulación, una llamada directa). Por eso no aparece en registro_canal.log
        ninguna clave, solo el aviso de la entrega.
        """
        registro.registrar_evento(f"{self.entidad} (Entidad Certificadora) entrega a {participante.entidad} "
                                  f"su par Kyber por un canal seguro fuera de la red")
        eventos.emitir(eventos.PAR_ENTREGADO, certificadora=self.entidad, entidad=participante.entidad,
                       huella=claves.huella(publica), huella_privada=claves.huella(privada))
        participante.recibir_par(publica, privada, self.entidad)

    # --- Censo, opciones y órdenes ----------------------------------------------

    def cargar_lista_votantes(self, ruta=None):
        """Lee la lista de votantes de entrada y la anuncia persona a persona."""
        personas = censo.cargar_lista_votantes(ruta)
        eventos.emitir(eventos.LISTA_CARGADA, total=len(personas))
        for indice, persona in enumerate(personas):
            eventos.emitir(eventos.VOTANTE_LEIDO, indice=indice, **persona)
        return personas

    def crear_censo(self, personas):
        """Escribe censo.txt con las personas de la lista, sin marcas."""
        censo.crear_censo(personas, self.entidad)
        for indice, persona in enumerate(personas):
            eventos.emitir(eventos.CENSO_INSCRITO, indice=indice, marca=config.TXT_SIN_MARCA,
                           **persona)

    def generar_primo(self):
        """Primo p aleatorio de esta votación (BITS_PRIMO bits): cambia cada vez que se inicializa."""
        p = zp.generar_primo(config.BITS_PRIMO)
        eventos.emitir(eventos.PRIMO_GENERADO, p=p, bits=p.bit_length())
        return p

    def crear_opciones(self):
        """Genera el primo p, sortea unos C_i nuevos en Z_p y publica ambos en opciones.json."""
        opciones = codificacion.crear_opciones(self.generar_primo())
        urna.guardar_opciones(opciones, self.entidad)
        eventos.emitir(eventos.OPCIONES_CREADAS, opciones=opciones)

    def preparar_censo(self, personas=None):
        """Fase 1: limpia datos anteriores, carga la lista y crea censo y opciones."""
        registro.borrar_registro()
        urna.limpiar_datos(self.entidad)
        if personas is None:
            personas = self.cargar_lista_votantes()
        else:
            eventos.emitir(eventos.LISTA_CARGADA, total=len(personas))
            for indice, persona in enumerate(personas):
                eventos.emitir(eventos.VOTANTE_LEIDO, indice=indice, **persona)
        self.crear_censo(personas)
        self.crear_opciones()
        return personas

    def ordenar_inicio(self, skga, recogida):
        """Fase 2: ordena (cifrado) al SKGA que genere Kb y prepare la urna."""
        self._ordenar(skga, config.MSG_INICIAR, "Abrir la votación", recogida)

    def iniciar_votacion(self, personas, skga, recogida, recuento=None):
        """Fases 1 y 2 seguidas (censo, p, claves Kyber, Kb y urna); devuelve las personas inscritas."""
        personas = self.preparar_censo(personas)
        self.emitir_claves(skga, recogida, *([recuento] if recuento is not None else []))
        self.ordenar_inicio(skga, recogida)
        return personas

    def reiniciar(self, recogida, motivo):
        """Ordena (cifrado) a la recogida que reinicie su estado."""
        self._ordenar(recogida, config.MSG_REINICIAR, motivo)

    def ordenar_cierre(self, recogida, recuento):
        """Ordena (cifrado) a la recogida que cierre la urna y entregue Kb al recuento."""
        self._ordenar(recogida, config.MSG_CERRAR, "Fin de la votación", recuento)

    def _ordenar(self, destino, tipo, motivo, *extra):
        """Abre canal, envía la orden cifrada y la entrega a ``destino``."""
        self.conectar(destino)
        try:
            sobre = self.cifrar_mensaje(destino.entidad, tipo, {"motivo": motivo})
            destino.recibir_orden(sobre, *extra)
        finally:
            self.desconectar(destino)
