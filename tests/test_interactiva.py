"""Pruebas de la votación manual en la terminal: pausa entre votos y reinicio desde cero."""

import contextlib
import io
from unittest import mock

import config
import main
from almacenamiento import censo, urna
from interfaz import registro
from proceso.votacion import Votacion
from tests.apoyo import ConDatosTemporales, personas_de_prueba


def teclear(*respuestas):
    """Simula lo que el usuario escribe en cada input() y oculta lo que se imprime."""
    pila = contextlib.ExitStack()
    pila.enter_context(mock.patch("builtins.input", side_effect=list(respuestas)))
    pila.enter_context(contextlib.redirect_stdout(io.StringIO()))
    return pila


class TestPausaEntreVotos(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        self.votacion = Votacion(personas_de_prueba())
        self.votacion.preparar()

    def test_enter_sigue_sin_mostrar_nada(self):
        with teclear(""), mock.patch.object(main.consola, "mostrar_censo") as ver_censo, \
                mock.patch.object(main.consola, "mostrar_urna") as ver_urna:
            main.pausa_entre_votos(self.votacion)
        ver_censo.assert_not_called()
        ver_urna.assert_not_called()
        self.assertFalse(self.votacion.terminada)

    def test_ver_censo_y_urna_y_despues_seguir(self):
        with teclear("c", "U", "u", ""), \
                mock.patch.object(main.consola, "mostrar_censo") as ver_censo, \
                mock.patch.object(main.consola, "mostrar_urna") as ver_urna:
            main.pausa_entre_votos(self.votacion)
        ver_censo.assert_called_once_with(censo.cargar_censo())
        self.assertEqual(ver_urna.call_count, 2)
        ver_urna.assert_called_with(urna.cargar_urna())
        self.assertFalse(self.votacion.terminada)

    def test_cero_termina_la_votacion(self):
        with teclear("0"):
            main.pausa_entre_votos(self.votacion)
        self.assertTrue(self.votacion.terminada)

    def test_opcion_no_valida_vuelve_a_preguntar(self):
        with teclear("x", "9", ""):
            main.pausa_entre_votos(self.votacion)
        self.assertFalse(self.votacion.terminada)


class TestVotacionInteractiva(ConDatosTemporales):

    def test_votar_mirar_censo_y_urna_y_terminar(self):
        """Pausa, vota el primero (Sí), mira censo y urna y termina en la siguiente pausa."""
        teclas = ["", "1", "1", "c", "u", "0"]
        with teclear(*teclas), \
                mock.patch.object(main.consola, "mostrar_censo") as ver_censo, \
                mock.patch.object(main.consola, "mostrar_urna") as ver_urna, \
                mock.patch.object(main.consola, "mostrar_resultados") as resultados:
            main.votacion_interactiva()

        marcados = [v for v in ver_censo.call_args.args[0]["votantes"] if v["marca"] is not None]
        self.assertEqual(len(marcados), 1, "El censo visto en la pausa tiene un votante marcado")
        self.assertEqual(len(ver_urna.call_args.args[0]["votos"]), 1, "La urna vista tiene un voto")
        totales = resultados.call_args.args[0]["totales"]
        self.assertEqual(totales[config.RESULTADO_SI], 1)
        self.assertEqual(totales[config.RESULTADO_ABSTENCION], config.NUM_VOTANTES - 1)


class TestCadaVotacionEmpiezaDeCero(ConDatosTemporales):

    def test_segunda_votacion_borra_censo_urna_comprobantes_y_registro(self):
        personas = personas_de_prueba()
        primera = Votacion(personas)
        primera.preparar()
        for persona in personas[:3]:
            self.assertTrue(primera.votar(persona["dni"], config.OPCION_SI)["aceptado"])
        primera.cerrar_y_recontar()
        self.assertIsNotNone(urna.cargar_urna()["resultado"])
        alfas_primera = urna.leer_fila_alfas()
        dnis_anteriores = {p["dni"] for p in personas[:3]}

        Votacion(personas).preparar()

        self.assertTrue(all(v["marca"] is None for v in censo.cargar_censo()["votantes"]))
        datos = urna.cargar_urna()
        self.assertEqual(datos["votos"], [])
        self.assertIsNone(datos["resultado"])
        self.assertNotEqual(datos["alfas"], alfas_primera, "Fila 1 nueva")
        self.assertEqual(list(config.DIR_COMPROBANTES.iterdir()), [])
        lineas = registro.leer_registro()
        self.assertFalse(any(dni in linea for linea in lineas for dni in dnis_anteriores),
                         "El registro de la votación anterior se ha borrado")
