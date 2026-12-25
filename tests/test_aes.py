"""Pruebas de cripto/aes.py, cripto/claves.py, cripto/sobres.py, la mensajería
de entidades/entidad.py e interfaz/registro.py."""

import base64
import hashlib
import json
import unittest

import config
from cripto import aes, claves, kyber, sobres
from entidades.entidad import Entidad
from interfaz import registro
from tests.apoyo import P_PRUEBA, ConDatosTemporales, con_par

CLAVE = bytes(range(32))
OTRA_CLAVE = bytes(range(1, 33))


class TestAES(unittest.TestCase):

    def test_cifrar_y_descifrar_devuelve_lo_mismo(self):
        for datos in (b"", b"hola", "Sí, ñandú".encode("utf-8"), bytes(1000)):
            cifrado = aes.cifrar(datos, CLAVE)
            self.assertIsInstance(cifrado, str)
            self.assertEqual(aes.descifrar(cifrado, CLAVE), datos)

    def test_formato_nonce_cifrado_etiqueta(self):
        datos = b"mensaje de prueba"
        crudo = base64.b64decode(aes.cifrar(datos, CLAVE))
        self.assertEqual(len(crudo), config.AES_TAM_NONCE + len(datos) + config.AES_TAM_TAG)

    def test_dos_cifrados_del_mismo_texto_son_distintos(self):
        a, b = aes.cifrar(b"mismo", CLAVE), aes.cifrar(b"mismo", CLAVE)
        self.assertNotEqual(a, b)
        self.assertNotEqual(base64.b64decode(a)[:12], base64.b64decode(b)[:12])

    def test_clave_incorrecta_lanza_value_error(self):
        with self.assertRaises(ValueError):
            aes.descifrar(aes.cifrar(b"secreto", CLAVE), OTRA_CLAVE)

    def test_clave_de_tamano_incorrecto_lanza_value_error(self):
        for mala in (b"", bytes(16), bytes(33), "texto"):
            with self.assertRaises(ValueError):
                aes.cifrar(b"x", mala)

    def test_texto_manipulado_lanza_value_error(self):
        crudo = bytearray(base64.b64decode(aes.cifrar(b"secreto", CLAVE)))
        crudo[config.AES_TAM_NONCE] ^= 0x01
        with self.assertRaises(ValueError):
            aes.descifrar(base64.b64encode(bytes(crudo)).decode(), CLAVE)

    def test_base64_invalido_o_corto_lanza_value_error(self):
        for malo in ("no es base64!!", base64.b64encode(bytes(10)).decode()):
            with self.assertRaises(ValueError):
                aes.descifrar(malo, CLAVE)

    def test_aad_distinto_lanza_value_error(self):
        aad_3 = config.AAD_FILA_CONTROL.format(columna=3).encode()
        aad_4 = config.AAD_FILA_CONTROL.format(columna=4).encode()
        cifrado = aes.cifrar_entero(42, CLAVE, aad_3)
        self.assertEqual(aes.descifrar_entero(cifrado, CLAVE, aad_3), 42)
        with self.assertRaises(ValueError):
            aes.descifrar_entero(cifrado, CLAVE, aad_4)

    def test_cifrar_entero_y_descifrar_entero(self):
        for n in (0, 1, 123456789, P_PRUEBA - 1):
            self.assertEqual(aes.descifrar_entero(aes.cifrar_entero(n, CLAVE), CLAVE), n)

    def test_cifrar_entero_cifra_su_texto_decimal(self):
        self.assertEqual(aes.descifrar(aes.cifrar_entero(2026, CLAVE), CLAVE), b"2026")


class TestClaves(unittest.TestCase):

    def test_generar_clave(self):
        self.assertEqual(len(claves.generar_clave()), config.AES_TAM_CLAVE)
        self.assertNotEqual(claves.generar_clave(), claves.generar_clave())

    def test_huella_es_corta_y_estable(self):
        self.assertEqual(claves.huella(CLAVE), hashlib.sha256(CLAVE).hexdigest()[:8])


class TestAcuerdoKyber(unittest.TestCase):
    """Kyber solo acuerda la clave AES de la conversación."""

    @classmethod
    def setUpClass(cls):
        cls.publica_b, cls.privada_b = kyber.generar_par()
        cls.publica_c, cls.privada_c = kyber.generar_par()

    def test_el_receptor_recupera_la_misma_clave_aes(self):
        traza_a, traza_b = {}, {}
        clave, acuerdo = sobres.acordar_clave("A", "B", self.publica_b, traza_a)
        self.assertEqual(len(clave), config.AES_TAM_CLAVE)
        self.assertEqual(sobres.recuperar_clave(acuerdo, self.privada_b, traza_b), clave)
        self.assertEqual(traza_a, traza_b)
        self.assertEqual(traza_a["clave_aes"], clave.hex())

    def test_forma_del_acuerdo_y_la_clave_no_viaja_en_claro(self):
        clave, acuerdo = sobres.acordar_clave("A", "B", self.publica_b)
        self.assertEqual(set(acuerdo), {"emisor", "receptor", "kem", "clave"})
        self.assertEqual(len(base64.b64decode(acuerdo["kem"])), config.KYBER_TAM_CIFRADO)
        crudo = base64.b64decode(acuerdo["clave"])
        self.assertEqual(len(crudo), config.AES_TAM_NONCE + config.AES_TAM_CLAVE + config.AES_TAM_TAG)
        visible = json.dumps(acuerdo)
        self.assertNotIn(clave.hex(), visible)
        self.assertNotIn(base64.b64encode(clave).decode(), visible)

    def test_otra_privada_no_recupera_la_clave(self):
        _, acuerdo = sobres.acordar_clave("A", "B", self.publica_b)
        with self.assertRaises(ValueError):
            sobres.recuperar_clave(acuerdo, self.privada_c)

    def test_cada_acuerdo_da_otra_clave_y_otro_kem(self):
        (k1, a1), (k2, a2) = sobres.acordar_clave("A", "B", self.publica_b), sobres.acordar_clave("A", "B", self.publica_b)
        self.assertNotEqual(k1, k2)
        self.assertNotEqual(a1["kem"], a2["kem"])

    def test_acuerdo_manipulado_se_rechaza(self):
        _, acuerdo = sobres.acordar_clave("A", "B", self.publica_b)
        _, otro = sobres.acordar_clave("A", "B", self.publica_b)
        kem = bytearray(base64.b64decode(acuerdo["kem"]))
        kem[0] ^= 0x01
        malos = [("emisor", "C"), ("receptor", "C"), ("clave", otro["clave"]), ("clave", "zz"),
                 ("kem", otro["kem"]), ("kem", base64.b64encode(bytes(kem)).decode()),
                 ("kem", "no es base64!!"), ("kem", None)]
        for campo, malo in malos:
            with self.assertRaises(ValueError):
                sobres.recuperar_clave(dict(acuerdo, **{campo: malo}), self.privada_b)
        with self.assertRaises(ValueError):
            sobres.recuperar_clave({"emisor": "A"}, self.privada_b)


class TestSobres(unittest.TestCase):
    """Los mensajes de la conversación van solo con AES y la clave acordada."""

    def test_ida_y_vuelta(self):
        datos = {"kb": "ab" * 32, "lista": [P_PRUEBA - 1] * 3}
        sobre = sobres.cerrar("A", "B", 1, config.MSG_CLAVE_KB, datos, CLAVE)
        self.assertEqual(sobres.abrir(sobre, CLAVE), (config.MSG_CLAVE_KB, datos))

    def test_forma_del_sobre_sin_kyber(self):
        sobre = sobres.cerrar("A", "B", 7, config.MSG_VOTO, {}, CLAVE)
        self.assertEqual(set(sobre), {"emisor", "receptor", "seq", "cifrado"})
        self.assertEqual((sobre["emisor"], sobre["receptor"], sobre["seq"]), ("A", "B", 7))

    def test_otra_clave_no_abre_el_sobre(self):
        with self.assertRaises(ValueError):
            sobres.abrir(sobres.cerrar("A", "B", 1, config.MSG_VOTO, {}, CLAVE), OTRA_CLAVE)

    def test_cabecera_manipulada_se_rechaza(self):
        sobre = sobres.cerrar("A", "B", 1, config.MSG_VOTO, {}, CLAVE)
        for campo, valor in (("seq", 2), ("emisor", "C"), ("receptor", "C")):
            with self.assertRaises(ValueError):
                sobres.abrir(dict(sobre, **{campo: valor}), CLAVE)

    def test_sobre_mal_formado(self):
        with self.assertRaises(ValueError):
            sobres.abrir({"emisor": "A"}, CLAVE)

    def test_los_datos_no_viajan_en_claro(self):
        secreto = "TEXTO_QUE_NO_DEBE_VERSE"
        visible = json.dumps(sobres.cerrar("A", "B", 1, config.MSG_VOTO, {"r": secreto}, CLAVE))
        self.assertNotIn(secreto, visible)
        self.assertNotIn(config.MSG_VOTO, visible)


class TestMensajeriaEntidades(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        self.a, self.b = Entidad("A"), Entidad("B")
        self.admin = con_par(self.a, self.b)
        self.a.conectar(self.b)

    def test_enviar_y_recibir_en_los_dos_sentidos(self):
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {"valor": 5})
        self.assertEqual(self.b.descifrar_mensaje(sobre), (config.MSG_VOTO, {"valor": 5}))
        vuelta = self.b.cifrar_mensaje("A", config.MSG_CONFIRMACION, {"fila": 0})
        self.assertEqual(self.a.descifrar_mensaje(vuelta)[1], {"fila": 0})

    def test_seq_sube_por_cada_envio(self):
        self.assertEqual(self.a.cifrar_mensaje("B", config.MSG_VOTO, {})["seq"], 1)
        self.assertEqual(self.a.cifrar_mensaje("B", config.MSG_VOTO, {})["seq"], 2)

    def test_reenvio_se_rechaza(self):
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        self.b.descifrar_mensaje(sobre)
        with self.assertRaises(ValueError):
            self.b.descifrar_mensaje(sobre)

    def test_sobre_para_otro_receptor_se_rechaza(self):
        c = Entidad("C")
        self.admin.certificar(c)
        self.a.conectar(c)

        sobre = self.a.cifrar_mensaje("C", config.MSG_VOTO, {})
        with self.assertRaises(ValueError):
            self.b.descifrar_mensaje(sobre)

    def test_tipo_inesperado_se_rechaza(self):
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        with self.assertRaises(ValueError):
            self.b.descifrar_mensaje(sobre, config.MSG_PAPELETA)

    def test_cada_conversacion_acuerda_otra_clave_aes(self):
        primera = self.a._canales["B"]["clave"]
        self.a.conectar(self.b)
        self.assertNotEqual(self.a._canales["B"]["clave"], primera)
        self.assertEqual(self.a._canales["B"]["clave"], self.b._canales["A"]["clave"])

    def test_sin_canal_no_se_envia_ni_recibe(self):
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        self.a.desconectar(self.b)
        self.assertFalse(self.a.tiene_canal("B") or self.b.tiene_canal("A"))
        with self.assertRaises(RuntimeError):
            self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        with self.assertRaises(RuntimeError):
            self.b.descifrar_mensaje(sobre)

    def test_el_registro_solo_ve_el_acuerdo_kyber_y_cifrados(self):
        secreto = "TEXTO_QUE_NO_DEBE_VERSE"
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {"r": secreto})
        log = "\n".join(registro.leer_registro())
        clave = self.a._canales["B"]["clave"]
        self.assertIn(sobre["cifrado"], log)
        self.assertIn("| KYBER | kem=", log)
        self.assertNotIn(clave.hex(), log)
        self.assertNotIn(secreto, log)
        self.assertNotIn(config.MSG_VOTO, log)

    def test_un_solo_acuerdo_kyber_por_conversacion(self):
        for _ in range(5):
            self.b.descifrar_mensaje(self.a.cifrar_mensaje("B", config.MSG_VOTO, {}))
            self.a.descifrar_mensaje(self.b.cifrar_mensaje("A", config.MSG_CONFIRMACION, {}))
        lineas = registro.leer_registro()
        self.assertEqual(sum("| KYBER |" in l for l in lineas), 1)
        self.assertEqual(sum("| seq=" in l for l in lineas), 10)


class TestRegistro(ConDatosTemporales):

    def test_leer_registro_inexistente_devuelve_lista_vacia(self):
        self.assertEqual(registro.leer_registro(), [])

    def test_formato_de_linea_de_mensaje(self):
        registro.registrar_mensaje({"emisor": "A", "receptor": "B", "seq": 3, "cifrado": "QUJD"})
        partes = [p.strip() for p in registro.leer_registro()[0].split("|")]
        self.assertEqual(partes[1:], ["A -> B", "seq=3", "QUJD"])

    def test_formato_de_linea_de_acuerdo_y_evento(self):
        registro.registrar_acuerdo({"emisor": "A", "receptor": "B", "kem": "S0VN", "clave": "S0VZ"})
        registro.registrar_evento("Conversación A-B cerrada")
        acuerdo, evento = registro.leer_registro()
        self.assertEqual([p.strip() for p in acuerdo.split("|")][1:], ["A -> B", "KYBER", "kem=S0VN", "clave=S0VZ"])
        self.assertEqual([p.strip() for p in evento.split("|")][1:], ["EVENTO", "Conversación A-B cerrada"])

    def test_borrar_registro(self):
        registro.registrar_evento("algo")
        registro.borrar_registro()
        self.assertEqual(registro.leer_registro(), [])


if __name__ == "__main__":
    unittest.main()
