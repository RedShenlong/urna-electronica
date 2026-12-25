"""Orquestador de la votación. Consola y ventana gráfica usan exactamente esta lógica."""

import threading

import config
from almacenamiento import censo
from entidades.administrador import Administrador
from entidades.recogida import Recogida
from entidades.recuento import Recuento
from entidades.skga import SKGA
from entidades.votante import Votante
from proceso import eventos

FASES = {
    1: "Inicialización y censo",
    2: "Generación y entrega de claves",
    3: "Votación",
    4: "Apertura de la urna y escrutinio",
}

VOTOS_DE_EJEMPLO = [
    config.OPCION_SI, config.OPCION_NO, config.OPCION_SI, config.OPCION_SI,
    config.OPCION_NULO, config.OPCION_NO, config.OPCION_SI,
    config.OPCION_ABSTENCION, config.OPCION_NO, config.OPCION_SI,
]

DNI_INTRUSO = "00000000T"


def eleccion_de_ejemplo(personas):
    """Elección fija del ejemplo del enunciado: 5 Sí, 3 No, 1 nulo y 1 abstención."""
    opcion_de = {p["dni"]: o for p, o in zip(personas, VOTOS_DE_EJEMPLO)}
    return lambda votante, _papeleta: opcion_de.get(votante.dni, config.OPCION_ABSTENCION)


class VotacionTerminada(Exception):
    """La lanza la función de elección para que el votante actual se vaya sin votar."""


class Votacion:
    """Una votación completa con sus entidades."""

    def __init__(self, personas=None):
        """Crea las entidades; sin ``personas`` se usa recursos/lista_votantes.txt."""
        self.admin = Administrador()
        self.skga = SKGA()
        self.recogida = Recogida()
        self.recuento = Recuento()
        self.personas = personas
        self.resultado = None
        self._fin = threading.Event()

    @property
    def terminada(self):
        """True si alguien ha pedido terminar la votación antes de que vote todo el censo."""
        return self._fin.is_set()

    def terminar(self):
        """Pide terminar la votación ya; se puede llamar en cualquier momento y desde otro hilo."""
        self._fin.set()

    def _fase(self, numero):
        """Anuncia el comienzo de una fase."""
        eventos.emitir(eventos.FASE, numero=numero, titulo=FASES[numero])

    def preparar(self):
        """Fases 1 y 2: censo, opciones, Kb y urna lista para votar."""
        self._fase(1)
        self.personas = self.admin.preparar_censo(self.personas)
        self._fase(2)
        self._publicar_claves_kyber()
        self.admin.ordenar_inicio(self.skga, self.recogida)
        self._fase(3)
        return self.personas

    def _publicar_claves_kyber(self):
        """Claves de ESTA votación: fichero limpio y par Kyber nuevo para cada entidad fija.

        El administrador, como Entidad Certificadora, genera su propio par y crea y
        entrega el del SKGA, la recogida y el recuento. Las claves de una votación
        no sirven en la siguiente. A cada votante le emite su par al llegar su turno.
        """
        self.admin.emitir_claves(self.skga, self.recogida, self.recuento)

    def nombre_de(self, dni):
        """Nombre de un DNI según el censo ("Desconocido" si no está)."""
        for votante in censo.cargar_censo()["votantes"]:
            if votante["dni"] == dni:
                return votante["nombre"]
        return "Desconocido"

    def pendientes_de_votar(self):
        """Personas del censo que aún no tienen marca."""
        return [{"dni": v["dni"], "nombre": v["nombre"]}
                for v in censo.cargar_censo()["votantes"] if v["marca"] is None]

    def votar(self, dni, eleccion, nombre=None):
        """Un votante vota; devuelve {"dni", "nombre", "aceptado", "motivo", "verificada"}."""
        nombre = nombre or self.nombre_de(dni)
        eventos.emitir(eventos.TURNO_VOTANTE, dni=dni, nombre=nombre)
        votante = Votante(dni, nombre)
        # La Entidad Certificadora le emite su par (si no está en el censo, no recibe ninguno).
        self.admin.certificar(votante)
        try:
            aceptado = votante.votar(self.recogida, eleccion)
        except VotacionTerminada:
            # Se va sin votar: al cerrar su canal, la recogida tira su papeleta.
            self.terminar()
            aceptado, votante.motivo = False, config.MOTIVO_VOTACION_TERMINADA
        return {
            "dni": dni,
            "nombre": nombre,
            "aceptado": aceptado,
            "motivo": votante.motivo,
            "verificada": aceptado and votante.verificar_fila(),
        }

    def votar_todos(self, eleccion):
        """Hace votar en orden a quien aún no ha votado, hasta que se termine la votación."""
        resumenes = []
        for persona in self.pendientes_de_votar():
            if self.terminada:
                break
            resumenes.append(self.votar(persona["dni"], eleccion))
        return resumenes

    def intentos_de_fraude(self):
        """Demuestra los rechazos: un DNI fuera del censo y un segundo voto."""
        if self.terminada:
            return []
        intentos = [self.votar(DNI_INTRUSO, config.OPCION_SI, "Intruso")]
        if self.personas:
            intentos.append(self.votar(self.personas[0]["dni"], config.OPCION_NO))
        return intentos

    def reiniciar_recogida(self, motivo):
        """El administrador reinicia la recogida (descarta papeletas pendientes)."""
        self.admin.reiniciar(self.recogida, motivo)

    def cerrar_y_recontar(self):
        """Fase 4: cierre de la urna, entrega de Kb al recuento y escrutinio."""
        if self.terminada:
            sin_votar = self.pendientes_de_votar()
            eventos.emitir(eventos.VOTACION_TERMINADA, sin_votar=len(sin_votar),
                           nombres=[p["nombre"] for p in sin_votar])
        self._fase(4)
        self.admin.ordenar_cierre(self.recogida, self.recuento)
        self.resultado = self.recuento.ejecutar()
        return self.resultado

    def ejecutar(self, eleccion, fraude=False):
        """Votación de principio a fin; devuelve el resultado."""
        self.preparar()
        self.votar_todos(eleccion)
        if fraude:
            self.intentos_de_fraude()
        return self.cerrar_y_recontar()
