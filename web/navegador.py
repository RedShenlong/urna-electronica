"""Arranque en el navegador (Pyodide): la ventana de pygame dibuja en un <canvas>."""

import asyncio
import os
import sys
import time
from collections import OrderedDict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RAIZ, os.path.join(RAIZ, "web")]

import pygame

from interfaz.grafica import app as ventana
from interfaz.grafica import escena, estilo
from puente_web import PuenteWeb

FUENTES = os.path.join(RAIZ, "web", "fuentes")


def _fuente(candidatas, negrita):
    """En el navegador no hay fuentes instaladas: se usan las que acompañan al juego."""
    mono = candidatas and "mono" in candidatas[0]
    return os.path.join(FUENTES, "mono.ttf" if mono else "negrita.ttf" if negrita else "normal.ttf")


estilo._ruta_fuente = _fuente
ventana.Puente = PuenteWeb


# --- Dibujar menos: en WebAssembly cada fotograma cuesta unas ocho veces más ---

_marcos = OrderedDict()


def _panel(destino, rect, color=estilo.PANEL, borde=estilo.BORDE, radio=14, alfa=235, grosor=1):
    """Igual que ``estilo.panel``, pero guarda los marcos ya dibujados."""
    rect = pygame.Rect(rect)
    if rect.w <= 0 or rect.h <= 0:
        return
    clave = (rect.size, tuple(color), borde and tuple(borde), radio, int(alfa) // 5, grosor)
    marco = _marcos.get(clave)
    if marco is None:
        marco = pygame.Surface(rect.size, pygame.SRCALPHA)
        _panel_original(marco, marco.get_rect(), color, borde, radio, alfa, grosor)
        _marcos[clave] = marco
        if len(_marcos) > 300:
            _marcos.popitem(last=False)
    else:
        _marcos.move_to_end(clave)
    destino.blit(marco, rect)


_panel_original, estilo.panel = estilo.panel, _panel


class _Captura:
    """Recibe la capa que un panel pega en pantalla, para poder reutilizarla."""

    capa = None

    def blit(self, capa, _rect):
        self.capa = capa


def _con_capa(original):
    """Los paneles grandes se redibujan unas 10 veces por segundo; entre medias se repite su capa."""

    def draw(self, s, t):
        if self.alfa.v < 0.02:
            self._capa = None
            return
        rect, ahora = self.rect, time.perf_counter()
        capa = getattr(self, "_capa", None)
        if capa is None or capa.get_size() != rect.size or ahora - self._capa_hora > 0.1:
            captura = _Captura()
            original(self, captura, t)
            capa = self._capa = captura.capa
            self._capa_hora = ahora
        capa.set_alpha(int(255 * self.alfa.v))
        s.blit(capa, rect)

    return draw


for _clase in (escena.Panel, *escena.Panel.__subclasses__()):
    if "draw" in vars(_clase):
        _clase.draw = _con_capa(_clase.draw)


class AppWeb(ventana.App):
    """La misma ventana, sin botón de salir y cediendo el control al navegador en cada fotograma."""

    def __init__(self):
        # SCALED y RESIZABLE no tienen sentido en un canvas: del tamaño se encarga el CSS
        original = pygame.display.set_mode
        pygame.display.set_mode = lambda tam, *_: original(tam)
        super().__init__()
        self.botones_titulo.pop()
        self._base = pygame.Surface(self.pantalla.get_size()).convert()
        self._base_hora = 0.0

    def salir(self):
        self.al_titulo()

    def update(self, dt):
        # Se calcula el siguiente paso solo cuando la animación anterior ya se ha contado
        if self.puente and self.director and (not self.director.ocupado or self.papeleta):
            self.puente.avanzar()
        super().update(dt)

    def draw(self):
        """El fondo y los paneles se juntan en una sola imagen que se renueva unas 14 veces por segundo."""
        cielo, ahora = self.fondo, time.perf_counter()
        escena_viva = self.estado != "titulo" and self.escena
        paneles = self.escena.paneles if escena_viva else {}
        if ahora - self._base_hora > 0.07:
            self._base.blit(cielo, (0, 0))
            super()._dibujar_fondo(self._base)
            for p in paneles.values():
                p.draw(self._base, self.escena.t)
            self._base_hora = ahora
        self.fondo = self._base
        if escena_viva:
            self.escena.paneles = {}
        try:
            super().draw()
        finally:
            self.fondo = cielo
            if escena_viva:
                self.escena.paneles = paneles

    def _dibujar_fondo(self, s):
        """Ya va incluido en la imagen base."""

    async def bucle(self):
        while self.corriendo:
            inicio = time.perf_counter()
            dt = min(0.12, self.reloj.tick() / 1000)
            for evento in pygame.event.get():
                self.manejar(evento)
            self.update(dt)
            self.draw()
            await asyncio.sleep(max(0.001, 1 / 60 - (time.perf_counter() - inicio)))


juego = None


async def jugar():
    global juego
    juego = AppWeb()
    await juego.bucle()
