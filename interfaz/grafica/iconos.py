"""Iconos vectoriales dibujados con primitivas (sin ficheros de imagen)."""

import math

import pygame

from interfaz.grafica import estilo as e

_cache = {}


def reiniciar_cache():
    """Vacía la caché de iconos."""
    _cache.clear()


def _lienzo(tam):
    """Superficie transparente cuadrada."""
    return pygame.Surface((tam, tam), pygame.SRCALPHA)


def _cacheado(funcion):
    """Memoriza cada icono por sus argumentos."""
    def envoltura(*args):
        """Devuelve el icono de la caché o lo dibuja."""
        clave = (funcion.__name__, args)
        if clave not in _cache:
            _cache[clave] = funcion(*args)
        return _cache[clave]
    return envoltura


def _persona(s, tam, color, ropa):
    """Busto genérico: cabeza y hombros."""
    cx = tam / 2
    pygame.draw.ellipse(s, ropa, (tam * 0.16, tam * 0.56, tam * 0.68, tam * 0.62))
    pygame.draw.circle(s, e.mezclar(color, (255, 230, 200), 0.55), (cx, tam * 0.36), tam * 0.18)
    pygame.draw.arc(s, e.oscurecer(color, 0.6), (cx - tam * 0.19, tam * 0.16, tam * 0.38, tam * 0.3),
                    math.radians(10), math.radians(170), max(2, int(tam * 0.07)))


@_cacheado
def administrador(tam, color):
    """Persona con corbata y carpeta."""
    s = _lienzo(tam)
    _persona(s, tam, color, e.oscurecer(color, 0.55))
    cx = tam / 2
    pygame.draw.polygon(s, color, [(cx, tam * 0.58), (cx - tam * 0.05, tam * 0.66),
                                   (cx, tam * 0.86), (cx + tam * 0.05, tam * 0.66)])
    r = pygame.Rect(tam * 0.64, tam * 0.5, tam * 0.3, tam * 0.4)
    pygame.draw.rect(s, e.PAPEL, r, border_radius=3)
    pygame.draw.rect(s, e.oscurecer(color, 0.7), (r.x + r.w * 0.3, r.y - 3, r.w * 0.4, 6), border_radius=2)
    for i in range(3):
        y = r.y + r.h * (0.3 + 0.2 * i)
        pygame.draw.line(s, e.TINTA, (r.x + 4, y), (r.right - 4, y), 2)
    return s


@_cacheado
def votante(tam, color):
    """Persona con papeleta en la mano."""
    s = _lienzo(tam)
    _persona(s, tam, color, color)
    r = pygame.Rect(tam * 0.06, tam * 0.58, tam * 0.24, tam * 0.3)
    pygame.draw.rect(s, e.PAPEL, r, border_radius=2)
    pygame.draw.line(s, e.TINTA, (r.x + 4, r.centery), (r.right - 4, r.centery), 2)
    return s


@_cacheado
def llave(tam, color):
    """Llave."""
    s = _lienzo(tam)
    g = max(2, int(tam * 0.11))
    c = (tam * 0.3, tam * 0.5)
    pygame.draw.circle(s, color, c, tam * 0.2, g)
    pygame.draw.line(s, color, (tam * 0.48, tam * 0.5), (tam * 0.92, tam * 0.5), g)
    for x in (0.72, 0.86):
        pygame.draw.line(s, color, (tam * x, tam * 0.5), (tam * x, tam * 0.68), g)
    return s


def _engranaje(s, centro, radio, color, dientes=8):
    """Engranaje simple."""
    puntos = []
    for i in range(dientes * 2):
        a = math.pi * i / dientes
        r = radio if i % 2 == 0 else radio * 0.78
        for d in (-0.18, 0.18):
            puntos.append((centro[0] + r * math.cos(a + d), centro[1] + r * math.sin(a + d)))
    pygame.draw.polygon(s, color, puntos)
    pygame.draw.circle(s, (0, 0, 0, 0), centro, radio * 0.35)


@_cacheado
def skga(tam, color):
    """Engranaje con una llave: el generador de claves."""
    s = _lienzo(tam)
    _engranaje(s, (tam * 0.42, tam * 0.42), tam * 0.34, e.oscurecer(color, 0.75))
    s.blit(llave(int(tam * 0.7), e.AMARILLO), (tam * 0.28, tam * 0.36))
    return s


@_cacheado
def urna(tam, color, cerrada=False):
    """Urna con ranura y papeleta entrando."""
    s = _lienzo(tam)
    if not cerrada:
        pygame.draw.rect(s, e.PAPEL, (tam * 0.38, tam * 0.08, tam * 0.24, tam * 0.3), border_radius=2)
        pygame.draw.line(s, e.TINTA, (tam * 0.42, tam * 0.18), (tam * 0.58, tam * 0.18), 2)
    cuerpo = [(tam * 0.14, tam * 0.36), (tam * 0.86, tam * 0.36), (tam * 0.78, tam * 0.92), (tam * 0.22, tam * 0.92)]
    pygame.draw.polygon(s, e.oscurecer(color, 0.55), cuerpo)
    pygame.draw.polygon(s, color, cuerpo, max(2, tam // 22))
    pygame.draw.rect(s, color, (tam * 0.1, tam * 0.3, tam * 0.8, tam * 0.1), border_radius=3)
    pygame.draw.rect(s, e.FONDO_1, (tam * 0.34, tam * 0.33, tam * 0.32, tam * 0.04), border_radius=2)
    if cerrada:
        s.blit(candado(int(tam * 0.42), e.MAGENTA, False), (tam * 0.29, tam * 0.44))
    else:
        pygame.draw.line(s, color, (tam * 0.35, tam * 0.64), (tam * 0.65, tam * 0.64), max(2, tam // 22))
    return s


@_cacheado
def recuento(tam, color):
    """Gráfico de barras con lupa."""
    s = _lienzo(tam)
    base = tam * 0.86
    for i, alto in enumerate((0.35, 0.6, 0.45)):
        x = tam * (0.14 + i * 0.22)
        pygame.draw.rect(s, e.mezclar(color, e.TEXTO, i * 0.15),
                         (x, base - tam * alto, tam * 0.16, tam * alto), border_radius=3)
    pygame.draw.line(s, e.TENUE, (tam * 0.08, base), (tam * 0.92, base), 2)
    pygame.draw.circle(s, e.AMARILLO, (tam * 0.7, tam * 0.3), tam * 0.15, max(2, tam // 16))
    pygame.draw.line(s, e.AMARILLO, (tam * 0.8, tam * 0.41), (tam * 0.92, tam * 0.53), max(3, tam // 12))
    return s


@_cacheado
def candado(tam, color, abierto=False):
    """Candado abierto o cerrado."""
    s = _lienzo(tam)
    g = max(2, int(tam * 0.12))
    arco = pygame.Rect(tam * 0.26, tam * (0.02 if abierto else 0.1), tam * 0.48, tam * 0.56)
    if abierto:
        arco.x += int(tam * 0.18)
    pygame.draw.arc(s, e.mezclar(color, e.TEXTO, 0.3), arco, 0, math.pi, g)
    pygame.draw.line(s, e.mezclar(color, e.TEXTO, 0.3), (arco.right - g / 2, arco.centery),
                     (arco.right - g / 2, tam * 0.48), g)
    if not abierto:
        pygame.draw.line(s, e.mezclar(color, e.TEXTO, 0.3), (arco.x + g / 2, arco.centery),
                         (arco.x + g / 2, tam * 0.48), g)
    pygame.draw.rect(s, color, (tam * 0.16, tam * 0.42, tam * 0.68, tam * 0.52), border_radius=max(2, tam // 8))
    pygame.draw.circle(s, e.FONDO_1, (tam * 0.5, tam * 0.64), tam * 0.08)
    pygame.draw.line(s, e.FONDO_1, (tam * 0.5, tam * 0.66), (tam * 0.5, tam * 0.8), max(2, tam // 12))
    return s


@_cacheado
def sobre(tam, color):
    """Sobre cerrado con candado: un mensaje cifrado."""
    s = pygame.Surface((tam, int(tam * 0.7)), pygame.SRCALPHA)
    r = s.get_rect().inflate(-2, -2)
    pygame.draw.rect(s, e.mezclar(e.PANEL_2, color, 0.35), r, border_radius=4)
    pygame.draw.rect(s, color, r, 2, border_radius=4)
    pygame.draw.lines(s, color, False, [(r.x + 2, r.y + 2), (r.centerx, r.centery + 2), (r.right - 2, r.y + 2)], 2)
    c = candado(int(tam * 0.36), e.MAGENTA)
    s.blit(c, c.get_rect(center=(r.centerx, r.centery + tam * 0.1)))
    return s


@_cacheado
def marca(tam, correcto, color):
    """Tic o cruz dentro de un círculo."""
    s = _lienzo(tam)
    pygame.draw.circle(s, color, (tam / 2, tam / 2), tam / 2)
    g = max(3, tam // 7)
    if correcto:
        pygame.draw.lines(s, e.FONDO_1, False, [(tam * 0.27, tam * 0.52), (tam * 0.44, tam * 0.68), (tam * 0.74, tam * 0.34)], g)
    else:
        pygame.draw.line(s, e.FONDO_1, (tam * 0.32, tam * 0.32), (tam * 0.68, tam * 0.68), g)
        pygame.draw.line(s, e.FONDO_1, (tam * 0.68, tam * 0.32), (tam * 0.32, tam * 0.68), g)
    return s


def de_entidad(nombre, tam, color):
    """Icono de una entidad por su nombre."""
    return {
        "ADMIN": administrador,
        "SKGA": skga,
        "RECOGIDA": urna,
        "RECUENTO": recuento,
    }.get(nombre, votante)(tam, color)
