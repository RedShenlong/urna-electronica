"""Base de todas las entidades: par Kyber, conversaciones y cifrado de mensajes.

* Cada entidad tiene su par Kyber (ML-KEM-768), pero NO lo genera ella: se lo crea
  y se lo entrega el administrador, que actúa como Entidad Certificadora. Desde ese
  momento la responsabilidad de guardarlo es de la entidad: la privada vive en su
  memoria y el par queda en sus ficheros de datos/claves_kyber/. La pública la
  publica la Entidad Certificadora en datos/claves_publicas.json. En cada
  votación se emite un par nuevo.
* Al abrir una conversación con otra entidad, Kyber se usa UNA sola vez para
  acordar la clave AES de esa conversación: el que la abre la genera, la cifra con
  la pública del otro (sacada del fichero) y el otro la recupera con su privada.
* Todos los mensajes de la conversación, en los dos sentidos, van cifrados con AES
  y esa clave. Los números de secuencia impiden reenvíos.
Cada entidad cifra lo que envía y descifra lo que recibe; nadie lo hace por ella.
"""

import config
from almacenamiento import claves_publicas
from cripto import claves, sobres
from interfaz import registro
from proceso import eventos


class Entidad:
    """Entidad con nombre ``entidad``, su par Kyber y sus conversaciones abiertas."""

    def __init__(self, entidad):
        """Crea la entidad sin conversaciones y sin claves (se las da la Entidad Certificadora)."""
        self.entidad = entidad
        self._canales = {}
        self.clave_publica = None
        self._clave_privada = None

    # --- Par de claves Kyber (lo emite la Entidad Certificadora) -----------------

    def tiene_par(self):
        """True si ya ha recibido su par Kyber de la Entidad Certificadora."""
        return self._clave_privada is not None

    def recibir_par(self, publica, privada, certificadora):
        """Recibe de la Entidad Certificadora su par Kyber y pasa a custodiarlo ella.

        Lo guarda en su memoria (la privada solo la tiene ella) y en sus ficheros
        datos/claves_kyber/publicas/<entidad>.txt y .../privadas/<entidad>.txt.
        """
        if certificadora != config.ENTIDAD_ADMIN:
            raise PermissionError("Solo la Entidad Certificadora (ADMIN) entrega pares Kyber")
        if len(publica) != config.KYBER_TAM_PUBLICA or len(privada) != config.KYBER_TAM_PRIVADA:
            raise ValueError("Par Kyber no válido")
        self.clave_publica, self._clave_privada = bytes(publica), bytes(privada)
        self._guardar_par(certificadora)

    def _guardar_par(self, certificadora):
        """Escribe sus ficheros de claves y lo anuncia."""
        claves_publicas.exportar_par(self.entidad, self.clave_publica, self._clave_privada, self.entidad)
        eventos.emitir(eventos.PAR_GUARDADO, entidad=self.entidad, certificadora=certificadora,
                       huella=claves.huella(self.clave_publica),
                       huella_privada=claves.huella(self._clave_privada),
                       ruta_publica=_relativa(claves_publicas.ruta_publica(self.entidad)),
                       ruta_privada=_relativa(claves_publicas.ruta_privada(self.entidad)))

    # --- Conversaciones: Kyber solo para acordar la clave AES -----------------

    def conectar(self, otra):
        """Abre una conversación con ``otra``: acuerda con Kyber la clave AES de la sesión."""
        publica_otra = claves_publicas.clave_publica(otra.entidad)
        eventos.emitir(eventos.KYBER_CONSULTA, emisor=self.entidad, receptor=otra.entidad,
                       publica=publica_otra.hex(), huella=claves.huella(publica_otra),
                       fichero=config.RUTA_CLAVES_PUBLICAS.name)
        traza = {}
        clave_aes, acuerdo = sobres.acordar_clave(self.entidad, otra.entidad, publica_otra, traza)
        eventos.emitir(eventos.KYBER_CIFRADO, emisor=self.entidad, receptor=otra.entidad,
                       clave_aes=traza["clave_aes"], secreto=traza["secreto"],
                       kem=acuerdo["kem"], clave_cifrada=acuerdo["clave"])
        registro.registrar_acuerdo(acuerdo)
        otra.aceptar_conexion(acuerdo)
        self._canales[otra.entidad] = {"clave": clave_aes, "enviado": 0, "recibido": 0}
        registro.registrar_evento(f"Conversación {self.entidad}-{otra.entidad} abierta (clave AES acordada con Kyber)")
        eventos.emitir(eventos.CANAL_ABIERTO, a=self.entidad, b=otra.entidad, huella=claves.huella(clave_aes))

    def aceptar_conexion(self, acuerdo):
        """Extremo que recibe el acuerdo: recupera la clave AES con su privada Kyber."""
        if not isinstance(acuerdo, dict) or acuerdo.get("receptor") != self.entidad:
            raise ValueError(f"El acuerdo Kyber no va dirigido a {self.entidad}")
        if not self.tiene_par():
            raise ValueError(f"{self.entidad} no tiene par Kyber de la Entidad Certificadora")
        traza = {}
        clave_aes = sobres.recuperar_clave(acuerdo, self._clave_privada, traza)
        eventos.emitir(eventos.KYBER_DESCIFRADO, emisor=acuerdo["emisor"], receptor=self.entidad,
                       privada=self._clave_privada.hex(), huella_privada=claves.huella(self._clave_privada),
                       tam_privada=len(self._clave_privada),
                       secreto=traza["secreto"], clave_aes=traza["clave_aes"])
        self._canales[acuerdo["emisor"]] = {"clave": clave_aes, "enviado": 0, "recibido": 0}

    def desconectar(self, otra):
        """Cierra la conversación con ``otra``: los dos olvidan la clave AES."""
        self.cerrar_canal(otra.entidad)
        otra.cerrar_canal(self.entidad)
        registro.registrar_evento(f"Conversación {self.entidad}-{otra.entidad} cerrada (clave AES olvidada)")
        eventos.emitir(eventos.CANAL_CERRADO, a=self.entidad, b=otra.entidad)

    def cerrar_canal(self, otro):
        """Olvida la clave AES de la conversación con ``otro``."""
        self._canales.pop(otro, None)

    def tiene_canal(self, otro):
        """True si hay una conversación abierta con ``otro``."""
        return otro in self._canales

    # --- Mensajes: solo AES con la clave de la conversación --------------------

    def cifrar_mensaje(self, receptor, tipo, datos):
        """Cifra {tipo, datos} para ``receptor`` con la clave AES de la conversación."""
        canal = self._canal(receptor)
        canal["enviado"] += 1
        sobre = sobres.cerrar(self.entidad, receptor, canal["enviado"], tipo, datos, canal["clave"])
        registro.registrar_mensaje(sobre)
        eventos.emitir(eventos.MENSAJE_ENVIADO, sobre=sobre, huella=claves.huella(canal["clave"]))
        return sobre

    def descifrar_mensaje(self, sobre, *esperados):
        """Descifra un sobre dirigido a esta entidad; rechaza reenvíos y manipulaciones."""
        if not isinstance(sobre, dict) or sobre.get("receptor") != self.entidad:
            raise ValueError(f"El sobre no va dirigido a {self.entidad}")
        canal = self._canal(sobre.get("emisor"))
        seq = sobre.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq <= canal["recibido"]:
            raise ValueError("Número de secuencia repetido o no válido (posible reenvío)")
        tipo, datos = sobres.abrir(sobre, canal["clave"])
        canal["recibido"] = seq
        if esperados and tipo not in esperados:
            raise ValueError(f"{self.entidad} no esperaba un mensaje {tipo}")
        eventos.emitir(eventos.MENSAJE_RECIBIDO, emisor=sobre["emisor"], receptor=self.entidad,
                       seq=seq, tipo=tipo, datos=datos, huella=claves.huella(canal["clave"]))
        return tipo, datos

    def _canal(self, otro):
        """Estado de la conversación con ``otro``; RuntimeError si no está abierta."""
        if otro not in self._canales:
            raise RuntimeError(f"{self.entidad} no tiene una conversación abierta con {otro}")
        return self._canales[otro]


def _relativa(ruta):
    """Ruta desde la carpeta del programa (para mostrarla)."""
    try:
        return str(ruta.relative_to(config.DIR_BASE))
    except ValueError:
        return str(ruta)
