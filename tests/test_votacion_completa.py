"""Pruebas de integración: las cuatro fases con las entidades y con el orquestador."""

import base64
import unittest
from unittest import mock

import config
from almacenamiento import censo, urna
from entidades.administrador import Administrador
from entidades.recogida import Recogida
from entidades.recuento import Recuento
from entidades.skga import SKGA
from entidades.votante import Votante
from interfaz import registro
from proceso import eventos
from proceso.votacion import DNI_INTRUSO, Votacion, VotacionTerminada, eleccion_de_ejemplo
from tests.apoyo import ConDatosTemporales, personas_de_prueba

SI, NO = config.OPCION_SI, config.OPCION_NO
NULO, ABST = config.OPCION_NULO, config.OPCION_ABSTENCION

OPCIONES_EJEMPLO = [SI, NO, SI, SI, NULO, NO, SI, ABST, NO, SI]
TOTALES_EJEMPLO = {"SI": 5, "NO": 3, "ABSTENCION": 1, "NULO": 1}
RESULTADO_DE = {SI: config.RESULTADO_SI, NO: config.RESULTADO_NO,
                NULO: config.RESULTADO_NULO, ABST: config.RESULTADO_ABSTENCION}


class TestVotacionCompleta(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        self.personas = personas_de_prueba()
        self.admin = Administrador()
        self.skga = SKGA()
        self.recogida = Recogida()
        self.recuento = Recuento()
        self.admin.iniciar_votacion(self.personas, self.skga, self.recogida, self.recuento)
        self.votantes = [Votante(p["dni"], p["nombre"]) for p in self.personas]
        for votante in self.votantes:
            self.admin.certificar(votante)

    def votar_todos(self, opciones, votantes=None):
        for votante, opcion in zip(self.votantes if votantes is None else votantes, opciones):
            self.assertTrue(votante.votar(self.recogida, opcion), votante.motivo)

    def recontar(self):
        self.admin.ordenar_cierre(self.recogida, self.recuento)
        return self.recuento.ejecutar()

    def test_preparacion_deja_la_urna_lista(self):
        datos = urna.cargar_urna()
        self.assertEqual(len(set(datos["alfas"])), config.NUM_COLUMNAS)
        self.assertEqual(len(set(datos["control"])), config.NUM_COLUMNAS, "Cada E_Kb(0) lleva su nonce")
        self.assertEqual(datos["votos"], [])
        self.assertIsNone(datos["resultado"])
        self.assertTrue(config.RUTA_OPCIONES.is_file())
        self.assertEqual(len(censo.cargar_censo()["votantes"]), config.NUM_VOTANTES)

    def test_solo_la_recogida_tiene_kb_durante_la_votacion(self):
        self.assertIsNone(self.skga.kb)
        self.assertIsNone(self.recuento.kb)
        self.assertIsNotNone(self.recogida.kb)

    def test_la_fila_2_inicial_cifra_ceros_con_la_kb_de_la_recogida(self):
        from cripto import aes
        for m, celda in enumerate(urna.leer_fila_control()):
            aad = config.AAD_FILA_CONTROL.format(columna=m).encode()
            self.assertEqual(aes.descifrar_entero(celda, self.recogida.kb, aad), 0)

    def test_un_voto_aparece_en_la_urna(self):
        self.assertTrue(self.votantes[0].votar(self.recogida, SI))
        self.assertEqual(len(urna.leer_filas_voto()), 1)
        self.assertTrue(censo.ya_voto(self.votantes[0].dni))
        self.assertTrue(self.votantes[0].verificar_fila())

    def test_segundo_voto_del_mismo_dni_se_rechaza(self):
        self.assertTrue(self.votantes[0].votar(self.recogida, SI))
        self.assertFalse(self.votantes[0].votar(self.recogida, NO))
        self.assertEqual(self.votantes[0].motivo, config.MOTIVO_YA_VOTO)
        self.assertEqual(len(urna.leer_filas_voto()), 1)

    def test_dni_fuera_del_censo_se_rechaza(self):
        intruso = Votante(DNI_INTRUSO, "Intruso")
        self.assertFalse(intruso.votar(self.recogida, SI))
        self.assertEqual(intruso.motivo, config.MOTIVO_FUERA_CENSO)
        self.assertEqual(urna.leer_filas_voto(), [])

    def test_voto_sin_papeleta_se_rechaza(self):
        votante = self.votantes[0]
        votante.conectar(self.recogida)
        self.assertIsNone(votante.enviar_voto(self.recogida, 123))
        self.assertEqual(votante.motivo, config.MOTIVO_SIN_PAPELETA)

    def test_segunda_peticion_con_papeleta_pendiente_se_rechaza(self):
        votante = self.votantes[0]
        votante.conectar(self.recogida)
        self.assertIsNotNone(votante.pedir_papeleta(self.recogida))
        self.assertIsNone(votante.pedir_papeleta(self.recogida))
        self.assertEqual(votante.motivo, config.MOTIVO_PENDIENTE)

    def test_papeleta_caduca_al_cerrar_el_canal(self):
        """Si el votante se va sin votar, puede volver y votar después."""
        votante = self.votantes[0]
        with self.assertRaises(ValueError):
            votante.votar(self.recogida, 5)
        self.assertEqual(self.recogida.pendientes, {})
        self.assertTrue(votante.votar(self.recogida, SI))

    def test_eleccion_como_funcion_recibe_la_papeleta_resuelta(self):
        vistas = []

        def eleccion(votante, papeleta):
            vistas.append(papeleta)
            return NO

        self.assertTrue(self.votantes[0].votar(self.recogida, eleccion))
        self.assertEqual(set(vistas[0]), {"h", "alfa_h", "p_alfa_h", "grado"})
        self.assertEqual(vistas[0]["grado"], config.GRADO_POLINOMIO)

    def test_columnas_no_se_repiten(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        columnas = [censo.cargar_comprobante(v.dni)["h"] for v in self.votantes]
        self.assertEqual(sorted(columnas), list(range(config.NUM_COLUMNAS)))

    def test_sin_columnas_libres(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        with self.assertRaises(RuntimeError):
            self.recogida.elegir_columna()

    def test_cada_votante_encuentra_su_fila(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        for votante in self.votantes:
            self.assertTrue(votante.verificar_fila(), votante.dni)

    def test_fila_manipulada_no_se_verifica(self):
        self.votantes[0].votar(self.recogida, SI)
        datos = urna.cargar_urna()
        datos["votos"][0][0] = (datos["votos"][0][0] + 1) % urna.primo_publicado()

        urna.guardar_urna(datos, config.ENTIDAD_RECOGIDA)
        self.assertFalse(self.votantes[0].verificar_fila())

    def test_fila_2_y_marcas_van_cifradas(self):
        antes = urna.leer_fila_control()
        self.votar_todos(OPCIONES_EJEMPLO[:3])
        despues = urna.leer_fila_control()
        self.assertTrue(all(a != d for a, d in zip(antes, despues)), "Toda la fila 2 se recifra")
        for celda in despues:
            base64.b64decode(celda, validate=True)
        for votante in self.votantes[:3]:
            marca = censo.leer_marca(votante.dni)
            self.assertNotEqual(marca, str(censo.cargar_comprobante(votante.dni)["h"]))
            base64.b64decode(marca, validate=True)

    def test_operacion_atomica_deshace_si_falla_el_censo(self):
        urna_antes = urna.cargar_urna()
        with mock.patch.object(censo, "guardar_censo", side_effect=[OSError("disco lleno"), None]):
            self.assertFalse(self.votantes[0].votar(self.recogida, SI))
        self.assertEqual(self.votantes[0].motivo, config.MOTIVO_ERROR_REGISTRO)
        self.assertEqual(urna.cargar_urna(), urna_antes)
        self.assertFalse(censo.ya_voto(self.votantes[0].dni))

    def test_urna_cerrada_rechaza_votos(self):
        self.recogida.terminar()
        self.assertFalse(self.votantes[0].votar(self.recogida, SI))
        self.assertEqual(self.votantes[0].motivo, config.MOTIVO_URNA_CERRADA)

    def test_solo_el_admin_da_ordenes_y_solo_el_skga_entrega_kb(self):
        otro = Votante(self.personas[0]["dni"], "x")
        otro.conectar(self.recogida)
        with self.assertRaises(PermissionError):
            self.recogida.recibir_orden(otro.cifrar_mensaje(config.ENTIDAD_RECOGIDA, config.MSG_CERRAR, {"motivo": ""}))
        with self.assertRaises(PermissionError):
            self.recogida.recibir_kb(otro.cifrar_mensaje(config.ENTIDAD_RECOGIDA, config.MSG_CLAVE_KB, {"kb": "00" * 32}))

    def test_resultado_conocido(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        resultado = self.recontar()
        self.assertEqual(resultado["totales"], TOTALES_EJEMPLO)
        self.assertEqual(urna.cargar_urna()["resultado"], resultado)

    def test_cada_columna_da_el_voto_de_su_votante(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        resultado = self.recontar()
        for votante, opcion in zip(self.votantes, OPCIONES_EJEMPLO):
            h = censo.cargar_comprobante(votante.dni)["h"]
            self.assertEqual(resultado["columnas"][h], RESULTADO_DE[opcion])

    def test_columna_sin_votante_es_abstencion(self):
        self.votar_todos([SI] * 9, self.votantes[:9])
        self.assertEqual(self.recontar()["totales"], {"SI": 9, "NO": 0, "ABSTENCION": 1, "NULO": 0})

    def test_kb_pasa_de_la_recogida_al_recuento_y_todos_la_olvidan(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        self.admin.ordenar_cierre(self.recogida, self.recuento)
        self.assertIsNone(self.recogida.kb)
        self.assertIsNotNone(self.recuento.kb)
        self.recuento.ejecutar()
        self.assertIsNone(self.recuento.kb)

    def test_recuento_sin_kb_falla(self):
        with self.assertRaises(RuntimeError):
            self.recuento.ejecutar()

    def test_reinicio_de_la_recogida_no_repite_columnas(self):
        self.votar_todos(OPCIONES_EJEMPLO[:4], self.votantes[:4])
        self.admin.reiniciar(self.recogida, "Caída simulada")
        self.assertFalse(self.votantes[0].votar(self.recogida, SI))
        self.votar_todos(OPCIONES_EJEMPLO[4:], self.votantes[4:])
        columnas = [censo.cargar_comprobante(v.dni)["h"] for v in self.votantes]
        self.assertEqual(sorted(columnas), list(range(config.NUM_COLUMNAS)))
        self.assertEqual(self.recontar()["totales"], TOTALES_EJEMPLO)

    def test_registro_solo_contiene_mensajes_cifrados(self):
        self.votar_todos(OPCIONES_EJEMPLO)
        self.recontar()
        lineas = registro.leer_registro()
        mensajes = [l for l in lineas if "| seq=" in l]
        self.assertTrue(mensajes)
        visible = []
        for linea in lineas:
            if linea in mensajes:
                fecha, ruta, seq, cifrado = [p.strip() for p in linea.split("|")]
                base64.b64decode(cifrado, validate=True)
                visible.append(" | ".join([fecha, ruta, seq]))
            elif "| KYBER |" in linea:
                visible.append(" | ".join(linea.split(" | ")[:3]))
            else:
                visible.append(linea)
        visible = "\n".join(visible)
        tipos = [v for n, v in vars(config).items() if n.startswith("MSG_")]
        for palabra in tipos + ['"datos"', '"tipo"', "coeficientes", '"kb"', "valor"]:
            self.assertNotIn(palabra, visible)


class TestOrquestador(ConDatosTemporales):
    """La lógica que usan la consola y la ventana gráfica."""

    def setUp(self):
        super().setUp()
        self.registrados = []
        escucha = eventos.Escucha(lambda e, d: self.registrados.append((e, d)))
        escucha.__enter__()
        self.addCleanup(escucha.__exit__)

    def test_votacion_completa_con_lista_del_proyecto(self):
        votacion = Votacion()
        resultado = votacion.ejecutar(eleccion_de_ejemplo(personas_de_prueba()))
        self.assertEqual(sum(resultado["totales"].values()), config.NUM_COLUMNAS)
        votacion = Votacion()
        votacion.preparar()
        resultado = votacion.ejecutar(eleccion_de_ejemplo(votacion.personas), fraude=True)
        self.assertEqual(resultado["totales"], TOTALES_EJEMPLO)

    def test_intentos_de_fraude_se_rechazan(self):
        votacion = Votacion(personas_de_prueba())
        votacion.preparar()
        votacion.votar_todos(SI)
        intentos = votacion.intentos_de_fraude()
        self.assertEqual([i["motivo"] for i in intentos], [config.MOTIVO_FUERA_CENSO, config.MOTIVO_YA_VOTO])
        self.assertEqual(votacion.cerrar_y_recontar()["totales"]["SI"], config.NUM_VOTANTES)

    def test_eventos_en_orden_de_fases(self):
        Votacion(personas_de_prueba()).ejecutar(SI)
        fases = [d["numero"] for e, d in self.registrados if e == eventos.FASE]
        self.assertEqual(fases, [1, 2, 3, 4])
        tipos = [e for e, _ in self.registrados]
        self.assertEqual(tipos.count(eventos.CENSO_INSCRITO), config.NUM_VOTANTES)
        self.assertEqual(tipos.count(eventos.VOTO_REGISTRADO), config.NUM_VOTANTES)
        self.assertLess(tipos.index(eventos.KB_GENERADA), tipos.index(eventos.URNA_CREADA))
        self.assertLess(tipos.index(eventos.URNA_CREADA), tipos.index(eventos.KB_RECIBIDA))
        self.assertEqual(tipos[-1], eventos.RESULTADO)

    def test_cada_mensaje_enviado_se_recibe_descifrado(self):
        Votacion(personas_de_prueba()).ejecutar(NO)
        enviados = [(d["sobre"]["emisor"], d["sobre"]["seq"]) for e, d in self.registrados
                    if e == eventos.MENSAJE_ENVIADO]
        recibidos = [(d["emisor"], d["seq"]) for e, d in self.registrados if e == eventos.MENSAJE_RECIBIDO]
        self.assertEqual(enviados, recibidos)

    def test_el_bus_entrega_copias(self):
        Votacion(personas_de_prueba()).ejecutar(SI)
        datos = next(d for e, d in self.registrados if e == eventos.URNA_CREADA)
        datos["alfas"].clear()
        self.assertEqual(len(urna.leer_fila_alfas()), config.NUM_COLUMNAS)


    def test_terminar_entre_votantes(self):
        votacion = Votacion(personas_de_prueba())
        votacion.preparar()

        def eleccion(votante, _papeleta):
            if votante.dni == votacion.personas[2]["dni"]:
                votacion.terminar()
            return SI
        resumenes = votacion.votar_todos(eleccion)
        self.assertEqual(len(resumenes), 3, "Tras terminar no entra nadie más")
        self.assertEqual(votacion.intentos_de_fraude(), [])
        resultado = votacion.cerrar_y_recontar()
        self.assertEqual(resultado["totales"]["SI"], 3)
        self.assertEqual(resultado["totales"]["ABSTENCION"], config.NUM_COLUMNAS - 3)
        aviso = next(d for e, d in self.registrados if e == eventos.VOTACION_TERMINADA)
        self.assertEqual(aviso["sin_votar"], config.NUM_VOTANTES - 3)

    def test_terminar_con_la_papeleta_en_la_mano(self):
        votacion = Votacion(personas_de_prueba())
        votacion.preparar()

        def eleccion(votante, _papeleta):
            if votante.dni == votacion.personas[1]["dni"]:
                raise VotacionTerminada()
            return NO
        resumenes = votacion.votar_todos(eleccion)
        self.assertEqual([r["aceptado"] for r in resumenes], [True, False])
        self.assertEqual(resumenes[1]["motivo"], config.MOTIVO_VOTACION_TERMINADA)
        self.assertTrue(votacion.terminada)
        self.assertEqual(votacion.recogida.pendientes, {}, "Su papeleta sin usar se descarta")
        self.assertEqual(len(urna.leer_filas_voto()), 1)
        resultado = votacion.cerrar_y_recontar()
        self.assertEqual(resultado["totales"], {"SI": 0, "NO": 1, "ABSTENCION": config.NUM_COLUMNAS - 1, "NULO": 0})

    def test_terminar_antes_de_que_vote_nadie(self):
        votacion = Votacion(personas_de_prueba())
        votacion.preparar()
        votacion.terminar()
        self.assertEqual(votacion.votar_todos(SI), [])
        self.assertEqual(votacion.cerrar_y_recontar()["totales"]["ABSTENCION"], config.NUM_COLUMNAS)


if __name__ == "__main__":
    unittest.main()
