"""Votante: pide papeleta, resuelve su polinomio, añade su error c y verifica su fila."""

import config
from almacenamiento import censo, urna
from entidades.entidad import Entidad
from matematicas import codificacion, polinomio, zp
from proceso import eventos


class Votante(Entidad):
    """Persona del censo; su nombre de entidad es su DNI."""

    def __init__(self, dni, nombre):
        """Crea el votante."""
        super().__init__(dni)
        self.dni = dni
        self.nombre = nombre
        self.motivo = None

    def votar(self, recogida, eleccion):
        """Voto completo. ``eleccion`` es una opción o una función(votante, papeleta) -> opción."""
        self.motivo = None
        self.conectar(recogida)
        try:
            papeleta = self.pedir_papeleta(recogida)
            if papeleta is None:
                return False
            resuelto = self.resolver_polinomio(papeleta)
            opcion = eleccion(self, resuelto) if callable(eleccion) else eleccion
            valor = self.calcular_voto(papeleta, opcion)
            confirmacion = self.enviar_voto(recogida, valor)
            if confirmacion is None:
                return False
            censo.guardar_comprobante(dict(papeleta, dni=self.dni, valor=valor,
                                           fila=confirmacion["fila"]), self.entidad)
            return True
        finally:
            self.desconectar(recogida)

    def pedir_papeleta(self, recogida):
        """Pide papeleta por el canal cifrado; None si la recogida la rechaza."""
        sobre = self.cifrar_mensaje(recogida.entidad, config.MSG_PETICION_PAPELETA, {"dni": self.dni})
        tipo, datos = self.descifrar_mensaje(recogida.atender_peticion(sobre),
                                             config.MSG_PAPELETA, config.MSG_RECHAZO)
        return self._respuesta(tipo, datos, config.MSG_PAPELETA)

    def resolver_polinomio(self, papeleta):
        """Evalúa su polinomio en alfa_h: el valor al que sumará su error c."""
        h = papeleta["h"]
        alfa_h = papeleta["alfas"][h]
        p_alfa_h = polinomio.evaluar(papeleta["coeficientes"], alfa_h, urna.primo_publicado())
        resuelto = {"h": h, "alfa_h": alfa_h, "p_alfa_h": p_alfa_h,
                    "grado": len(papeleta["coeficientes"]) - 1}
        eventos.emitir(eventos.POLINOMIO_RESUELTO, dni=self.dni, **resuelto)
        return resuelto

    def calcular_voto(self, papeleta, opcion):
        """p(alfa_h) + c mod p, con c al azar del conjunto C_i publicado para su opción."""
        opciones = urna.cargar_opciones()
        c = codificacion.elegir_valor(opcion, opciones)
        eventos.emitir(eventos.ERROR_ELEGIDO, dni=self.dni, opcion=opcion, c=c,
                       rango=codificacion.rango_de(opcion, opciones))
        p = codificacion.primo(opciones)
        p_alfa_h = polinomio.evaluar(papeleta["coeficientes"], papeleta["alfas"][papeleta["h"]], p)
        valor = zp.sumar(p_alfa_h, c, p)
        eventos.emitir(eventos.VOTO_CALCULADO, dni=self.dni, p_alfa_h=p_alfa_h, c=c, valor=valor)
        return valor

    def enviar_voto(self, recogida, valor):
        """Envía el voto cifrado; devuelve la confirmación o None si hay rechazo."""
        sobre = self.cifrar_mensaje(recogida.entidad, config.MSG_VOTO, {"dni": self.dni, "valor": valor})
        tipo, datos = self.descifrar_mensaje(recogida.atender_voto(sobre),
                                             config.MSG_CONFIRMACION, config.MSG_RECHAZO)
        return self._respuesta(tipo, datos, config.MSG_CONFIRMACION)

    def verificar_fila(self):
        """Recalcula su fila con el comprobante y la compara con la de la urna pública."""
        try:
            comprobante = censo.cargar_comprobante(self.dni)
            filas = urna.leer_filas_voto()
            esperada = polinomio.evaluar_en_alfas(comprobante["coeficientes"], comprobante["alfas"],
                                                  urna.primo_publicado())
            esperada[comprobante["h"]] = comprobante["valor"]
            correcta = 0 <= comprobante["fila"] < len(filas) and filas[comprobante["fila"]] == esperada
        except (OSError, KeyError, ValueError):
            correcta = False
        eventos.emitir(eventos.FILA_VERIFICADA, dni=self.dni, correcta=correcta)
        return correcta

    def _respuesta(self, tipo, datos, esperado):
        """Datos si la respuesta es la esperada; guarda el motivo y da None si es rechazo."""
        if tipo == esperado:
            return datos
        self.motivo = datos.get("motivo")
        return None
