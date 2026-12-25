"""Pruebas de cripto/kyber.py y almacenamiento/claves_publicas.py, del administrador
como Entidad Certificadora, del acuerdo de la clave AES con Kyber al abrir cada
conversación, de las claves nuevas en cada votación, de la carpeta de la exposición
y de lo que enseñan las interfaces."""

import base64
import contextlib
import io
import json
import unittest

import config
from almacenamiento import claves_publicas
from cripto import aes, claves, kyber, sobres
from entidades.entidad import Entidad
from interfaz import consola, registro
from proceso import eventos
from proceso.votacion import DNI_INTRUSO, Votacion
from tests.apoyo import ConDatosTemporales, con_par, personas_de_prueba


class TestKyber(unittest.TestCase):

    def test_tamanos_ml_kem_768(self):
        publica, privada = kyber.generar_par()
        self.assertEqual(len(publica), config.KYBER_TAM_PUBLICA)
        self.assertEqual(len(privada), config.KYBER_TAM_PRIVADA)
        secreto, cifrado = kyber.encapsular(publica)
        self.assertEqual(len(secreto), config.AES_TAM_CLAVE)
        self.assertEqual(len(cifrado), config.KYBER_TAM_CIFRADO)

    def test_el_receptor_recupera_el_mismo_secreto(self):
        publica, privada = kyber.generar_par()
        secreto, cifrado = kyber.encapsular(publica)
        self.assertEqual(kyber.desencapsular(privada, cifrado), secreto)

    def test_otra_privada_obtiene_otro_secreto(self):
        publica, _ = kyber.generar_par()
        _, otra_privada = kyber.generar_par()
        secreto, cifrado = kyber.encapsular(publica)
        self.assertNotEqual(kyber.desencapsular(otra_privada, cifrado), secreto)

    def test_cada_encapsulado_es_distinto(self):
        publica, _ = kyber.generar_par()
        (s1, c1), (s2, c2) = kyber.encapsular(publica), kyber.encapsular(publica)
        self.assertNotEqual(s1, s2)
        self.assertNotEqual(c1, c2)

    def test_tamanos_incorrectos_lanzan_value_error(self):
        publica, privada = kyber.generar_par()
        _, cifrado = kyber.encapsular(publica)
        for mala in (b"", bytes(10), publica + b"x", "texto"):
            with self.assertRaises(ValueError):
                kyber.encapsular(mala)
        with self.assertRaises(ValueError):
            kyber.desencapsular(privada, cifrado[:-1])
        with self.assertRaises(ValueError):
            kyber.desencapsular(publica, cifrado)


class TestDirectorioClavesPublicas(ConDatosTemporales):

    def test_vacio_si_no_hay_fichero(self):
        self.assertEqual(claves_publicas.cargar(), {})

    def test_la_entidad_certificadora_publica_la_clave_de_cada_participante(self):
        a, b = Entidad("A"), Entidad("B")
        con_par(a, b)
        directorio = claves_publicas.cargar()
        self.assertEqual(set(directorio), {config.ENTIDAD_ADMIN, "A", "B"})
        self.assertEqual(claves_publicas.clave_publica("A"), a.clave_publica)
        self.assertEqual(claves_publicas.clave_publica("B"), b.clave_publica)
        self.assertTrue(config.RUTA_CLAVES_PUBLICAS.exists())

    def test_la_privada_no_esta_en_el_fichero_publico(self):
        a = Entidad("A")
        admin = con_par(a)
        texto = config.RUTA_CLAVES_PUBLICAS.read_text(encoding=config.CODIFICACION)
        self.assertNotIn(a._clave_privada.hex(), texto)
        self.assertNotIn(admin._clave_privada.hex(), texto)

    def test_solo_la_entidad_certificadora_publica_claves(self):
        publica, _ = kyber.generar_par()
        for quien in ("21234567R", config.ENTIDAD_RECOGIDA, config.ENTIDAD_SKGA):
            with self.assertRaises(PermissionError):
                claves_publicas.publicar(config.ENTIDAD_RECOGIDA, publica, quien)
        claves_publicas.publicar(config.ENTIDAD_RECOGIDA, publica, config.ENTIDAD_ADMIN)
        self.assertEqual(claves_publicas.clave_publica(config.ENTIDAD_RECOGIDA), publica)

    def test_clave_publica_mal_formada_se_rechaza(self):
        with self.assertRaises(ValueError):
            claves_publicas.publicar("A", b"corta", config.ENTIDAD_ADMIN)

    def test_entidad_sin_clave_lanza_key_error(self):
        with self.assertRaises(KeyError):
            claves_publicas.clave_publica("NADIE")

    def test_volver_a_certificar_sustituye_la_clave(self):
        admin = con_par()
        primera, segunda = Entidad("A"), Entidad("A")
        admin.certificar(primera)
        admin.certificar(segunda)
        self.assertNotEqual(primera.clave_publica, segunda.clave_publica)
        self.assertEqual(claves_publicas.clave_publica("A"), segunda.clave_publica)


class TestEntidadCertificadora(ConDatosTemporales):
    """El administrador crea el par de cada participante, se lo entrega y no lo guarda."""

    def setUp(self):
        super().setUp()
        self.vistos = []
        escucha = eventos.Escucha(lambda evento, datos: self.vistos.append((evento, datos)))
        escucha.__enter__()
        self.addCleanup(escucha.__exit__)

    def test_las_entidades_no_generan_sus_claves(self):
        a = Entidad("A")
        self.assertFalse(a.tiene_par())
        self.assertIsNone(a.clave_publica)
        self.assertEqual(claves_publicas.cargar(), {})
        self.assertFalse(config.DIR_CLAVES_KYBER.exists())

    def test_el_administrador_crea_y_entrega_el_par(self):
        a = Entidad("A")
        con_par(a)
        self.assertTrue(a.tiene_par())
        self.assertEqual(len(a.clave_publica), config.KYBER_TAM_PUBLICA)
        self.assertEqual(len(a._clave_privada), config.KYBER_TAM_PRIVADA)
        self.assertEqual(claves_publicas.clave_publica("A"), a.clave_publica)
        self.assertEqual(claves_publicas.cargar_exposicion()["A"]["privada"], a._clave_privada.hex())

    def test_el_par_entregado_es_un_par_kyber_valido(self):
        a = Entidad("A")
        con_par(a)
        secreto, kem = kyber.encapsular(a.clave_publica)
        self.assertEqual(kyber.desencapsular(a._clave_privada, kem), secreto)

    def test_el_administrador_solo_guarda_su_pareja(self):
        a, b = Entidad("A"), Entidad("B")
        admin = con_par(a, b)
        self.assertTrue(admin.tiene_par())
        ajenas = (a.clave_publica, a._clave_privada, b.clave_publica, b._clave_privada)
        for valor in vars(admin).values():
            self.assertNotIn(valor, ajenas)
        self.assertEqual(set(vars(admin)), {"entidad", "_canales", "clave_publica", "_clave_privada"})
        self.assertEqual(claves_publicas.clave_publica(config.ENTIDAD_ADMIN), admin.clave_publica)

    def test_cada_participante_recibe_un_par_distinto(self):
        a, b = Entidad("A"), Entidad("B")
        admin = con_par(a, b)
        self.assertEqual(len({a._clave_privada, b._clave_privada, admin._clave_privada}), 3)

    def test_solo_la_entidad_certificadora_entrega_pares(self):
        publica, privada = kyber.generar_par()
        a = Entidad("A")
        for quien in ("B", config.ENTIDAD_RECOGIDA):
            with self.assertRaises(PermissionError):
                a.recibir_par(publica, privada, quien)
        self.assertFalse(a.tiene_par())

    def test_orden_de_la_emision_de_un_par(self):
        admin = con_par()
        self.vistos.clear()
        admin.certificar(Entidad("A"))
        self.assertEqual([ev for ev, _ in self.vistos], [
            eventos.PAR_GENERADO, eventos.CLAVE_PUBLICADA, eventos.PAR_ENTREGADO,
            eventos.PAR_GUARDADO, eventos.PAR_OLVIDADO])
        self.assertTrue(all(d["certificadora"] == config.ENTIDAD_ADMIN for _, d in self.vistos))

    def test_la_votacion_certifica_a_todos_los_participantes(self):
        personas = personas_de_prueba(3)
        Votacion(personas).ejecutar(config.OPCION_SI)
        certificados = [d["entidad"] for ev, d in self.vistos if ev == eventos.PAR_ENTREGADO]
        fijas = [config.ENTIDAD_SKGA, config.ENTIDAD_RECOGIDA, config.ENTIDAD_RECUENTO]
        self.assertEqual(certificados, fijas + [p["dni"] for p in personas])
        propio, = [d for ev, d in self.vistos if ev == eventos.PAR_GENERADO and d["propio"]]
        self.assertEqual(propio["entidad"], config.ENTIDAD_ADMIN)

    def test_no_se_emite_par_a_quien_no_esta_en_el_censo(self):
        votacion = Votacion(personas_de_prueba())
        votacion.preparar()
        intento = votacion.votar(DNI_INTRUSO, config.OPCION_SI, "Intruso")
        self.assertFalse(intento["aceptado"])
        self.assertEqual(intento["motivo"], config.MOTIVO_FUERA_CENSO)
        self.assertNotIn(DNI_INTRUSO, claves_publicas.cargar())
        denegado, = [d for ev, d in self.vistos if ev == eventos.CERTIFICADO_DENEGADO]
        self.assertEqual(denegado["entidad"], DNI_INTRUSO)

    def test_ninguna_clave_privada_pasa_por_la_red(self):
        Votacion(personas_de_prueba(3)).ejecutar(config.OPCION_NO)
        red = "\n".join(registro.leer_registro())
        self.assertIn("Entidad Certificadora", red)
        for par in claves_publicas.cargar_exposicion().values():
            self.assertNotIn(par["privada"][:64], red)


class TestCarpetaExposicion(ConDatosTemporales):
    """datos/claves_kyber/: públicas y privadas legibles para la exposición."""

    def test_cada_entidad_deja_su_par_legible(self):
        a = Entidad("A")
        con_par(a)
        pares = claves_publicas.cargar_exposicion()
        self.assertEqual(pares["A"], {"publica": a.clave_publica.hex(), "privada": a._clave_privada.hex()})
        texto = claves_publicas.ruta_privada("A").read_text(encoding=config.CODIFICACION)
        self.assertIn("SOLO PARA LA EXPOSICIÓN", texto)
        self.assertIn(f"{config.KYBER_TAM_PRIVADA} bytes", texto)

    def test_solo_la_propia_entidad_exporta_su_par(self):
        publica, privada = kyber.generar_par()
        with self.assertRaises(PermissionError):
            claves_publicas.exportar_par("A", publica, privada, "B")

    def test_el_programa_no_lee_la_privada_del_disco(self):
        """Aunque alguien cambie el fichero de la privada, la entidad sigue usando la de su memoria."""
        a, b = Entidad("A"), Entidad("B")
        con_par(a, b)
        claves_publicas.ruta_privada("B").write_text("00" * config.KYBER_TAM_PRIVADA, encoding=config.CODIFICACION)
        a.conectar(b)
        self.assertEqual(b.descifrar_mensaje(a.cifrar_mensaje("B", config.MSG_VOTO, {"x": 1}))[1], {"x": 1})

    def test_vaciar_borra_tambien_la_carpeta(self):
        con_par(Entidad("A"))
        claves_publicas.vaciar(config.ENTIDAD_ADMIN)
        self.assertFalse(config.DIR_CLAVES_KYBER.exists())
        self.assertEqual(claves_publicas.cargar(), {})


class TestConversacionKyber(ConDatosTemporales):
    """Kyber solo al abrir la conversación; luego todo con AES."""

    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = Entidad("A"), Entidad("B"), Entidad("C")
        con_par(self.a, self.b, self.c)

    def test_al_conectar_los_dos_tienen_la_misma_clave_aes(self):
        self.a.conectar(self.b)
        self.assertEqual(self.a._canales["B"]["clave"], self.b._canales["A"]["clave"])
        self.assertEqual(len(self.a._canales["B"]["clave"]), config.AES_TAM_CLAVE)

    def test_los_mensajes_no_llevan_nada_de_kyber(self):
        self.a.conectar(self.b)
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        self.assertEqual(set(sobre), set(sobres.CAMPOS_SOBRE))
        self.assertEqual(json.loads(aes.descifrar(sobre["cifrado"], self.b._canales["A"]["clave"],
                                                  sobres.cabecera("A", "B", 1))),
                         {"datos": {}, "tipo": config.MSG_VOTO})

    def test_un_tercero_no_puede_abrir_los_mensajes(self):
        self.a.conectar(self.b)
        self.a.conectar(self.c)
        sobre = self.a.cifrar_mensaje("B", config.MSG_VOTO, {})
        with self.assertRaises(ValueError):
            sobres.abrir(sobre, self.c._canales["A"]["clave"])

    def test_el_acuerdo_va_dirigido_a_quien_acepta(self):
        _, acuerdo = sobres.acordar_clave("A", "B", self.b.clave_publica)
        with self.assertRaises(ValueError):
            self.c.aceptar_conexion(acuerdo)

    def test_sin_clave_publica_del_otro_no_se_conecta(self):
        claves_publicas.comun.escribir_json(config.RUTA_CLAVES_PUBLICAS, {})
        with self.assertRaises(KeyError):
            self.a.conectar(self.b)

    def test_publica_suplantada_en_el_directorio_no_se_acuerda_la_clave(self):
        """Si alguien cambia la pública de B en el fichero, B no puede recuperar la clave (se detecta)."""
        falsa, _ = kyber.generar_par()
        directorio = claves_publicas.cargar()
        directorio["B"] = falsa.hex()
        claves_publicas.comun.escribir_json(config.RUTA_CLAVES_PUBLICAS, directorio)
        with self.assertRaises(ValueError):
            self.a.conectar(self.b)

    def test_ya_no_hay_diffie_hellman(self):
        for nombre in ("DH_P", "DH_G", "DH_BITS_PRIVADO", "DH_TAM_SECRETO"):
            self.assertFalse(hasattr(config, nombre))
        for nombre in ("generar_privado_dh", "calcular_publico_dh", "calcular_secreto_dh", "derivar_clave_canal"):
            self.assertFalse(hasattr(claves, nombre))


class TestEventosKyber(ConDatosTemporales):
    """Lo que la lógica cuenta a las interfaces para enseñar el proceso Kyber."""

    def setUp(self):
        super().setUp()
        self.vistos = []
        self.escucha = eventos.Escucha(lambda evento, datos: self.vistos.append((evento, datos)))
        self.escucha.__enter__()
        self.addCleanup(self.escucha.__exit__)

    def de_tipo(self, tipo):
        return [d for ev, d in self.vistos if ev == tipo]

    def test_orden_y_coherencia_de_una_conversacion(self):
        a, b = Entidad("A"), Entidad("B")
        con_par(a, b)
        self.vistos.clear()
        a.conectar(b)
        for _ in range(3):
            b.descifrar_mensaje(a.cifrar_mensaje("B", config.MSG_VOTO, {"valor": 7}))
        orden = [ev for ev, _ in self.vistos]
        self.assertEqual(orden[:4], [eventos.KYBER_CONSULTA, eventos.KYBER_CIFRADO, eventos.KYBER_DESCIFRADO,
                                     eventos.CANAL_ABIERTO])
        self.assertEqual(orden[4:], [eventos.MENSAJE_ENVIADO, eventos.MENSAJE_RECIBIDO] * 3)
        consulta, = self.de_tipo(eventos.KYBER_CONSULTA)
        cifrado, = self.de_tipo(eventos.KYBER_CIFRADO)
        descifrado, = self.de_tipo(eventos.KYBER_DESCIFRADO)
        self.assertEqual(consulta["publica"], b.clave_publica.hex())
        self.assertEqual(cifrado["clave_aes"], descifrado["clave_aes"])
        self.assertEqual(cifrado["secreto"], descifrado["secreto"])
        self.assertEqual(descifrado["privada"], b._clave_privada.hex())
        self.assertEqual(cifrado["clave_aes"], a._canales["B"]["clave"].hex())

    def test_ni_la_clave_aes_ni_el_secreto_viajan(self):
        a, b = Entidad("A"), Entidad("B")
        con_par(a, b)
        a.conectar(b)
        sobre = a.cifrar_mensaje("B", config.MSG_VOTO, {})
        cifrado, = self.de_tipo(eventos.KYBER_CIFRADO)
        visible = json.dumps(sobre) + "\n".join(registro.leer_registro())
        self.assertNotIn(cifrado["clave_aes"], visible)
        self.assertNotIn(cifrado["secreto"], visible)

    def test_la_votacion_empieza_con_claves_nuevas(self):
        claves_publicas.comun.escribir_json(config.RUTA_CLAVES_PUBLICAS, {"VIEJA": "00"})
        votacion = Votacion(personas_de_prueba())
        antes = {e.entidad: e.clave_publica for e in (votacion.admin, votacion.skga, votacion.recogida,
                                                      votacion.recuento)}
        self.vistos.clear()
        votacion.preparar()
        fijas = [config.ENTIDAD_ADMIN, config.ENTIDAD_SKGA, config.ENTIDAD_RECOGIDA, config.ENTIDAD_RECUENTO]
        self.assertEqual(len(self.de_tipo(eventos.DIRECTORIO_VACIADO)), 1)
        self.assertEqual([d["entidad"] for d in self.de_tipo(eventos.CLAVE_PUBLICADA)], fijas)
        directorio, = self.de_tipo(eventos.DIRECTORIO_CLAVES)
        self.assertEqual(list(directorio["directorio"]), fijas)
        self.assertNotIn("VIEJA", claves_publicas.cargar())
        for entidad in (votacion.admin, votacion.skga, votacion.recogida, votacion.recuento):
            self.assertNotEqual(entidad.clave_publica, antes[entidad.entidad])

    def test_dos_votaciones_seguidas_usan_claves_distintas(self):
        personas = personas_de_prueba(2)
        Votacion(personas).ejecutar(config.OPCION_SI)
        primera = claves_publicas.cargar_exposicion()
        Votacion(personas).ejecutar(config.OPCION_NO)
        segunda = claves_publicas.cargar_exposicion()
        self.assertEqual(set(primera), set(segunda))
        for entidad in primera:
            self.assertNotEqual(primera[entidad]["publica"], segunda[entidad]["publica"])
            self.assertNotEqual(primera[entidad]["privada"], segunda[entidad]["privada"])

    def test_cada_votante_recibe_su_par_al_votar(self):
        personas = personas_de_prueba()
        votacion = Votacion(personas)
        votacion.preparar()
        votacion.votar(personas[0]["dni"], config.OPCION_SI)
        self.assertIn(personas[0]["dni"], claves_publicas.cargar())
        self.assertIn(personas[0]["dni"], claves_publicas.cargar_exposicion())

    def test_solo_el_administrador_vacia_el_fichero(self):
        with self.assertRaises(PermissionError):
            claves_publicas.vaciar(config.ENTIDAD_RECOGIDA)


class TestTerminalKyber(ConDatosTemporales):
    """La terminal enseña las claves (también las privadas) y el acuerdo de la clave AES."""

    def test_la_narracion_muestra_el_proceso_kyber(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), consola.narrar():
            Votacion(personas_de_prueba(2)).ejecutar(config.OPCION_SI)
        texto = salida.getvalue()
        for trozo in ("claves_publicas.json", "Entidad Certificadora", "genera SU par Kyber",
                      "genera el par Kyber de", "entrega el par a", "guarda su par", "olvida el par de",
                      "genera el primo p", "privada", "K_AES =", "TEXTO PLANO",
                      "Kyber.Encapsular", "SU CLAVE PRIVADA", "Kyber.Desencapsular", "✔ la misma clave",
                      "sin volver a usar Kyber", "AES_K("):
            self.assertIn(trozo, texto)
        self.assertNotIn("Diffie", texto)

    def test_visor_de_claves_publicas_y_privadas(self):
        a = Entidad("A")
        con_par(a)

        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            consola.mostrar_claves_kyber(claves_publicas.cargar(), claves_publicas.cargar_exposicion())
        texto = salida.getvalue()
        self.assertIn('"A":', texto)
        self.assertIn(a._clave_privada.hex()[:10], texto)
        self.assertIn(f"{config.KYBER_TAM_PRIVADA} B", texto)


if __name__ == "__main__":
    unittest.main()
