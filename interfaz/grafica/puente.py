"""Ejecuta la misma Votacion que la consola en un hilo y pasa sus eventos a la ventana."""

import queue
import threading
import traceback

from proceso import eventos
from proceso.votacion import Votacion, VotacionTerminada, eleccion_de_ejemplo

PEDIR_ELECCION = "pedir_eleccion"
FIN = "fin"
ERROR = "error"


class Cancelada(Exception):
    """La ventana ha abandonado la votación en curso."""


class Puente:
    """Hilo de la lógica + cola de eventos para la interfaz gráfica."""

    def __init__(self, automatico=False):
        """Prepara la cola; ``automatico`` vota con el ejemplo del enunciado sin preguntar."""
        self.cola = queue.Queue()
        self._respuestas = queue.Queue()
        self.automatico = automatico
        self.automatico_inicial = automatico
        self._eleccion_auto = None
        self._hilo = None
        self._cancelada = threading.Event()
        self.votacion = Votacion()
        self.fase_logica = 0

    def iniciar(self):
        """Arranca la votación en segundo plano."""
        self._hilo = threading.Thread(target=self._ejecutar, daemon=True)
        self._hilo.start()

    def responder(self, opcion):
        """La ventana entrega la opción que ha marcado el usuario."""
        self._respuestas.put(opcion)

    def votar_resto_automatico(self):
        """A partir de ahora el resto de votantes vota con el ejemplo."""
        self.automatico = True

    @property
    def puede_terminar(self):
        """True mientras la lógica está en la fase de votación y aún no se ha terminado."""
        return (self._hilo is not None and self._hilo.is_alive()
                and self.fase_logica == 3 and not self.votacion.terminada)

    def terminar_votacion(self):
        """Termina la votación ya: el votante actual se va sin votar y se pasa al recuento."""
        self.votacion.terminar()
        self._respuestas.put(None)

    def cancelar(self):
        """Detiene la votación en curso y espera a que el hilo termine."""
        self._cancelada.set()
        self._respuestas.put(None)
        if self._hilo and self._hilo.is_alive():
            self._hilo.join(timeout=5)

    def _oyente(self, evento, datos):
        """Pasa cada evento del bus a la cola de la ventana (o corta si se canceló)."""
        if self._cancelada.is_set():
            raise Cancelada()
        if evento == eventos.FASE:
            self.fase_logica = datos["numero"]
        self.cola.put((evento, datos))

    def _elegir(self, votante, papeleta):
        """Elección del votante: pregunta a la ventana o usa el ejemplo."""
        if self.votacion.terminada:
            raise VotacionTerminada()
        if not self.automatico:
            self.cola.put((PEDIR_ELECCION, {"dni": votante.dni, "nombre": votante.nombre, **papeleta}))
            opcion = self._respuestas.get()
            if self._cancelada.is_set():
                raise Cancelada()
            if self.votacion.terminada:
                raise VotacionTerminada()
            if opcion is not None:
                return opcion
        return self._eleccion_auto(votante, papeleta)

    def _ejecutar(self):
        """Fases 1 a 4 con la lógica común (proceso.votacion)."""
        with eventos.Escucha(self._oyente):
            try:
                votacion = self.votacion
                votacion.preparar()
                self._eleccion_auto = eleccion_de_ejemplo(votacion.personas)
                votacion.votar_todos(self._elegir)
                votacion.intentos_de_fraude()
                resultado = votacion.cerrar_y_recontar()
                self.cola.put((FIN, {"resultado": resultado}))
            except Cancelada:
                pass
            except Exception as error:
                traceback.print_exc()
                self.cola.put((ERROR, {"mensaje": f"{type(error).__name__}: {error}"}))
