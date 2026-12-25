"""Arranque en el navegador (Pyodide): la ventana de pygame dibuja en un <canvas>."""

import asyncio
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RAIZ, os.path.join(RAIZ, "web")]

import pygame

from interfaz.grafica import app as ventana
from interfaz.grafica import estilo
from puente_web import PuenteWeb

FUENTES = os.path.join(RAIZ, "web", "fuentes")


def _fuente(candidatas, negrita):
    """En el navegador no hay fuentes instaladas: se usan las que acompañan al juego."""
    mono = candidatas and "mono" in candidatas[0]
    return os.path.join(FUENTES, "mono.ttf" if mono else "negrita.ttf" if negrita else "normal.ttf")


estilo._ruta_fuente = _fuente
ventana.Puente = PuenteWeb


class AppWeb(ventana.App):
    """La misma ventana, sin botón de salir y cediendo el control al navegador en cada fotograma."""

    def __init__(self):
        # SCALED y RESIZABLE no tienen sentido en un canvas: del tamaño se encarga el CSS
        original = pygame.display.set_mode
        pygame.display.set_mode = lambda tam, *_: original(tam)
        super().__init__()
        self.botones_titulo.pop()

    def salir(self):
        self.al_titulo()

    def update(self, dt):
        # Se calcula el siguiente paso solo cuando la animación anterior ya se ha contado
        if self.puente and self.director and (not self.director.ocupado or self.papeleta):
            self.puente.avanzar()
        super().update(dt)

    async def bucle(self):
        while self.corriendo:
            dt = min(0.05, self.reloj.tick() / 1000)
            for evento in pygame.event.get():
                self.manejar(evento)
            self.update(dt)
            self.draw()
            await asyncio.sleep(1 / 60)


juego = None


async def jugar():
    global juego
    juego = AppWeb()
    await juego.bucle()
