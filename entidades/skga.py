"""SKGA: genera Kb, inicializa la urna y entrega Kb a la recogida."""

import config
from almacenamiento import urna
from cripto import aes, claves
from entidades.entidad import Entidad
from matematicas import zp
from proceso import eventos


class SKGA(Entidad):
    """Shared Key Generation Algorithm. Solo conoce Kb mientras trabaja."""

    def __init__(self):
        """Crea el SKGA sin clave."""
        super().__init__(config.ENTIDAD_SKGA)
        self.kb = None

    def recibir_orden(self, sobre, recogida):
        """Descifra la orden de inicio del administrador y la ejecuta."""
        self.descifrar_mensaje(sobre, config.MSG_INICIAR)
        if sobre["emisor"] != config.ENTIDAD_ADMIN:
            raise PermissionError("Solo el administrador puede iniciar el SKGA")
        self.ejecutar(recogida)

    def ejecutar(self, recogida):
        """Genera Kb, prepara la urna, envía Kb y la olvida."""
        try:
            self.kb = self.generar_kb()
            self.inicializar_urna(self.kb)
            self.enviar_kb(recogida, self.kb)
        finally:
            self.kb = None
            eventos.emitir(eventos.KB_OLVIDADA, entidad=self.entidad)

    def generar_kb(self):
        """Kb: 32 bytes aleatorios para AES-256."""
        kb = claves.generar_clave()
        eventos.emitir(eventos.KB_GENERADA, kb=kb.hex(), huella=claves.huella(kb))
        return kb

    def inicializar_urna(self, kb):
        """Crea urna.txt: fila 1 con alfas distintos y fila 2 con E_Kb(0) por columna."""
        alfas = zp.aleatorios_distintos(config.NUM_COLUMNAS, urna.primo_publicado())
        control = [
            aes.cifrar_entero(0, kb, config.AAD_FILA_CONTROL.format(columna=m).encode(config.CODIFICACION))
            for m in range(config.NUM_COLUMNAS)
        ]
        urna.crear_urna(self.entidad)
        urna.escribir_fila_alfas(alfas, self.entidad)
        urna.escribir_fila_control(control, self.entidad)
        eventos.emitir(eventos.URNA_CREADA, alfas=alfas, control=control)

    def enviar_kb(self, recogida, kb):
        """Entrega Kb a la recogida por un canal cifrado."""
        self.conectar(recogida)
        try:
            recogida.recibir_kb(self.cifrar_mensaje(recogida.entidad, config.MSG_CLAVE_KB, {"kb": kb.hex()}))
        finally:
            self.desconectar(recogida)
