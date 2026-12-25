"""Recuento: con Kb descifra la fila 2, resta y decodifica cada columna."""

import config
from almacenamiento import urna
from cripto import aes, claves
from entidades.entidad import Entidad
from matematicas import codificacion, zp
from proceso import eventos


class Recuento(Entidad):
    """Escrutinio. Solo tiene Kb entre que la recibe y termina el recuento."""

    def __init__(self):
        """Crea el recuento sin clave."""
        super().__init__(config.ENTIDAD_RECUENTO)
        self.kb = None

    def recibir_kb(self, sobre):
        """Guarda la Kb que entrega la recogida al cerrar la urna."""
        _, datos = self.descifrar_mensaje(sobre, config.MSG_CLAVE_KB)
        if sobre["emisor"] != config.ENTIDAD_RECOGIDA:
            raise PermissionError("Solo la recogida entrega Kb al recuento")
        self.kb = bytes.fromhex(datos["kb"])
        eventos.emitir(eventos.KB_RECIBIDA, entidad=self.entidad, huella=claves.huella(self.kb))

    def descifrar_fila_control(self):
        """Fila 2 en claro: suma de p_v(alfa_m) de todos los votantes, por columna."""
        if self.kb is None:
            raise RuntimeError("El recuento no tiene Kb")
        celdas = urna.leer_fila_control()
        valores = [
            aes.descifrar_entero(c, self.kb, config.AAD_FILA_CONTROL.format(columna=m).encode(config.CODIFICACION))
            for m, c in enumerate(celdas)
        ]
        eventos.emitir(eventos.CONTROL_DESCIFRADO, celdas=celdas, valores=valores)
        return valores

    def sumar_columnas(self):
        """Suma mod p de cada columna de las filas de voto."""
        p = urna.primo_publicado()
        sumas = [0] * config.NUM_COLUMNAS
        for fila in urna.leer_filas_voto():
            sumas = [zp.sumar(s, v, p) for s, v in zip(sumas, fila)]
        eventos.emitir(eventos.COLUMNAS_SUMADAS, sumas=sumas)
        return sumas

    def calcular_diferencias(self):
        """Diferencia por columna (suma de votos − fila 2) = error c de su votante."""
        control = self.descifrar_fila_control()
        sumas = self.sumar_columnas()
        p = urna.primo_publicado()
        diferencias = [zp.restar(s, c, p) for s, c in zip(sumas, control)]
        eventos.emitir(eventos.DIFERENCIAS, diferencias=diferencias)
        return diferencias

    def ejecutar(self):
        """Recuento completo: escribe el resultado en la urna y olvida Kb."""
        if self.kb is None:
            raise RuntimeError("El recuento no tiene Kb")
        try:
            opciones = urna.cargar_opciones()
            columnas = [codificacion.decodificar(d, opciones) for d in self.calcular_diferencias()]
            resultado = {"columnas": columnas,
                         "totales": {r: columnas.count(r) for r in config.RESULTADOS}}
            urna.escribir_resultado(resultado, self.entidad)
        finally:
            self.kb = None
            eventos.emitir(eventos.KB_OLVIDADA, entidad=self.entidad)
        eventos.emitir(eventos.RESULTADO, **resultado)
        return resultado
