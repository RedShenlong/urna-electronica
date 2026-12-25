"""Puente para el navegador: la misma votación, sin hilos.

En WebAssembly no hay hilos, así que la lógica avanza a pasos con un generador.
Cada paso llama a las mismas entidades que la versión de escritorio; lo único que
cambia es que, al llegar a la papeleta, el generador se detiene hasta que votas.
"""

import queue
import traceback

import config
from almacenamiento import censo
from entidades.votante import Votante
from proceso import eventos
from proceso.votacion import DNI_INTRUSO, Votacion, eleccion_de_ejemplo

PEDIR_ELECCION, FIN, ERROR = "pedir_eleccion", "fin", "error"
SIN_RESPUESTA = object()


class PuenteWeb:
    """Mismos métodos que ``interfaz.grafica.puente.Puente``, con ``avanzar()`` en vez de un hilo."""

    def __init__(self, automatico=False):
        self.cola = queue.Queue()
        self.automatico = self.automatico_inicial = automatico
        self.votacion = Votacion()
        self.fase_logica = 0
        self._respuesta = SIN_RESPUESTA
        self._pasos = None
        self._ejemplo = None

    def iniciar(self):
        self._pasos = self._ejecutar()

    def avanzar(self):
        """Ejecuta la lógica hasta el siguiente punto de pausa."""
        if self._pasos is None:
            return
        try:
            with eventos.Escucha(self._oyente):
                next(self._pasos)
        except StopIteration:
            self._pasos = None
        except Exception as error:
            traceback.print_exc()
            self._pasos = None
            self.cola.put((ERROR, {"mensaje": f"{type(error).__name__}: {error}"}))

    def responder(self, opcion):
        self._respuesta = opcion

    def votar_resto_automatico(self):
        self.automatico = True

    @property
    def puede_terminar(self):
        return self._pasos is not None and self.fase_logica == 3 and not self.votacion.terminada

    def terminar_votacion(self):
        self.votacion.terminar()
        self._respuesta = None

    def cancelar(self):
        if self._pasos is not None:
            self._pasos.close()
            self._pasos = None

    def _oyente(self, evento, datos):
        if evento == eventos.FASE:
            self.fase_logica = datos["numero"]
        self.cola.put((evento, datos))

    def _ejecutar(self):
        """Fases 1 a 4, cediendo el turno para que la ventana siga dibujando."""
        v = self.votacion
        personas = v.preparar()
        self._ejemplo = eleccion_de_ejemplo(personas)
        yield
        for persona in v.pendientes_de_votar():
            if v.terminada:
                break
            yield from self._votar(persona["dni"], persona["nombre"])
        if not v.terminada:
            yield from self._votar(DNI_INTRUSO, "Intruso", config.OPCION_SI)
            yield from self._votar(personas[0]["dni"], personas[0]["nombre"], config.OPCION_NO)
        resultado = v.cerrar_y_recontar()
        self.cola.put((FIN, {"resultado": resultado}))

    def _votar(self, dni, nombre, fija=None):
        """Los pasos de ``Votante.votar`` con una pausa mientras rellenas la papeleta."""
        v = self.votacion
        eventos.emitir(eventos.TURNO_VOTANTE, dni=dni, nombre=nombre)
        votante = Votante(dni, nombre)
        v.admin.certificar(votante)
        yield
        votante.conectar(v.recogida)
        confirmacion = None
        try:
            papeleta = votante.pedir_papeleta(v.recogida)
            if papeleta is None:
                return
            resuelto = votante.resolver_polinomio(papeleta)
            opcion = fija
            if opcion is None:
                opcion = self._ejemplo(votante, resuelto)
                if not self.automatico:
                    self._respuesta = SIN_RESPUESTA
                    self.cola.put((PEDIR_ELECCION, {"dni": dni, "nombre": nombre, **resuelto}))
                    while self._respuesta is SIN_RESPUESTA:
                        yield
                    if self._respuesta is not None:
                        opcion = self._respuesta
            if v.terminada:
                return
            valor = votante.calcular_voto(papeleta, opcion)
            confirmacion = votante.enviar_voto(v.recogida, valor)
            if confirmacion is not None:
                censo.guardar_comprobante(dict(papeleta, dni=dni, valor=valor, fila=confirmacion["fila"]),
                                          votante.entidad)
        finally:
            votante.desconectar(v.recogida)
        if confirmacion is not None:
            votante.verificar_fila()
        yield
