"""Paleta, fuentes y utilidades de dibujo de la ventana gráfica."""

import math
import os
from collections import OrderedDict

import pygame

ANCHO, ALTO = 1280, 720

FONDO_1 = (8, 12, 28)
FONDO_2 = (18, 24, 52)
PANEL = (20, 28, 58)
PANEL_2 = (28, 38, 76)
BORDE = (52, 70, 130)
TEXTO = (230, 236, 255)
TENUE = (138, 150, 201)
CIAN = (76, 201, 240)
MAGENTA = (247, 37, 133)
AMARILLO = (255, 209, 102)
VERDE = (6, 214, 160)
ROJO = (239, 71, 111)
NARANJA = (248, 150, 30)
GRIS = (141, 153, 174)
VIOLETA = (155, 93, 229)
PAPEL = (246, 241, 226)
TINTA = (32, 34, 48)

COLOR_ENTIDAD = {
    "ADMIN": AMARILLO,
    "SKGA": VIOLETA,
    "RECOGIDA": CIAN,
    "RECUENTO": VERDE,
    "VOTANTE": NARANJA,
}

COLOR_RESULTADO = {"SI": VERDE, "NO": ROJO, "ABSTENCION": GRIS, "NULO": NARANJA}
TEXTO_RESULTADO = {"SI": "SÍ", "NO": "NO", "ABSTENCION": "ABST.", "NULO": "NULO"}

_SANS = ["segoeui", "notosans", "dejavusans", "helveticaneue", "arial"]
_MONO = ["cascadiamono", "consolas", "jetbrainsmono", "dejavusansmono", "notosansmono", "menlo", "couriernew"]
_RESPALDO = ["dejavusans", "seguisym", "segoeuisymbol", "arialunicodems", "notosanssymbols2"]
_rutas = {}
_fuentes = {}
_textos = OrderedDict()


def reiniciar_caches():
    """Vacía las cachés ligadas a pygame (necesario al volver a abrir la ventana)."""
    _fuentes.clear()
    _textos.clear()
    _sin_glifo.clear()
    _brillos.clear()


def _ruta_fuente(candidatas, negrita):
    """Primera fuente instalada de la lista (None = fuente por defecto de pygame)."""
    clave = (tuple(candidatas), negrita)
    if clave not in _rutas:
        _rutas[clave] = None
        for nombre in candidatas:
            ruta = pygame.font.match_font(nombre, bold=negrita)
            if ruta and nombre[:5] in os.path.basename(ruta).lower().replace("-", "").replace("_", ""):
                _rutas[clave] = ruta
                break
    return _rutas[clave]


def fuente(tam, negrita=False, mono=False):
    """Fuente con caché; sans o monoespaciada."""
    clave = (tam, negrita, mono)
    if clave not in _fuentes:
        ruta = _ruta_fuente(_MONO if mono else _SANS, negrita)
        f = pygame.font.Font(ruta, tam)
        if negrita and ruta is None:
            f.set_bold(True)
        _fuentes[clave] = f
    return _fuentes[clave]


def _respaldo(tam, negrita, mono):
    """Fuente con más símbolos para los caracteres que no tiene la principal."""
    clave = (tam, negrita, mono, "respaldo")
    if clave not in _fuentes:
        candidatas = (["dejavusansmono"] if mono else []) + _RESPALDO
        _fuentes[clave] = pygame.font.Font(_ruta_fuente(candidatas, negrita), tam)
    return _fuentes[clave]


_sin_glifo = {}


def _faltan_glifos(f, s):
    """True si algún símbolo del texto no existe en la fuente (sale como .notdef)."""
    if f not in _sin_glifo:
        _sin_glifo[f] = f.metrics("\U0010FFFD")[0]
    vacio = _sin_glifo[f]
    return any(ord(c) > 0x2000 and m == vacio for c, m in zip(s, f.metrics(s)))


def render(s, tam=16, color=TEXTO, negrita=False, mono=False):
    """Superficie de texto con caché LRU y fuente de respaldo para símbolos."""
    clave = (s, tam, color, negrita, mono)
    sup = _textos.get(clave)
    if sup is None:
        s = str(s)
        f = fuente(tam, negrita, mono)
        if _faltan_glifos(f, s):
            f = _respaldo(tam, negrita, mono)
        sup = f.render(s, True, color)
        _textos[clave] = sup
        if len(_textos) > 3000:
            _textos.popitem(last=False)
    else:
        _textos.move_to_end(clave)
    return sup


def texto(destino, s, pos, tam=16, color=TEXTO, negrita=False, mono=False, ancla="topleft", alfa=255):
    """Dibuja texto anclado en ``pos`` y devuelve su rectángulo."""
    sup = render(s, tam, color, negrita, mono)
    rect = sup.get_rect(**{ancla: (round(pos[0]), round(pos[1]))})
    if alfa < 255:
        sup = sup.copy()
        sup.set_alpha(max(0, int(alfa)))
    destino.blit(sup, rect)
    return rect


def ancho_texto(s, tam=16, negrita=False, mono=False):
    """Ancho en píxeles de un texto."""
    return render(s, tam, TEXTO, negrita, mono).get_width()


def recortar(s, n):
    """Acorta dejando principio y final."""
    s = str(s)
    if len(s) <= n:
        return s
    if n < 3:
        return s[:n]
    fin = (n - 1) // 2
    return s[:n - 1 - fin] + "…" + s[-fin:]


def miles(n):
    """Entero con puntos de miles."""
    return f"{n:,}".replace(",", ".")


def mezclar(a, b, t):
    """Interpola dos colores."""
    t = max(0.0, min(1.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def oscurecer(c, f=0.5):
    """Color más oscuro."""
    return tuple(round(x * f) for x in c)


def panel(destino, rect, color=PANEL, borde=BORDE, radio=14, alfa=235, grosor=1):
    """Rectángulo redondeado translúcido con borde."""
    rect = pygame.Rect(rect)
    if rect.w <= 0 or rect.h <= 0:
        return
    sup = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(sup, (*color, int(alfa)), sup.get_rect(), border_radius=radio)
    if borde:
        pygame.draw.rect(sup, (*borde, min(255, int(alfa) + 20)), sup.get_rect(), grosor, border_radius=radio)
    destino.blit(sup, rect)


_brillos = OrderedDict()


def brillo(destino, centro, radio, color, intensidad=1.0):
    """Halo radial suave con mezcla aditiva."""
    k = round(max(0.0, min(1.0, intensidad)) * 16) / 16
    radio = max(8, int(radio) // 8 * 8)
    if k <= 0:
        return
    clave = (radio, color, k)
    sup = _brillos.get(clave)
    if sup is None:
        sup = pygame.Surface((radio * 2, radio * 2))
        paso = max(1, radio // 48)
        for r in range(radio, 0, -paso):
            f = (1 - r / radio) ** 2.2 * 0.45 * k
            pygame.draw.circle(sup, tuple(int(c * f) for c in color), (radio, radio), r)
        _brillos[clave] = sup
        if len(_brillos) > 400:
            _brillos.popitem(last=False)
    destino.blit(sup, (centro[0] - radio, centro[1] - radio), special_flags=pygame.BLEND_RGB_ADD)


def degradado(tam, arriba, abajo):
    """Superficie con degradado vertical."""
    sup = pygame.Surface(tam)
    for y in range(tam[1]):
        pygame.draw.line(sup, mezclar(arriba, abajo, y / max(1, tam[1] - 1)), (0, y), (tam[0], y))
    return sup


def chip(destino, rect, s, color, tam=13, mono=True, relleno=0.22, alfa=255):
    """Etiqueta redondeada con texto centrado."""
    rect = pygame.Rect(rect)
    panel(destino, rect, mezclar(PANEL, color, relleno), color, radio=rect.h // 2, alfa=alfa * 0.95)
    texto(destino, s, rect.center, tam, mezclar(TEXTO, color, 0.25), mono=mono, ancla="center", alfa=alfa)


def bezier(p0, p1, p2, t):
    """Punto de una curva de Bézier cuadrática."""
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def lineal(t):
    """Sin suavizado."""
    return max(0.0, min(1.0, t))


def suave(t):
    """Entrada y salida suaves."""
    t = lineal(t)
    return t * t * (3 - 2 * t)


def salida(t):
    """Salida cúbica."""
    t = lineal(t)
    return 1 - (1 - t) ** 3


def rebote(t):
    """Salida con rebasamiento."""
    t = lineal(t)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def elastico(t):
    """Salida elástica."""
    t = lineal(t)
    if t in (0.0, 1.0):
        return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1
