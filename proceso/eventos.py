"""Bus de eventos: la lógica avisa de lo que hace y las interfaces lo muestran.

La lógica no depende de quién escuche; sin suscriptores, emitir no hace nada.
"""

import copy
import threading

FASE = "fase"
LISTA_CARGADA = "lista_cargada"
VOTANTE_LEIDO = "votante_leido"
CENSO_INSCRITO = "censo_inscrito"
PRIMO_GENERADO = "primo_generado"
OPCIONES_CREADAS = "opciones_creadas"
# Entidad Certificadora (administrador): emite, publica, entrega y olvida cada par
PAR_GENERADO = "par_generado"
CLAVE_PUBLICADA = "clave_publicada"
PAR_ENTREGADO = "par_entregado"
PAR_GUARDADO = "par_guardado"
PAR_OLVIDADO = "par_olvidado"
CERTIFICADO_DENEGADO = "certificado_denegado"
DIRECTORIO_VACIADO = "directorio_vaciado"
DIRECTORIO_CLAVES = "directorio_claves"
KYBER_CONSULTA = "kyber_consulta"
KYBER_CIFRADO = "kyber_cifrado"
KYBER_DESCIFRADO = "kyber_descifrado"
CANAL_ABIERTO = "canal_abierto"
CANAL_CERRADO = "canal_cerrado"
MENSAJE_ENVIADO = "mensaje_enviado"
MENSAJE_RECIBIDO = "mensaje_recibido"
KB_GENERADA = "kb_generada"
URNA_CREADA = "urna_creada"
KB_RECIBIDA = "kb_recibida"
KB_OLVIDADA = "kb_olvidada"
TURNO_VOTANTE = "turno_votante"
CENSO_CONSULTADO = "censo_consultado"
COLUMNA_ASIGNADA = "columna_asignada"
POLINOMIO_GENERADO = "polinomio_generado"
POLINOMIO_RESUELTO = "polinomio_resuelto"
ERROR_ELEGIDO = "error_elegido"
VOTO_CALCULADO = "voto_calculado"
VOTO_REGISTRADO = "voto_registrado"
RECHAZO = "rechazo"
FILA_VERIFICADA = "fila_verificada"
REINICIO = "reinicio"
VOTACION_TERMINADA = "votacion_terminada"
URNA_CERRADA = "urna_cerrada"
CONTROL_DESCIFRADO = "control_descifrado"
COLUMNAS_SUMADAS = "columnas_sumadas"
DIFERENCIAS = "diferencias"
RESULTADO = "resultado"

_suscriptores = []
_cerrojo = threading.Lock()


def suscribir(funcion):
    """Registra ``funcion(evento, datos)`` para recibir todos los eventos."""
    with _cerrojo:
        _suscriptores.append(funcion)


def cancelar(funcion):
    """Da de baja un suscriptor."""
    with _cerrojo:
        if funcion in _suscriptores:
            _suscriptores.remove(funcion)


def emitir(evento, /, **datos):
    """Envía una copia de los datos a cada suscriptor."""
    with _cerrojo:
        oyentes = list(_suscriptores)
    for oyente in oyentes:
        oyente(evento, copy.deepcopy(datos))


class Escucha:
    """Gestor de contexto que suscribe una función mientras dura el bloque."""

    def __init__(self, funcion):
        """Guarda la función que escuchará."""
        self.funcion = funcion

    def __enter__(self):
        """Suscribe la función."""
        suscribir(self.funcion)
        return self

    def __exit__(self, *_):
        """Da de baja la función."""
        cancelar(self.funcion)
