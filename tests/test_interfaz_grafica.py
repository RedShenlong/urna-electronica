"""Prueba de humo de la ventana gráfica sin pantalla (SDL dummy).

Comprueba que la ventana reproduce de principio a fin la misma votación que la
consola y que el resultado que muestra es el de la lógica común.
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

try:
    import pygame
except ImportError:
    pygame = None

import config
from tests.apoyo import ConDatosTemporales

TOTALES_EJEMPLO = {"SI": 5, "NO": 3, "ABSTENCION": 1, "NULO": 1}


@unittest.skipIf(pygame is None, "pygame-ce no está instalado")
class TestVentana(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        from interfaz.grafica.app import App
        self.app = App()
        self.addCleanup(pygame.quit)
        self.addCleanup(self.app._detener)

    def avanzar(self, segundos, paso=0.25, dibujar_cada=6):
        """Avanza el tiempo simulado dibujando de vez en cuando."""
        for i in range(int(segundos / paso)):
            self.app.update(paso)
            if i % dibujar_cada == 0:
                self.app.draw()
            if self.app.final or self.app.error:
                break

    def esperar_hilo(self):
        """Espera a que la lógica del hilo termine."""
        self.app.puente._hilo.join(timeout=30)

    def test_demo_automatica_llega_al_resultado_del_enunciado(self):
        self.app.iniciar(True)
        self.esperar_hilo()
        self.avanzar(900)
        self.assertIsNone(self.app.error)
        self.assertIsNotNone(self.app.final)
        self.assertEqual(self.app.final["resultado"]["totales"], TOTALES_EJEMPLO)
        self.assertEqual(self.app.escena.fase, 4)
        kyber = self.app.escena.paneles["kyber"]
        # 4 entidades fijas + los votantes; el intruso no recibe par de la Entidad Certificadora
        self.assertEqual(len(kyber.directorio), config.NUM_VOTANTES + 4)
        self.assertEqual(max(kyber.pasos), 9)
        self.assertTrue(all("privada" in fila for fila in kyber.directorio.values()))

    def test_la_papeleta_entrega_la_opcion_del_usuario(self):
        self.app.iniciar(False)
        for _ in range(4000):
            self.avanzar(0.5, dibujar_cada=1)
            if self.app.papeleta:
                break
        self.assertIsNotNone(self.app.papeleta, "La ventana debe pedir la papeleta")
        evento = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, mod=0, unicode="2", scancode=0)
        self.app.manejar(evento)
        for _ in range(100):
            self.avanzar(0.5, paso=0.1)
            if self.app.escena.paneles["votante"].opcion is not None:
                break
        self.assertEqual(self.app.escena.paneles["votante"].opcion, config.OPCION_NO)
        tecla_a = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a, mod=0, unicode="a", scancode=0)
        for _ in range(4000):
            self.avanzar(0.5, dibujar_cada=1)
            if self.app.papeleta and not self.app.papeleta.terminada:
                self.app.manejar(tecla_a)
            if not self.app.puente._hilo.is_alive():
                break
        self.esperar_hilo()
        self.avanzar(900)
        self.assertIsNotNone(self.app.final)
        self.assertEqual(sum(self.app.final["resultado"]["totales"].values()), config.NUM_COLUMNAS)

    def test_volver_al_menu_cancela_la_votacion(self):
        self.app.iniciar(False)
        self.avanzar(5)
        hilo = self.app.puente._hilo
        self.app.al_titulo()
        self.assertFalse(hilo.is_alive())
        self.assertEqual(self.app.estado, "titulo")


    def test_terminar_desde_la_papeleta_pasa_al_recuento(self):
        self.app.iniciar(False)
        for _ in range(4000):
            self.avanzar(0.5, dibujar_cada=1)
            if self.app.papeleta:
                break
        self.assertTrue(self.app.puente.puede_terminar)
        tecla_t = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t, mod=0, unicode="t", scancode=0)
        self.app.manejar(tecla_t)
        self.esperar_hilo()
        self.avanzar(900)
        self.assertIsNone(self.app.error)
        self.assertIsNotNone(self.app.final)
        self.assertEqual(self.app.final["resultado"]["totales"]["ABSTENCION"], config.NUM_COLUMNAS)


if __name__ == "__main__":
    unittest.main()
