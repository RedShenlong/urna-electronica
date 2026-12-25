"""Algoritmo de recogida: atiende a cada votante y guarda su voto de forma atómica."""

import secrets

import config
from almacenamiento import censo, urna
from cripto import aes, claves
from entidades.entidad import Entidad
from matematicas import polinomio, zp
from proceso import eventos


def _aad_control(m):
    """AAD de la celda m de la fila 2."""
    return config.AAD_FILA_CONTROL.format(columna=m).encode(config.CODIFICACION)


def _aad_marca(dni):
    """AAD de la marca del censo de un DNI."""
    return config.AAD_MARCA_CENSO.format(dni=dni).encode(config.CODIFICACION)


class Recogida(Entidad):
    """Custodia Kb durante la votación; ``pendientes`` guarda las papeletas entregadas."""

    def __init__(self):
        """Crea la recogida con la urna cerrada (sin Kb)."""
        super().__init__(config.ENTIDAD_RECOGIDA)
        self.kb = None
        self.pendientes = {}

    @property
    def abierta(self):
        """True mientras tiene Kb y acepta votos."""
        return self.kb is not None

    def recibir_kb(self, sobre):
        """Guarda la Kb que envía el SKGA."""
        _, datos = self.descifrar_mensaje(sobre, config.MSG_CLAVE_KB)
        if sobre["emisor"] != config.ENTIDAD_SKGA:
            raise PermissionError("Solo el SKGA entrega Kb a la recogida")
        self.kb = bytes.fromhex(datos["kb"])
        eventos.emitir(eventos.KB_RECIBIDA, entidad=self.entidad, huella=claves.huella(self.kb))

    def recibir_orden(self, sobre, recuento=None):
        """Ejecuta una orden cifrada del administrador: reiniciar o cerrar la urna."""
        tipo, datos = self.descifrar_mensaje(sobre, config.MSG_REINICIAR, config.MSG_CERRAR)
        if sobre["emisor"] != config.ENTIDAD_ADMIN:
            raise PermissionError("Solo el administrador da órdenes a la recogida")
        if tipo == config.MSG_REINICIAR:
            self.pendientes = {}
            eventos.emitir(eventos.REINICIO, entidad=self.entidad, motivo=datos["motivo"],
                           usadas=sorted(self.columnas_usadas()) if self.abierta else [])
        else:
            self.cerrar_urna(recuento)

    def cerrar_canal(self, otro):
        """Al cerrar el canal con un votante, su papeleta sin usar caduca."""
        super().cerrar_canal(otro)
        self.pendientes.pop(otro, None)

    def atender_peticion(self, sobre):
        """Comprueba censo y estado del votante y responde con su papeleta o un rechazo."""
        _, datos = self.descifrar_mensaje(sobre, config.MSG_PETICION_PAPELETA)
        dni = sobre["emisor"]
        if datos.get("dni") != dni:
            raise ValueError("El DNI no coincide con el emisor del mensaje")
        motivo = self._motivo_rechazo_peticion(dni)
        if motivo:
            return self._rechazar(dni, motivo)

        h = self.elegir_columna()
        coeficientes = polinomio.polinomio_aleatorio(urna.primo_publicado())
        alfas = urna.leer_fila_alfas()
        self.pendientes[dni] = {"coeficientes": coeficientes, "h": h}
        eventos.emitir(eventos.COLUMNA_ASIGNADA, dni=dni, h=h)
        eventos.emitir(eventos.POLINOMIO_GENERADO, dni=dni, coeficientes=coeficientes)
        return self.cifrar_mensaje(dni, config.MSG_PAPELETA,
                                   {"coeficientes": coeficientes, "alfas": alfas, "h": h})

    def atender_voto(self, sobre):
        """Construye la fila del votante y la registra; confirma o rechaza."""
        _, datos = self.descifrar_mensaje(sobre, config.MSG_VOTO)
        dni = sobre["emisor"]
        if datos.get("dni") != dni:
            raise ValueError("El DNI no coincide con el emisor del mensaje")
        if not self.abierta:
            return self._rechazar(dni, config.MOTIVO_URNA_CERRADA)
        papeleta = self.pendientes.pop(dni, None)
        if papeleta is None:
            return self._rechazar(dni, config.MOTIVO_SIN_PAPELETA)
        valor = datos.get("valor")
        if not isinstance(valor, int) or isinstance(valor, bool):
            return self._rechazar(dni, config.MOTIVO_ERROR_REGISTRO)

        h = papeleta["h"]
        p = urna.primo_publicado()
        evaluaciones = polinomio.evaluar_en_alfas(papeleta["coeficientes"], urna.leer_fila_alfas(), p)
        fila = list(evaluaciones)
        fila[h] = zp.reducir(valor, p)
        try:
            indice = self.registrar_voto_atomico(dni, fila, evaluaciones, h)
        except (OSError, ValueError, KeyError, PermissionError):
            return self._rechazar(dni, config.MOTIVO_ERROR_REGISTRO)
        return self.cifrar_mensaje(dni, config.MSG_CONFIRMACION, {"dni": dni, "fila": indice})

    def _motivo_rechazo_peticion(self, dni):
        """Motivo para no dar papeleta, o None si puede votar."""
        if not self.abierta:
            return config.MOTIVO_URNA_CERRADA
        en_censo = censo.esta_en_censo(dni)
        voto = en_censo and censo.ya_voto(dni)
        eventos.emitir(eventos.CENSO_CONSULTADO, dni=dni, en_censo=en_censo, ya_voto=voto)
        if not en_censo:
            return config.MOTIVO_FUERA_CENSO
        if voto:
            return config.MOTIVO_YA_VOTO
        if dni in self.pendientes:
            return config.MOTIVO_PENDIENTE
        return None

    def columnas_usadas(self):
        """Columnas ya ocupadas, descifrando con Kb las marcas del censo."""
        if not self.abierta:
            raise RuntimeError("La recogida no tiene Kb")
        return {
            aes.descifrar_entero(v["marca"], self.kb, _aad_marca(v["dni"]))
            for v in censo.cargar_censo()["votantes"] if v["marca"] is not None
        }

    def elegir_columna(self):
        """Columna h al azar entre las libres; RuntimeError si no queda ninguna."""
        ocupadas = self.columnas_usadas() | {p["h"] for p in self.pendientes.values()}
        libres = [m for m in range(config.NUM_COLUMNAS) if m not in ocupadas]
        if not libres:
            raise RuntimeError("No quedan columnas libres")
        return secrets.choice(libres)

    def actualizar_fila_control(self, celdas, evaluaciones):
        """Suma p(alfa_m) a cada celda de la fila 2 y la vuelve a cifrar con nonce nuevo."""
        if len(celdas) != config.NUM_COLUMNAS or len(evaluaciones) != config.NUM_COLUMNAS:
            raise ValueError("La fila 2 y las evaluaciones deben tener NUM_COLUMNAS valores")
        p = urna.primo_publicado()
        return [
            aes.cifrar_entero(zp.sumar(aes.descifrar_entero(celda, self.kb, _aad_control(m)), e, p),
                              self.kb, _aad_control(m))
            for m, (celda, e) in enumerate(zip(celdas, evaluaciones))
        ]

    def registrar_voto_atomico(self, dni, fila, evaluaciones, h):
        """Fila de voto + fila 2 + marca del censo: o se escriben las tres o ninguna."""
        urna_antes = urna.cargar_urna()
        censo_antes = censo.cargar_censo()
        control = self.actualizar_fila_control(urna_antes["control"], evaluaciones)
        marca = aes.cifrar_entero(h, self.kb, _aad_marca(dni))
        urna_nueva = urna.con_voto(urna_antes, fila, control)
        censo_nuevo = censo.con_marca(censo_antes, dni, marca)
        try:
            urna.guardar_urna(urna_nueva, self.entidad)
            censo.guardar_censo(censo_nuevo, self.entidad)
        except BaseException:
            urna.guardar_urna(urna_antes, self.entidad)
            censo.guardar_censo(censo_antes, self.entidad)
            raise
        indice = len(urna_nueva["votos"]) - 1
        eventos.emitir(eventos.VOTO_REGISTRADO, dni=dni, indice=indice, fila=fila,
                       control=control, marca=marca)
        return indice

    def cerrar_urna(self, recuento):
        """Cierra la urna: entrega Kb al recuento por canal cifrado y la olvida."""
        if not self.abierta:
            raise RuntimeError("La urna ya está cerrada")
        try:
            eventos.emitir(eventos.URNA_CERRADA, entidad=self.entidad)
            self.conectar(recuento)
            try:
                recuento.recibir_kb(self.cifrar_mensaje(recuento.entidad, config.MSG_CLAVE_KB,
                                                        {"kb": self.kb.hex()}))
            finally:
                self.desconectar(recuento)
        finally:
            self.terminar()

    def terminar(self):
        """Olvida Kb y las papeletas pendientes; desde aquí rechaza todo."""
        self.kb = None
        self.pendientes = {}
        eventos.emitir(eventos.KB_OLVIDADA, entidad=self.entidad)

    def _rechazar(self, dni, motivo):
        """Responde con un rechazo cifrado."""
        eventos.emitir(eventos.RECHAZO, dni=dni, motivo=motivo)
        return self.cifrar_mensaje(dni, config.MSG_RECHAZO, {"motivo": motivo})
