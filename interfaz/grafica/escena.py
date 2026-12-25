"""Elementos visuales de la simulación: estaciones, canales, paquetes y paneles.

Todo se dibuja a partir de los datos que llegan en los eventos de la lógica.
"""

import math
import random
import string

import pygame

import config
from interfaz.grafica import estilo as e
from interfaz.grafica import iconos

BASE64 = string.ascii_letters + string.digits + "+/"
HEX = "0123456789abcdef"

Y_ESTACION = 76
ALTO_ESTACION = 132
Y_RUTA = Y_ESTACION + ALTO_ESTACION + 4
X_ESTACION = {"ADMIN": 120, "VOTANTE": 370, "RECOGIDA": 640, "SKGA": 910, "RECUENTO": 1160}
TITULO_ESTACION = {"ADMIN": "Administrador", "VOTANTE": "Votante", "RECOGIDA": "Recogida",
                   "SKGA": "SKGA", "RECUENTO": "Recuento"}
SUBTITULO_ESTACION = {"ADMIN": "censo y órdenes", "VOTANTE": "esperando turno",
                      "RECOGIDA": "urna cerrada", "SKGA": "generador de Kb", "RECUENTO": "escrutinio"}

DISPOSICION = {
    0: {},
    1: {"lista": (20, 272, 610, 368), "censo": (650, 272, 610, 368)},
    2: {"kb": (20, 272, 520, 368), "urna": (560, 272, 700, 368)},
    3: {"votante": (20, 272, 520, 226), "censo": (20, 506, 520, 134), "urna": (560, 272, 700, 368)},
    4: {"escrutinio": (20, 272, 520, 368), "urna": (560, 272, 700, 368)},
}


def ruido(n, alfabeto=BASE64):
    """Texto aleatorio para simular datos cifrados mientras cambian."""
    return "".join(random.choice(alfabeto) for _ in range(n))


def color_de_persona(dni):
    """Color estable para cada votante."""
    paleta = [e.NARANJA, e.CIAN, e.VERDE, e.AMARILLO, e.VIOLETA, (255, 140, 180), (120, 220, 255), (190, 230, 120)]
    return paleta[sum(map(ord, dni)) % len(paleta)]


def corto(n, k=9):
    """Entero grande acortado."""
    return e.recortar(n, k)


class Valor:
    """Número animado hacia un destino con suavizado."""

    def __init__(self, v=0.0):
        """Valor inicial sin animación."""
        self.v = self._de = self._a = float(v)
        self._t, self._dur, self._ease = 1.0, 1.0, e.salida

    def ir(self, a, dur=0.3, ease=e.salida):
        """Anima hasta ``a`` en ``dur`` segundos."""
        self._de, self._a, self._t, self._dur, self._ease = self.v, float(a), 0.0, max(1e-6, dur), ease

    @property
    def destino(self):
        """Valor al que se dirige la animación."""
        return self._a

    def fijar(self, v):
        """Salta a ``v`` sin animación."""
        self.v = self._de = self._a = float(v)
        self._t = 1.0

    def update(self, dt):
        """Avanza la animación."""
        if self._t < 1:
            self._t = min(1.0, self._t + dt / self._dur)
            self.v = self._de + (self._a - self._de) * self._ease(self._t)


class Particulas:
    """Sistema de partículas sencillo (chispas y estelas)."""

    def __init__(self):
        """Sin partículas."""
        self.lista = []

    def emitir(self, x, y, color, n=12, vel=120, vida=0.6, tam=3, gravedad=0.0):
        """Lanza ``n`` partículas desde (x, y)."""
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(0.3, 1) * vel
            self.lista.append([x, y, math.cos(a) * v, math.sin(a) * v, vida, vida, color, tam, gravedad])

    def update(self, dt):
        """Mueve y envejece las partículas."""
        vivas = []
        for p in self.lista:
            p[4] -= dt
            if p[4] > 0:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[3] += p[8] * dt
                p[2] *= 0.97
                vivas.append(p)
        self.lista = vivas

    def draw(self, s):
        """Dibuja las partículas difuminándose hacia el fondo."""
        for x, y, _, _, vida, total, color, tam, _ in self.lista:
            f = vida / total
            pygame.draw.circle(s, e.mezclar(e.FONDO_2, color, f), (x, y), max(1, tam * (0.4 + 0.6 * f)))


class Estacion:
    """Tarjeta de una entidad en la red."""

    def __init__(self, nombre):
        """Crea la estación de ``nombre``."""
        self.nombre = nombre
        self.x = X_ESTACION[nombre]
        self.color = e.COLOR_ENTIDAD[nombre]
        self.titulo = TITULO_ESTACION[nombre]
        self.subtitulo = SUBTITULO_ESTACION[nombre]
        self.activo = Valor()
        self.kb = Valor()
        self.huella = ""
        self.sacudida = 0.0
        self.sello = None
        self.marca = None
        self.cerrada = False
        self.persona = None
        self.entrada = Valor(1)

    @property
    def rect(self):
        """Rectángulo de la tarjeta."""
        dx = (1 - self.entrada.v) * -60 + (math.sin(self.sacudida * 60) * 8 * self.sacudida if self.sacudida else 0)
        return pygame.Rect(self.x - 84 + dx, Y_ESTACION, 168, ALTO_ESTACION)

    @property
    def salida(self):
        """Punto de salida y llegada de los mensajes."""
        return (self.x, Y_RUTA)

    def pulsar(self, dur=0.8):
        """Ilumina la tarjeta un momento."""
        self.activo.fijar(1)
        self.activo.ir(0, dur, e.lineal)

    def poner_persona(self, dni, nombre):
        """Cambia el votante que ocupa la estación."""
        self.persona = (dni, nombre)
        self.color = color_de_persona(dni)
        self.titulo = e.recortar(nombre, 18)
        self.subtitulo = dni
        self.marca = None
        self.sello = None
        self.entrada.fijar(0)
        self.entrada.ir(1, 0.45, e.rebote)

    def sellar(self, texto, color, dur=1.6):
        """Muestra un sello (p. ej. RECHAZADO) sobre la tarjeta."""
        self.sello = [texto, color, dur, dur]

    def update(self, dt):
        """Anima brillo, llave, sacudida y sellos."""
        for v in (self.activo, self.kb, self.entrada):
            v.update(dt)
        self.sacudida = max(0.0, self.sacudida - dt * 1.6)
        if self.sello:
            self.sello[2] -= dt
            if self.sello[2] <= 0:
                self.sello = None
        if self.marca:
            self.marca[1] -= dt
            if self.marca[1] <= 0:
                self.marca = None

    def draw(self, s, t):
        """Dibuja la tarjeta con icono, nombre, estado y llave Kb."""
        r = self.rect
        if self.activo.v > 0.01:
            e.brillo(s, r.center, 120, self.color, self.activo.v)
        borde = e.mezclar(e.BORDE, self.color, 0.35 + 0.65 * self.activo.v)
        e.panel(s, r, e.mezclar(e.PANEL, self.color, 0.08 + 0.12 * self.activo.v), borde, radio=16, grosor=2)
        pygame.draw.rect(s, self.color, (r.x + 18, r.y, r.w - 36, 3), border_radius=2)
        if self.nombre == "RECOGIDA":
            icono = iconos.urna(56, self.color, self.cerrada)
        else:
            icono = iconos.de_entidad(self.nombre, 56, self.color)
        flota = math.sin(t * 2 + self.x) * 2
        s.blit(icono, icono.get_rect(midtop=(r.centerx, r.y + 10 + flota)))
        e.texto(s, self.titulo, (r.centerx, r.y + 76), 16, e.TEXTO, negrita=True, ancla="midtop")
        e.texto(s, self.subtitulo, (r.centerx, r.y + 98), 12, e.TENUE, mono=self.nombre == "VOTANTE", ancla="midtop")
        if self.kb.v > 0.01:
            centro = (r.right - 20, r.y + 22)
            e.brillo(s, centro, 30, e.AMARILLO, self.kb.v * (0.7 + 0.3 * math.sin(t * 5)))
            pygame.draw.circle(s, e.mezclar(e.PANEL, e.AMARILLO, 0.3 * self.kb.v), centro, 14)
            llave = iconos.llave(22, e.AMARILLO).copy()
            llave.set_alpha(int(255 * self.kb.v))
            s.blit(llave, llave.get_rect(center=centro))
            e.texto(s, f"Kb {self.huella}", (r.centerx, r.bottom - 14), 11, e.AMARILLO, mono=True,
                    ancla="center", alfa=255 * self.kb.v)
        if self.marca:
            m = iconos.marca(30, self.marca[0], e.VERDE if self.marca[0] else e.ROJO)
            s.blit(m, m.get_rect(center=(r.x + 22, r.y + 24)))
        if self.sello:
            texto, color, resto, total = self.sello
            f = min(1.0, (total - resto) / 0.18)
            escala = 1.6 - 0.6 * e.salida(f)
            sup = e.render(texto, 22, color, negrita=True)
            marco = pygame.Surface((sup.get_width() + 20, sup.get_height() + 10), pygame.SRCALPHA)
            pygame.draw.rect(marco, (*e.FONDO_1, 210), marco.get_rect(), border_radius=6)
            pygame.draw.rect(marco, color, marco.get_rect(), 3, border_radius=6)
            marco.blit(sup, (10, 5))
            marco = pygame.transform.rotozoom(marco, 12, escala)
            marco.set_alpha(int(255 * min(1.0, resto / 0.3)))
            s.blit(marco, marco.get_rect(center=(r.centerx, r.centery + 4)))


def ruta(a, b):
    """Puntos de control de la curva entre dos estaciones."""
    p0, p2 = a.salida, b.salida
    if a is b:
        return p0, (p0[0], p0[1] + 40), p2
    distancia = abs(p2[0] - p0[0])
    return p0, ((p0[0] + p2[0]) / 2, p0[1] + min(100, 34 + distancia * 0.08)), p2


class Enlace:
    """Conversación abierta entre dos estaciones (clave AES acordada con Kyber)."""

    def __init__(self, a, b, huella):
        """Crea el enlace visible."""
        self.a, self.b, self.huella = a, b, huella
        self.alfa = Valor()
        self.alfa.ir(1, 0.35)
        self.vivo = True
        self.cerrando = False

    def cerrar(self):
        """Desvanece el enlace."""
        self.cerrando = True
        self.alfa.ir(0, 0.4)

    def update(self, dt):
        """Anima la opacidad."""
        self.alfa.update(dt)
        if self.cerrando and self.alfa.v <= 0.01:
            self.vivo = False

    def draw(self, s, t):
        """Línea discontinua en movimiento a lo largo del canal."""
        p0, p1, p2 = ruta(self.a, self.b)
        color = e.mezclar(e.FONDO_2, e.CIAN, 0.65 * self.alfa.v)
        n = 36
        desfase = (t * 1.5) % 1
        for i in range(n):
            if i % 2:
                continue
            t0, t1 = (i + desfase) / n, (i + 1 + desfase) / n
            pygame.draw.line(s, color, e.bezier(p0, p1, p2, min(1, t0)), e.bezier(p0, p1, p2, min(1, t1)), 2)
        medio = e.bezier(p0, p1, p2, 0.5)
        e.texto(s, f"K_AES {self.huella}", (medio[0], medio[1] + 4), 10, color, mono=True, ancla="midtop")


class Viajero:
    """Algo que recorre la curva entre dos estaciones (sobre cifrado o acuerdo Kyber)."""

    def __init__(self, a, b, dur, etiqueta="", color=e.MAGENTA, sobre=True, cola="", particulas=None):
        """Crea el viajero de ``a`` a ``b``."""
        self.a, self.b, self.dur = a, b, dur
        self.t = 0.0
        self.etiqueta, self.color, self.es_sobre, self.cola = etiqueta, color, sobre, cola
        self.particulas = particulas
        self.vivo = True
        self.al_llegar = None

    def update(self, dt):
        """Avanza por la curva dejando estela."""
        self.t += dt / self.dur
        if self.particulas and random.random() < 0.8:
            x, y = self.posicion()
            self.particulas.emitir(x, y, self.color, n=1, vel=25, vida=0.45, tam=2.5)
        if self.t >= 1:
            self.vivo = False
            if self.al_llegar:
                self.al_llegar()

    def posicion(self):
        """Posición actual."""
        return e.bezier(*ruta(self.a, self.b), e.suave(min(1.0, self.t)))

    def draw(self, s, t):
        """Dibuja el sobre cifrado o el orbe del acuerdo Kyber."""
        x, y = self.posicion()
        e.brillo(s, (x, y), 34, self.color, 0.9)
        if self.es_sobre:
            sup = iconos.sobre(40, self.color)
            s.blit(sup, sup.get_rect(center=(x, y)))
            llave = iconos.llave(16, e.AMARILLO)
            s.blit(llave, llave.get_rect(center=(x + 20, y - 10)))
        else:
            pygame.draw.circle(s, self.color, (x, y), 8)
            pygame.draw.circle(s, e.TEXTO, (x, y), 8, 2)
        if self.etiqueta:
            e.texto(s, self.etiqueta, (x, y - 22), 11, e.TEXTO, mono=True, ancla="midbottom")
        if self.cola:
            e.texto(s, self.cola, (x, y + 20), 10, self.color, mono=True, ancla="midtop")


class Burbuja:
    """Recuadro de texto temporal junto a una estación."""

    def __init__(self, estacion, lineas, dur=1.4, color=e.CIAN, arriba=False):
        """``lineas``: lista de (texto, color, mono)."""
        self.estacion, self.lineas, self.dur, self.color, self.arriba = estacion, lineas, dur, color, arriba
        self.edad = 0.0
        self.vivo = True

    def update(self, dt):
        """Envejece la burbuja."""
        self.edad += dt
        self.vivo = self.edad < self.dur

    def draw(self, s, t):
        """Dibuja la burbuja con aparición y desaparición suaves."""
        f = min(1.0, self.edad / 0.15, (self.dur - self.edad) / 0.25)
        if f <= 0:
            return
        ancho = max(e.ancho_texto(l[0], 12, mono=l[2]) for l in self.lineas) + 24
        alto = 10 + 17 * len(self.lineas)
        r = self.estacion.rect
        x = max(8, min(e.ANCHO - ancho - 8, r.centerx - ancho / 2))
        y = r.bottom + 8 + (1 - e.salida(f)) * 10
        caja = pygame.Rect(x, y, ancho, alto)
        e.panel(s, caja, e.mezclar(e.PANEL, self.color, 0.15), self.color, radio=10, alfa=235 * f, grosor=2)
        for i, (linea, color, mono) in enumerate(self.lineas):
            e.texto(s, linea, (caja.x + 12, caja.y + 6 + 17 * i), 12, color, mono=mono, alfa=255 * f)


class Volador:
    """Etiqueta que vuela de un punto a otro (fila copiada, papeleta...)."""

    def __init__(self, texto, desde, hasta, dur=0.5, color=e.TEXTO):
        """Crea el volador."""
        self.texto, self.desde, self.hasta, self.dur, self.color = texto, desde, hasta, dur, color
        self.t = 0.0
        self.vivo = True

    def update(self, dt):
        """Avanza."""
        self.t += dt / self.dur
        self.vivo = self.t < 1

    def draw(self, s, t):
        """Dibuja la etiqueta en vuelo con un pequeño arco."""
        k = e.suave(self.t)
        x = self.desde[0] + (self.hasta[0] - self.desde[0]) * k
        y = self.desde[1] + (self.hasta[1] - self.desde[1]) * k - math.sin(math.pi * k) * 40
        sup = e.render(self.texto, 12, self.color, mono=True)
        caja = sup.get_rect(center=(x, y)).inflate(12, 6)
        e.panel(s, caja, e.PANEL_2, self.color, radio=6)
        s.blit(sup, sup.get_rect(center=caja.center))


class Rotulo:
    """Rótulo grande de fase que cruza la pantalla."""

    def __init__(self, numero, titulo, dur=1.9):
        """Crea el rótulo."""
        self.numero, self.titulo, self.dur = numero, titulo, dur
        self.edad = 0.0
        self.vivo = True

    def update(self, dt):
        """Envejece."""
        self.edad += dt
        self.vivo = self.edad < self.dur

    def draw(self, s, t):
        """Banda translúcida con el número y el nombre de la fase."""
        entra = e.salida(min(1.0, self.edad / 0.45))
        sale = e.suave(max(0.0, (self.edad - self.dur + 0.4) / 0.4))
        dx = (1 - entra) * -e.ANCHO * 0.6 + sale * e.ANCHO * 0.6
        alfa = 255 * min(entra, 1 - sale)
        banda = pygame.Rect(0, 300, e.ANCHO, 120)
        sup = pygame.Surface(banda.size, pygame.SRCALPHA)
        sup.fill((*e.FONDO_1, int(0.85 * alfa)))
        pygame.draw.line(sup, (*e.CIAN, int(alfa)), (0, 0), (banda.w, 0), 2)
        pygame.draw.line(sup, (*e.CIAN, int(alfa)), (0, banda.h - 1), (banda.w, banda.h - 1), 2)
        s.blit(sup, banda)
        e.texto(s, f"FASE {self.numero}", (e.ANCHO / 2 + dx, banda.y + 18), 20, e.CIAN, negrita=True,
                ancla="midtop", alfa=alfa)
        e.texto(s, self.titulo.upper(), (e.ANCHO / 2 + dx * 1.2, banda.y + 46), 40, e.TEXTO, negrita=True,
                ancla="midtop", alfa=alfa)


class Panel:
    """Base de los paneles inferiores: marco con título y aparición."""

    titulo = ""
    subtitulo = ""

    def __init__(self):
        """Panel oculto."""
        self.alfa = Valor()
        self.x, self.y, self.w, self.h = Valor(), Valor(), Valor(100), Valor(100)

    @property
    def rect(self):
        """Rectángulo actual (animado)."""
        return pygame.Rect(self.x.v, self.y.v, self.w.v, self.h.v)

    def colocar(self, rect):
        """Mueve el panel a ``rect`` (salta si estaba oculto)."""
        if self.alfa.v < 0.05:
            for v, n in zip((self.x, self.y, self.w, self.h), rect):
                v.fijar(n)
        else:
            for v, n in zip((self.x, self.y, self.w, self.h), rect):
                v.ir(n, 0.6, e.suave)
        self.alfa.ir(1, 0.5)

    def ocultar(self):
        """Desvanece el panel."""
        self.alfa.ir(0, 0.35)

    def update(self, dt):
        """Anima posición y opacidad."""
        for v in (self.alfa, self.x, self.y, self.w, self.h):
            v.update(dt)

    def draw(self, s, t):
        """Dibuja marco y contenido sobre una capa con la opacidad del panel."""
        if self.alfa.v < 0.02:
            return
        r = self.rect
        capa = pygame.Surface(r.size, pygame.SRCALPHA)
        e.panel(capa, capa.get_rect(), e.PANEL, e.BORDE, radio=16)
        e.texto(capa, self.titulo, (18, 12), 17, e.TEXTO, negrita=True)
        if self.subtitulo:
            e.texto(capa, self.subtitulo, (capa.get_width() - 18, 15), 12, e.TENUE, mono=True, ancla="topright")
        self.contenido(capa, capa.get_rect(), t)
        capa.set_alpha(int(255 * self.alfa.v))
        s.blit(capa, r)

    def contenido(self, s, r, t):
        """Contenido propio de cada panel."""


class Fila:
    """Fila de una lista con aparición y resaltado."""

    def __init__(self, datos):
        """Fila nueva animándose."""
        self.datos = datos
        self.entrada = Valor()
        self.entrada.ir(1, 0.4, e.salida)
        self.resalte = Valor()
        self.color_resalte = e.CIAN
        self.cambio = 0.0

    def update(self, dt):
        """Anima la fila."""
        self.entrada.update(dt)
        self.resalte.update(dt)
        self.cambio = max(0.0, self.cambio - dt)


class PanelLista(Panel):
    """Lista de votantes que lee el administrador."""

    titulo = "Lista de votantes"
    subtitulo = "recursos/lista_votantes.txt"

    def __init__(self):
        """Lista vacía."""
        super().__init__()
        self.filas = []

    def anadir(self, persona):
        """Añade una persona leída."""
        self.filas.append(Fila(persona))

    def posicion_fila(self, i):
        """Centro en pantalla de la fila ``i``."""
        r = self.rect
        return (r.x + 200, r.y + 62 + 29 * i)

    def update(self, dt):
        """Anima panel y filas."""
        super().update(dt)
        for f in self.filas:
            f.update(dt)

    def contenido(self, s, r, t):
        """Filas con número, DNI y nombre."""
        e.texto(s, "#", (22, 40), 12, e.TENUE)
        e.texto(s, "DNI", (56, 40), 12, e.TENUE)
        e.texto(s, "Nombre", (170, 40), 12, e.TENUE)
        for i, f in enumerate(self.filas):
            y = 58 + 29 * i
            k = f.entrada.v
            x = (1 - k) * -40
            fondo = pygame.Rect(12 + x, y - 4, r.w - 24, 25)
            e.panel(s, fondo, e.PANEL_2, None, radio=7, alfa=200 * k)
            e.texto(s, f"{i + 1:>2}", (22 + x, y), 14, e.TENUE, mono=True, alfa=255 * k)
            e.texto(s, f.datos["dni"], (56 + x, y), 14, e.AMARILLO, mono=True, alfa=255 * k)
            e.texto(s, f.datos["nombre"], (170 + x, y), 14, e.TEXTO, alfa=255 * k)


class PanelCenso(Panel):
    """censo.txt: DNI, nombre y marca cifrada E_Kb(h) cuando vota."""

    titulo = "Censo"
    subtitulo = "datos/censo.txt"

    def __init__(self):
        """Censo vacío."""
        super().__init__()
        self.filas = []

    def anadir(self, persona):
        """Inscribe una persona con marca vacía."""
        self.filas.append(Fila(dict(persona, marca=None)))

    def _buscar(self, dni):
        """Fila de un DNI o None."""
        return next((f for f in self.filas if f.datos["dni"] == dni), None)

    def resaltar(self, dni, color=e.CIAN, dur=1.2):
        """Ilumina la fila de un DNI."""
        fila = self._buscar(dni)
        if fila:
            fila.color_resalte = color
            fila.resalte.fijar(1)
            fila.resalte.ir(0, dur, e.lineal)

    def marcar(self, dni, marca):
        """Escribe la marca cifrada con efecto de cifrado."""
        fila = self._buscar(dni)
        if fila:
            fila.datos["marca"] = marca
            fila.cambio = 0.8
            self.resaltar(dni, e.MAGENTA, 1.4)

    def compacto(self):
        """True cuando el panel es bajo y se dibuja en dos columnas."""
        return self.h.v < 200

    def posicion_fila(self, i):
        """Centro en pantalla de la fila ``i``."""
        r = self.rect
        if self.compacto():
            return (r.x + 20 + (i // 5) * r.w / 2 + 120, r.y + 46 + 18 * (i % 5))
        return (r.x + 200, r.y + 62 + 29 * i)

    def update(self, dt):
        """Anima panel y filas."""
        super().update(dt)
        for f in self.filas:
            f.update(dt)

    def _marca(self, s, f, x, y, tam, alfa):
        """Dibuja la marca: '-' o el Base64 cifrado con candado."""
        marca = f.datos["marca"]
        if marca is None:
            e.texto(s, config.TXT_SIN_MARCA, (x, y), tam, e.TENUE, mono=True, alfa=alfa)
            return
        texto = ruido(14) if f.cambio > 0 else e.recortar(marca, 14)
        c = iconos.candado(tam, e.MAGENTA)
        s.blit(c, (x, y))
        e.texto(s, texto, (x + tam + 4, y), tam - 1, e.MAGENTA, mono=True, alfa=alfa)

    def contenido(self, s, r, t):
        """Lista completa o compacta según el tamaño."""
        if self.compacto():
            for i, f in enumerate(self.filas):
                col, fila = divmod(i, 5)
                x, y = 14 + col * r.w / 2, 38 + 18 * fila
                if f.resalte.v > 0.01:
                    e.panel(s, (x - 4, y - 2, r.w / 2 - 12, 18), f.color_resalte, None, radio=5, alfa=110 * f.resalte.v)
                e.texto(s, e.recortar(f.datos["nombre"], 17), (x, y), 12, e.TEXTO)
                self._marca(s, f, x + 128, y + 1, 12, 255)
            return
        e.texto(s, "DNI", (56, 40), 12, e.TENUE)
        e.texto(s, "Nombre", (170, 40), 12, e.TENUE)
        e.texto(s, "Marca E_Kb(h)", (400, 40), 12, e.TENUE)
        for i, f in enumerate(self.filas):
            y = 58 + 29 * i
            k = f.entrada.v
            x = (1 - k) * 40
            fondo = pygame.Rect(12 + x, y - 4, r.w - 24, 25)
            e.panel(s, fondo, e.mezclar(e.PANEL_2, f.color_resalte, 0.5 * f.resalte.v), None, radio=7, alfa=200 * k)
            e.texto(s, f"{i + 1:>2}", (22 + x, y), 14, e.TENUE, mono=True, alfa=255 * k)
            e.texto(s, f.datos["dni"], (56 + x, y), 14, e.AMARILLO, mono=True, alfa=255 * k)
            e.texto(s, f.datos["nombre"], (170 + x, y), 14, e.TEXTO, alfa=255 * k)
            self._marca(s, f, 400 + x, y + 1, 14, 255 * k)


class PanelKb(Panel):
    """La clave de la urna generada por el SKGA, byte a byte."""

    titulo = "Clave de la urna Kb"
    subtitulo = "AES-256 · 32 bytes aleatorios"

    def __init__(self):
        """Sin clave."""
        super().__init__()
        self.kb = None
        self.huella = ""
        self.edad = 0.0
        self.dur = 1.6
        self.olvidada = Valor()
        self.destinos = []

    def generar(self, kb_hex, huella, dur=1.6):
        """Empieza la animación de generación."""
        self.kb, self.huella, self.edad, self.dur = kb_hex, huella, 0.0, dur

    def olvidar(self):
        """El SKGA borra Kb de su memoria."""
        self.olvidada.ir(1, 0.6)

    def anotar_destino(self, texto):
        """Apunta a quién se ha entregado Kb."""
        self.destinos.append(texto)

    def update(self, dt):
        """Avanza la generación."""
        super().update(dt)
        self.edad += dt
        self.olvidada.update(dt)

    def contenido(self, s, r, t):
        """Rejilla de 32 bytes, huella y destinos."""
        if not self.kb:
            e.texto(s, "esperando al SKGA…", r.center, 16, e.TENUE, ancla="center")
            return
        ancho_chip, alto_chip, sep = 52, 34, 8
        x0 = (r.w - (8 * ancho_chip + 7 * sep)) / 2
        for i in range(32):
            fila, col = divmod(i, 8)
            listo = self.edad >= self.dur * (0.35 + 0.65 * i / 31)
            par = self.kb[2 * i:2 * i + 2] if listo else ruido(2, HEX)
            color = e.AMARILLO if listo else e.mezclar(e.TENUE, e.VIOLETA, random.random())
            caja = pygame.Rect(x0 + col * (ancho_chip + sep), 52 + fila * (alto_chip + sep), ancho_chip, alto_chip)
            e.panel(s, caja, e.mezclar(e.PANEL_2, color, 0.18), color if listo else e.BORDE, radio=8)
            e.texto(s, par, caja.center, 18, color, mono=True, negrita=True, ancla="center")
        y = 52 + 4 * (alto_chip + sep) + 10
        if self.edad >= self.dur:
            e.texto(s, f"Kb = {self.kb[:16]}…{self.kb[-16:]}", (r.w / 2, y), 14, e.AMARILLO, mono=True, ancla="midtop")
            e.texto(s, f"huella pública SHA-256: {self.huella}", (r.w / 2, y + 22), 12, e.TENUE, mono=True, ancla="midtop")
        for i, destino in enumerate(self.destinos):
            e.texto(s, destino, (r.w / 2, y + 52 + 20 * i), 14, e.VERDE, ancla="midtop")
        if self.olvidada.v > 0.01:
            velo = pygame.Surface(r.size, pygame.SRCALPHA)
            velo.fill((*e.FONDO_1, int(150 * self.olvidada.v)))
            s.blit(velo, (0, 0))
            e.texto(s, "El SKGA ha olvidado Kb", (r.w / 2, r.h - 34), 16, e.ROJO, negrita=True,
                    ancla="center", alfa=255 * self.olvidada.v)


class Celda:
    """Celda de la matriz de la urna con efectos de cifrado y descifrado."""

    def __init__(self, valor=None, cifrada=False):
        """Celda con su valor (int, str Base64 o texto)."""
        self.valor = valor
        self.cifrada = cifrada
        self.espera = 0.0
        self.oculta = False
        self.revuelo = 0.0
        self.abierta = False
        self.claro = None
        self.destello = Valor()

    def revolver(self, dur, retardo=0.0, ocultar=True):
        """Tras ``retardo`` s (oculta o no) muestra ``dur`` s de datos cambiando."""
        self.espera, self.revuelo, self.oculta = retardo, dur, ocultar

    @property
    def visible(self):
        """False mientras espera oculta su turno."""
        return not (self.espera > 0 and self.oculta)

    @property
    def cambiando(self):
        """True mientras muestra datos aleatorios."""
        return self.espera > 0 or self.revuelo > 0

    def update(self, dt):
        """Avanza efectos."""
        if self.espera > 0:
            self.espera -= dt
        else:
            self.revuelo = max(0.0, self.revuelo - dt)
        self.destello.update(dt)


class PanelUrna(Panel):
    """La urna pública (urna.txt): fila 1, fila 2 cifrada, votos y escrutinio."""

    titulo = "Urna"
    subtitulo = "datos/urna.txt"

    def __init__(self):
        """Urna vacía."""
        super().__init__()
        self.alfas = []
        self.control = []
        self.votos = []
        self.extras = []
        self.resultado = None
        self.columna = None
        self.resalte_columna = Valor()
        self.columna_activa = None

    def poner_alfas(self, alfas, dur=1.0):
        """Fila 1: alfas apareciendo de uno en uno."""
        self.alfas = []
        for m, alfa in enumerate(alfas):
            celda = Celda(alfa)
            celda.revolver(0.25, dur * m / len(alfas))
            self.alfas.append(celda)

    def poner_control(self, celdas, dur=1.2):
        """Fila 2: E_Kb(0) en cada columna, con efecto de cifrado."""
        self.control = []
        for m, c in enumerate(celdas):
            celda = Celda(c, cifrada=True)
            celda.revolver(0.5, dur * m / len(celdas))
            self.control.append(celda)

    def recifrar(self, celdas, dur=0.9):
        """Toda la fila 2 se vuelve a cifrar con nonce nuevo."""
        for m, (celda, nueva) in enumerate(zip(self.control, celdas)):
            celda.valor = nueva
            celda.revolver(dur * 0.6, dur * 0.4 * m / len(celdas), ocultar=False)

    def anadir_voto(self, fila):
        """Añade una fila de voto con aparición."""
        celdas = [Celda(v) for v in fila]
        for m, c in enumerate(celdas):
            c.revolver(0.2, 0.03 * m)
        self.votos.append({"celdas": celdas, "entrada": Valor()})
        self.votos[-1]["entrada"].ir(1, 0.5, e.rebote)

    def resaltar_columna(self, h):
        """Marca la columna asignada al votante."""
        self.columna = h
        self.resalte_columna.ir(1, 0.4)

    def quitar_resalte(self):
        """Quita la marca de columna."""
        self.resalte_columna.ir(0, 0.4)

    def descifrar(self, m, valor):
        """Abre el candado de la celda m de la fila 2 y muestra su valor."""
        celda = self.control[m]
        celda.abierta, celda.claro = True, valor
        celda.revolver(0.35, ocultar=False)
        celda.destello.fijar(1)
        celda.destello.ir(0, 0.8)
        self.columna_activa = m

    def poner_extra(self, nombre, valores, color, pequeno=False):
        """Fila calculada en el escrutinio (sumas, diferencias)."""
        celdas = []
        for m, v in enumerate(valores):
            c = Celda(v)
            c.revolver(0.3, 0.06 * m)
            celdas.append(c)
        self.extras.append({"nombre": nombre, "celdas": celdas, "color": color, "pequeno": pequeno})

    def poner_resultado(self, columnas):
        """Fila final con el resultado de cada columna."""
        self.resultado = []
        for m, r in enumerate(columnas):
            c = Celda(r)
            c.revolver(0.0, 0.12 * m)
            self.resultado.append(c)

    def update(self, dt):
        """Anima todas las celdas."""
        super().update(dt)
        self.resalte_columna.update(dt)
        for celda in self._todas():
            celda.update(dt)
        for v in self.votos:
            v["entrada"].update(dt)

    def _todas(self):
        """Todas las celdas de la matriz."""
        yield from self.alfas
        yield from self.control
        for v in self.votos:
            yield from v["celdas"]
        for x in self.extras:
            yield from x["celdas"]
        yield from self.resultado or []

    def _filas(self):
        """Filas a dibujar en orden: (etiqueta, celdas, tipo, extra)."""
        filas = [("1 · α", self.alfas, "alfa", None), ("2 · E_Kb", self.control, "control", None)]
        filas += [(f"{i + 3} · voto", v["celdas"], "voto", v) for i, v in enumerate(self.votos)]
        filas += [(x["nombre"], x["celdas"], "extra", x) for x in self.extras]
        if self.resultado:
            filas.append(("resultado", self.resultado, "resultado", None))
        return filas

    def contenido(self, s, r, t):
        """Matriz con cabecera de columnas y filas animadas."""
        x0, ancho_et = 12, 86
        ancho_col = (r.w - x0 * 2 - ancho_et) / config.NUM_COLUMNAS
        y0 = 44
        for m in range(config.NUM_COLUMNAS):
            cx = x0 + ancho_et + ancho_col * (m + 0.5)
            activa = self.columna == m and self.resalte_columna.v > 0.01
            if activa:
                e.panel(s, (cx - ancho_col / 2 + 2, y0 - 6, ancho_col - 4, r.h - y0 - 4),
                        e.mezclar(e.PANEL, e.AMARILLO, 0.18), e.AMARILLO, radio=8,
                        alfa=200 * self.resalte_columna.v, grosor=2)
                e.texto(s, "h", (cx, y0 - 2), 13, e.AMARILLO, negrita=True, ancla="midbottom",
                        alfa=255 * self.resalte_columna.v)
            e.texto(s, f"{m + 1}", (cx, y0 + 7), 12, e.AMARILLO if activa else e.TENUE, ancla="center")
        filas = self._filas()
        alto = min(24.0, (r.h - y0 - 24) / max(1, len(filas)))
        for i, (etiqueta, celdas, tipo, extra) in enumerate(filas):
            y = y0 + 18 + i * alto
            entrada = extra["entrada"].v if tipo == "voto" else 1.0
            dx = (1 - entrada) * 60
            if tipo == "extra":
                color_et = extra["color"]
            else:
                color_et = {"control": e.MAGENTA, "resultado": e.TEXTO}.get(tipo, e.TENUE)
            e.texto(s, etiqueta, (x0 + 2 + dx, y + alto / 2), min(12, int(alto * 0.6)) + 1, color_et,
                    ancla="midleft", alfa=255 * min(1, entrada * 1.5))
            if tipo == "control":
                e.panel(s, (x0, y + 1, r.w - 2 * x0, alto - 2), e.MAGENTA, None, radio=6, alfa=26)
            for m, celda in enumerate(celdas):
                cx = x0 + ancho_et + ancho_col * (m + 0.5) + dx
                self._celda(s, celda, tipo, cx, y, ancho_col, alto, extra, t)

    def _celda(self, s, celda, tipo, cx, y, ancho, alto, extra, t):
        """Dibuja una celda según su tipo y estado."""
        if not celda.visible or celda.valor is None:
            return
        tam = max(9, min(11, int(alto * 0.55)))
        cy = y + alto / 2
        if tipo == "resultado":
            color = e.COLOR_RESULTADO.get(celda.valor, e.TEXTO)
            e.chip(s, (cx - ancho / 2 + 3, y + 1, ancho - 6, alto - 2), e.TEXTO_RESULTADO.get(celda.valor, celda.valor),
                   color, tam=tam, mono=False, relleno=0.35)
            return
        if tipo == "control":
            if celda.destello.v > 0.01:
                e.brillo(s, (cx, cy), 30, e.VERDE, celda.destello.v)
            abierta = celda.abierta and not celda.cambiando
            color = e.VERDE if abierta else e.MAGENTA
            c = iconos.candado(max(8, int(alto * 0.6)), color, abierta)
            s.blit(c, c.get_rect(midleft=(cx - ancho / 2 + 3, cy)))
            if abierta:
                texto = corto(celda.claro, 6)
            else:
                texto = ruido(5) if celda.cambiando else e.recortar(celda.valor, 5)
            e.texto(s, texto, (cx + alto * 0.3, cy), tam, color, mono=True, ancla="center")
            return
        if celda.cambiando:
            texto, color = ruido(7, string.digits), e.TENUE
        elif tipo == "extra" and extra["pequeno"] and isinstance(celda.valor, int) and celda.valor < 10**7:
            texto, color = e.miles(celda.valor), extra["color"]
        else:
            texto = corto(celda.valor, 7)
            color = extra["color"] if tipo == "extra" else (e.AMARILLO if tipo == "alfa" else e.TEXTO)
        e.texto(s, texto, (cx, cy), tam, color, mono=True, ancla="center")


class PanelVotante(Panel):
    """Lo que ocurre en el dispositivo del votante: papeleta, polinomio y error c."""

    titulo = "Votante"

    def __init__(self):
        """Sin votante."""
        super().__init__()
        self.reiniciar(None, None)

    def reiniciar(self, dni, nombre):
        """Nuevo turno."""
        self.dni, self.nombre = dni, nombre
        self.subtitulo = dni or ""
        self.titulo = f"Votante · {nombre}" if nombre else "Votante"
        self.columna = None
        self.coeficientes = []
        self.edad_coef = 0.0
        self.p_alfa_h = None
        self.cuenta = Valor()
        self.c = None
        self.opcion = None
        self.rango = None
        self.conjuntos = {}
        self.primo = 1
        self.marca_c = Valor()
        self.valor = None
        self.estado = None

    def update(self, dt):
        """Anima los valores."""
        super().update(dt)
        self.edad_coef += dt
        self.cuenta.update(dt)
        self.marca_c.update(dt)

    def poner_polinomio(self, coeficientes):
        """Coeficientes del polinomio recibido."""
        self.coeficientes, self.edad_coef = coeficientes, 0.0

    def poner_p(self, valor):
        """p(alfa_h) con efecto de cálculo."""
        self.p_alfa_h = valor
        self.cuenta.fijar(0)
        self.cuenta.ir(1, 0.8, e.salida)

    def poner_c(self, opcion, c, rango, conjuntos=None, p=None):
        """Error elegido, su conjunto C y los C_i sorteados en esta votación (dentro de Z_p)."""
        self.opcion, self.c, self.rango = opcion, c, rango
        self.conjuntos = conjuntos or {}
        # p es el primo aleatorio de esta votación; sin él, una cota que contenga todo lo dibujado
        extremos = [b for _, b in self.conjuntos.values()] + [c or 0]
        self.primo = p or (max(extremos) + 1)
        self.marca_c.fijar(0)
        self.marca_c.ir(1, 0.9, e.rebote)

    def contenido(self, s, r, t):
        """Columna, polinomio, p(alfa_h), error c y valor enviado."""
        if not self.dni:
            e.texto(s, "esperando al siguiente votante…", r.center, 15, e.TENUE, ancla="center")
            return
        x, y = 18, 42
        if self.columna is not None:
            e.texto(s, "columna secreta", (x, y), 12, e.TENUE)
            e.chip(s, (x + 104, y - 3, 46, 22), f"h={self.columna + 1}", e.AMARILLO, tam=13)
        if self.coeficientes:
            e.texto(s, f"p(x) de grado {len(self.coeficientes) - 1} en Z_p:", (x + 170, y), 12, e.TENUE)
            y += 24
            visibles = min(len(self.coeficientes), int(self.edad_coef / 0.05) + 1)
            ancho = (r.w - 2 * x) / 6
            for i in range(visibles):
                fila, col = divmod(i, 6)
                e.texto(s, f"a{i}={e.recortar(self.coeficientes[i], 7)}", (x + col * ancho, y + fila * 17), 11,
                        e.CIAN, mono=True)
            y += 42
        if self.p_alfa_h is not None:
            k = self.cuenta.v
            mostrado = str(self.p_alfa_h)
            visible = mostrado[:int(len(mostrado) * k)] + ruido(len(mostrado) - int(len(mostrado) * k), string.digits)
            e.texto(s, "p(α_h) =", (x, y), 14, e.TEXTO, negrita=True)
            e.texto(s, e.recortar(visible, 34), (x + 76, y + 1), 13, e.CIAN, mono=True)
            y += 24
        if self.c is not None:
            nombre = config.NOMBRE_OPCION[self.opcion]
            color = {config.OPCION_SI: e.VERDE, config.OPCION_NO: e.ROJO,
                     config.OPCION_NULO: e.NARANJA}.get(self.opcion, e.GRIS)
            e.texto(s, "papeleta:", (x, y), 14, e.TEXTO, negrita=True)
            e.chip(s, (x + 76, y - 2, 104, 22), nombre, color, tam=13, mono=False, relleno=0.4)
            c_txt = e.miles(self.c) if self.c < 10**7 else e.recortar(self.c, 14)
            e.texto(s, f"error c = {c_txt}", (x + 196, y + 1), 13, color, mono=True)
            y += 36
            self._barra_rangos(s, pygame.Rect(x, y, r.w - 2 * x, 16))
            y += 28
        if self.valor is not None:
            e.texto(s, "envía p(α_h) + c =", (x, y), 13, e.TEXTO, negrita=True)
            e.texto(s, e.recortar(self.valor, 26), (x + 150, y + 1), 13, e.MAGENTA, mono=True)
        if self.estado:
            texto, color = self.estado
            e.texto(s, texto, (r.w / 2, r.h - 16), 14, color, negrita=True, ancla="center")

    def _barra_rangos(self, s, barra):
        """Recta 0..p con los C_Sí y C_No sorteados (ancho mínimo para verse) y el punto c."""
        ancho_min = 34
        def px(v):
            """Posición x de un valor en la barra."""
            return barra.x + (barra.w - ancho_min) * v / self.primo
        pygame.draw.rect(s, e.PANEL_2, barra, border_radius=6)
        segmentos = []
        for codigo, col, nombre in ((config.OPCION_SI, e.VERDE, "C_Sí"), (config.OPCION_NO, e.ROJO, "C_No")):
            if codigo not in self.conjuntos:
                continue
            a, _ = self.conjuntos[codigo]
            seg = pygame.Rect(px(a), barra.y, ancho_min, barra.h)
            pygame.draw.rect(s, e.mezclar(e.PANEL_2, col, 0.45), seg, border_radius=6)
            e.texto(s, nombre, seg.center, 11, e.TEXTO, ancla="center")
            segmentos.append((codigo, seg))
        if self.c is None or self.opcion == config.OPCION_ABSTENCION:
            return
        dentro = [seg for codigo, seg in segmentos if codigo == self.opcion]
        if dentro:
            k = self.marca_c.v
            cx = dentro[0].centerx
            pygame.draw.line(s, e.AMARILLO, (cx, barra.y - 8 * k), (cx, barra.bottom + 2), 3)
            pygame.draw.circle(s, e.AMARILLO, (cx, barra.y - 8 * k), 5)
        else:
            e.texto(s, "fuera de C_Sí y C_No → nulo", (barra.right, barra.centery), 11, e.NARANJA,
                    ancla="midright")


class PanelEscrutinio(Panel):
    """Pasos del escrutinio y totales."""

    titulo = "Apertura y escrutinio"

    PASOS = [
        "La recogida cierra la urna",
        "Kb viaja cifrada de la recogida al recuento",
        "El recuento descifra la fila 2 con Kb",
        "Suma cada columna de votos",
        "Resta: Σ votos − fila 2 = error c",
        "Decodifica c → Sí / No / Abst. / Nulo",
    ]

    def __init__(self):
        """Sin pasos completados."""
        super().__init__()
        self.hechos = 0
        self.totales = None
        self.barras = {r: Valor() for r in config.RESULTADOS}
        self.ganador = None
        self.conjuntos = {}

    def poner_conjuntos(self, conjuntos):
        """C_i sorteados en esta votación: con ellos se decodifica cada c."""
        self.conjuntos = dict(conjuntos)

    def completar(self, n):
        """Marca como hechos los ``n`` primeros pasos."""
        self.hechos = max(self.hechos, n)

    def poner_totales(self, totales):
        """Empieza a crecer las barras de totales."""
        self.totales = totales
        for i, r in enumerate(config.RESULTADOS):
            self.barras[r].ir(totales[r], 1.2 + 0.15 * i, e.rebote)
        si, no = totales[config.RESULTADO_SI], totales[config.RESULTADO_NO]
        self.ganador = ("GANA EL SÍ", e.VERDE) if si > no else ("GANA EL NO", e.ROJO) if no > si else ("EMPATE", e.AMARILLO)

    def update(self, dt):
        """Anima las barras."""
        super().update(dt)
        for v in self.barras.values():
            v.update(dt)

    def contenido(self, s, r, t):
        """Lista de pasos y gráfico de barras."""
        for i, paso in enumerate(self.PASOS):
            y = 44 + i * 24
            hecho = i < self.hechos
            m = iconos.marca(16, True, e.VERDE) if hecho else None
            if m:
                s.blit(m, (18, y))
            else:
                pygame.draw.circle(s, e.BORDE, (26, y + 8), 7, 2)
            e.texto(s, paso, (44, y), 14, e.TEXTO if hecho else e.TENUE)
        y0 = 196
        if self.conjuntos:
            e.texto(s, "conjuntos C_i sorteados en esta votación:", (18, y0), 12, e.TENUE)
            for i, (codigo, nombre, color) in enumerate(((config.OPCION_SI, "C_Sí", e.VERDE),
                                                          (config.OPCION_NO, "C_No", e.ROJO))):
                if codigo in self.conjuntos:
                    a, b = self.conjuntos[codigo]
                    e.texto(s, f"{nombre} = [{e.recortar(a, 22)}, {e.recortar(b, 22)}]",
                            (18, y0 + 17 + i * 16), 12, color, mono=True)
            y0 += 56
        if not self.totales:
            return
        alto = 22 if self.conjuntos else 30
        maximo = max(1, config.NUM_COLUMNAS)
        for i, nombre in enumerate(config.RESULTADOS):
            y = y0 + i * (alto + 4)
            color = e.COLOR_RESULTADO[nombre]
            e.texto(s, e.TEXTO_RESULTADO[nombre], (18, y + alto / 2), 15, color, negrita=True, ancla="midleft")
            pista = pygame.Rect(90, y, r.w - 150, alto)
            pygame.draw.rect(s, e.PANEL_2, pista, border_radius=8)
            v = self.barras[nombre].v
            if v > 0.02:
                pygame.draw.rect(s, color, (pista.x, pista.y, max(8, pista.w * v / maximo), alto), border_radius=8)
            e.texto(s, str(round(v)), (pista.right + 14, y + alto / 2), 18, e.TEXTO, negrita=True, ancla="midleft")


def es_dni(nombre):
    """True si el nombre de entidad es un DNI (un votante)."""
    return len(nombre) == 9 and nombre[:8].isdigit()


def color_entidad(nombre):
    """Color de una entidad fija o de un votante."""
    return e.COLOR_ENTIDAD.get(nombre, e.NARANJA)


def transformar(origen, destino, k):
    """Texto a medio camino entre ``origen`` y ``destino`` (efecto de cifrado/descifrado)."""
    if k >= 1:
        return destino
    n = len(destino)
    hechos = int(n * max(0.0, k))
    ruido_n = min(5, n - hechos)
    resto = origen.ljust(n)[hechos + ruido_n:n]
    return destino[:hechos] + ruido(ruido_n) + resto


class PanelKyber(Panel):
    """Protagonista de la Actividad 4: las claves Kyber y el acuerdo de la clave AES.

    Modos:
    * «directorio»: claves de esta votación, pública (claves_publicas.json) y privada
      (memoria de cada entidad) de todas las entidades.
    * «acuerdo»: fichero + pasos del que abre la conversación + pasos del que la acepta,
      y debajo la conversación ya abierta con sus mensajes, que van SOLO con AES.
    """

    titulo = "Kyber (ML-KEM-768)"
    RECT = (20, 272, 1240, 368)
    X_FICHERO, X_EMISOR, X_RECEPTOR = 14, 346, 812
    ANCHO_FICHERO, ANCHO_EMISOR, ANCHO_RECEPTOR = 318, 444, 414
    Y_PASO, ALTO_PASO = 70, 54
    Y_SESION = 290

    def __init__(self):
        """Sin claves y sin conversación."""
        super().__init__()
        for v, n in zip((self.x, self.y, self.w, self.h), self.RECT):
            v.fijar(n)
        self.directorio = {}
        self.activo = False
        self.forzado = False
        self.msg = None
        self.pasos = {}
        self.mensajes = []
        self.edad = 0.0

    # --- control desde el director ------------------------------------------

    def colocar(self, rect=None):
        """Muestra el panel (siempre en la misma posición)."""
        self.activo = True

    def ocultar(self):
        """Deja de mostrarlo (salvo que el usuario lo haya fijado con C)."""
        self.activo = False

    def vaciar(self):
        """Nueva votación: no queda ninguna clave."""
        self.directorio = {}

    def publicar(self, entidad, publica, privada, huella):
        """Añade (o sustituye) el par de una entidad con animación."""
        entrada = Valor()
        entrada.ir(1, 0.5, e.salida)
        self.directorio.pop(entidad, None)
        self.directorio[entidad] = {"publica": publica, "privada": privada, "huella": huella, "entrada": entrada}

    def modo_directorio(self):
        """Muestra solo las claves de la votación."""
        self.msg = None
        self.colocar()

    def empezar_acuerdo(self, consulta):
        """Nueva conversación: el que la abre va a consultar la pública del otro."""
        self.msg = dict(consulta)
        self.pasos = {}
        self.mensajes = []
        self.colocar()

    def anotar(self, **datos):
        """Añade datos del acuerdo en curso (clave AES, secreto, kem, privada…)."""
        if self.msg is not None:
            self.msg.update(datos)

    def paso(self, n):
        """Revela el paso ``n`` (9 = conversación abierta)."""
        self.pasos[n] = self.edad

    def es_conversacion(self, a, b):
        """True si (a, b) es la conversación que se está enseñando y ya está abierta."""
        return self.msg is not None and 9 in self.pasos and {a, b} == {self.msg["emisor"], self.msg["receptor"]}

    def mensaje_enviado(self, emisor, receptor, seq):
        """Un mensaje de la conversación sale cifrado con AES (aún no se sabe qué es)."""
        self.mensajes.append({"clave": (emisor, receptor, seq), "emisor": emisor, "receptor": receptor,
                              "seq": seq, "tipo": None, "edad": self.edad})
        self.mensajes = self.mensajes[-6:]
        self.colocar()

    def mensaje_recibido(self, emisor, receptor, seq, tipo):
        """El receptor lo descifra con la clave AES de la conversación."""
        for m in self.mensajes:
            if m["clave"] == (emisor, receptor, seq):
                m["tipo"], m["edad"] = tipo, self.edad

    @property
    def en_mensaje(self):
        """True si hay un acuerdo/conversación que el director va contando."""
        return self.activo and self.msg is not None

    @property
    def dibuja_mensaje(self):
        """True si se dibuja el acuerdo; con C fijado se ven las claves completas."""
        return self.en_mensaje and not self.forzado

    # --- posiciones absolutas para los voladores -----------------------------

    def posicion_fila(self, entidad):
        """Centro de la fila de ``entidad`` (coordenadas de pantalla)."""
        nombres = list(self.directorio)
        i = nombres.index(entidad) if entidad in nombres else len(nombres)
        r = pygame.Rect(self.RECT)
        if self.dibuja_mensaje:
            return (r.x + self.X_FICHERO + 170, r.y + 84 + 17 * i)
        return (r.x + 360, r.y + 96 + 17 * i)

    def posicion_paso(self, n):
        """Punto donde aparece el valor del paso ``n``."""
        r = pygame.Rect(self.RECT)
        if n <= 4:
            x, i = self.X_EMISOR + self.ANCHO_EMISOR / 2, n - 1
        else:
            x, i = self.X_RECEPTOR + self.ANCHO_RECEPTOR / 2, n - 5
        return (r.x + x, r.y + self.Y_PASO + i * self.ALTO_PASO + 31)

    # --- animación y dibujo ---------------------------------------------------

    def update(self, dt):
        """Opacidad según si hay algo que enseñar y animación de filas."""
        super().update(dt)
        self.edad += dt
        objetivo = 1.0 if (self.activo or self.forzado) else 0.0
        if self.alfa.destino != objetivo:
            self.alfa.ir(objetivo, 0.35)
        for fila in self.directorio.values():
            fila["entrada"].update(dt)

    def draw(self, s, t):
        """Como cualquier panel, pero opaco: tapa a los paneles de la fase mientras habla Kyber."""
        if self.alfa.v < 0.02:
            return
        r = self.rect
        self._poner_subtitulo()
        capa = pygame.Surface(r.size, pygame.SRCALPHA)
        e.panel(capa, capa.get_rect(), e.FONDO_1, e.VIOLETA, radio=16, alfa=255, grosor=2)
        e.panel(capa, capa.get_rect(), e.PANEL, None, radio=16, alfa=200)
        e.texto(capa, self.titulo, (18, 12), 17, e.VIOLETA, negrita=True)
        if self.subtitulo:
            e.texto(capa, self.subtitulo, (capa.get_width() - 18, 15), 12, e.TENUE, mono=True, ancla="topright")
        self.contenido(capa, capa.get_rect(), t)
        capa.set_alpha(int(255 * self.alfa.v))
        s.blit(capa, r)

    def _poner_subtitulo(self):
        """Subtítulo según el modo."""
        if self.dibuja_mensaje:
            self.subtitulo = "Kyber solo al abrir la conversación: acuerda la clave AES · después, todo con AES"
        else:
            self.subtitulo = "claves de ESTA votación · las emite el ADMIN (Entidad Certificadora) · cambian en cada votación"

    def contenido(self, s, r, t):
        """Claves de la votación o acuerdo + conversación."""
        if self.dibuja_mensaje:
            self._fichero_compacto(s)
            self._columna_emisor(s)
            self._columna_receptor(s)
            self._conversacion(s)
        else:
            self._claves_completas(s, r)

    def _claves_completas(self, s, r):
        """Pública (en claves_publicas.json) y privada (en memoria) de cada entidad."""
        x_pub, x_priv = 150, 690
        e.texto(s, f"pública → datos/{config.RUTA_CLAVES_PUBLICAS.name}", (x_pub, 44), 13, e.CIAN,
                negrita=True, mono=True)
        e.texto(s, f"privada → solo en su memoria (copia: datos/{config.DIR_CLAVES_KYBER.name}/privadas/)",
                (x_priv, 44), 13, e.ROJO, negrita=True, mono=True)
        e.texto(s, f"{config.KYBER_TAM_PUBLICA} B", (x_pub, 62), 11, e.TENUE)
        e.texto(s, f"{config.KYBER_TAM_PRIVADA} B", (x_priv, 62), 11, e.TENUE)
        y = 88
        for nombre, fila in self.directorio.items():
            k = fila["entrada"].v
            dx = -(1 - k) * 40
            if k < 1:
                e.brillo(s, (r.w / 2, y), 300, e.AMARILLO, 0.6 * (1 - k))
            e.texto(s, nombre, (24 + dx, y - 8), 13, color_entidad(nombre), negrita=True, mono=True, alfa=255 * k)
            e.texto(s, e.recortar(fila["publica"], 70), (x_pub + dx, y - 8), 12, e.CIAN, mono=True, alfa=255 * k)
            e.texto(s, e.recortar(fila["privada"], 70), (x_priv + dx, y - 8), 12, e.ROJO, mono=True, alfa=255 * k)
            y += 17
        if not self.directorio:
            e.texto(s, "(aún no hay claves: la Entidad Certificadora está emitiendo los pares)", (r.w / 2, 160), 15, e.TENUE,
                    ancla="center")

    def _fichero_compacto(self, s):
        """Columna izquierda: el fichero con la entrada del receptor resaltada."""
        x0, w = self.X_FICHERO, self.ANCHO_FICHERO
        caja = pygame.Rect(x0, 42, w, 314)
        e.panel(s, caja, e.PANEL_2, e.CIAN, radio=10, alfa=200)
        e.texto(s, f"datos/{config.RUTA_CLAVES_PUBLICAS.name}", (x0 + 12, 50), 13, e.CIAN, negrita=True, mono=True)
        receptor = self.msg.get("receptor")
        y = 76
        for nombre, fila in self.directorio.items():
            elegida = nombre == receptor
            if elegida:
                pulso = 0.5 + 0.5 * math.sin(self.edad * 6)
                e.panel(s, (x0 + 6, y - 2, w - 12, 17), e.mezclar(e.PANEL, e.AMARILLO, 0.35), e.AMARILLO, radio=5,
                        alfa=170 + 60 * pulso)
            color = e.AMARILLO if elegida else color_entidad(nombre)
            e.texto(s, f'"{nombre}":', (x0 + 12, y), 12, color, negrita=elegida, mono=True)
            e.texto(s, f'"{e.recortar(fila["publica"], 22)}"', (x0 + 118, y), 11,
                    e.AMARILLO if elegida else e.TENUE, mono=True)
            y += 17
        e.texto(s, "fichero público: lo lee cualquiera", (x0 + w / 2, 338), 11, e.TENUE, ancla="center")

    def _cabecera_columna(self, s, x, w, rol, nombre):
        """Título de la columna de cada extremo."""
        color = color_entidad(nombre)
        e.texto(s, rol, (x, 44), 12, e.TENUE, negrita=True)
        e.texto(s, nombre, (x + e.ancho_texto(rol, 12, True) + 8, 42), 15, color, negrita=True)
        pygame.draw.line(s, e.mezclar(e.PANEL, color, 0.6), (x, 64), (x + w, 64), 2)

    def _paso(self, s, n, x, w, etiqueta, valor, color, transformacion=None):
        """Dibuja el paso ``n`` (etiqueta + caja con el valor) si ya se ha revelado."""
        if n not in self.pasos:
            return
        edad = self.edad - self.pasos[n]
        a = min(1.0, edad / 0.35)
        actual = n == max(p for p in self.pasos if p <= 8)
        y = self.Y_PASO + ((n - 1) if n <= 4 else (n - 5)) * self.ALTO_PASO
        e.texto(s, etiqueta, (x, y), 13, e.TEXTO if actual else e.TENUE, negrita=actual, alfa=255 * a)
        caja = pygame.Rect(x, y + 19, w, 25)
        if transformacion:
            origen, color_origen = transformacion
            k = max(0.0, min(1.0, (edad - 0.25) / 1.1))
            valor = transformar(origen, valor, k)
            color = e.mezclar(color_origen, color, k)
        if actual and 9 not in self.pasos:
            e.brillo(s, caja.center, w * 0.55, color, 0.35 + 0.15 * math.sin(self.edad * 5))
        e.panel(s, caja, e.mezclar(e.PANEL, color, 0.16), color if actual else e.mezclar(e.BORDE, color, 0.4),
                radio=7, alfa=235 * a)
        e.texto(s, valor, (caja.x + 10, caja.centery), 12, color, mono=True, ancla="midleft", alfa=255 * a)

    def _columna_emisor(self, s):
        """Pasos 1-4: pública del otro, clave AES en claro, encapsulado y cifrado de la clave."""
        m, x, w = self.msg, self.X_EMISOR, self.ANCHO_EMISOR
        self._cabecera_columna(s, x, w, "ABRE LA CONVERSACIÓN", m["emisor"])
        receptor = m["receptor"]
        largo = 52
        self._paso(s, 1, x, w, f"① Lee del fichero la clave PÚBLICA de {receptor}",
                   f"pk = {e.recortar(m['publica'], largo - 14)} ({len(m['publica']) // 2} B)", e.CIAN)
        if "clave_aes" in m:
            self._paso(s, 2, x, w, "② Genera la clave AES de la conversación: TEXTO PLANO",
                       f"K = {e.recortar(m['clave_aes'], largo)}", e.AMARILLO)
            self._paso(s, 3, x, w, f"③ Kyber.Encapsular(pk de {receptor}) → secreto s + kem",
                       f"s = {e.recortar(m['secreto'], 20)}  kem = {e.recortar(m['kem'], 20)}", e.VERDE)
            self._paso(s, 4, x, w, "④ Cifra la clave AES con s (AES-GCM) → K'",
                       f"K' = {e.recortar(m['clave_cifrada'], largo - 1)}", e.MAGENTA,
                       (f"K = {e.recortar(m['clave_aes'], largo)}", e.AMARILLO))

    def _columna_receptor(self, s):
        """Pasos 5-8: llegada, clave privada, desencapsulado y clave AES recuperada."""
        m, x, w = self.msg, self.X_RECEPTOR, self.ANCHO_RECEPTOR
        self._cabecera_columna(s, x, w, "ACEPTA", m["receptor"])
        if 5 not in self.pasos:
            return
        self._paso(s, 5, x, w, "⑤ Recibe UNA sola vez: kem + K'",
                   f"kem {e.recortar(m['kem'], 16)} · K' {e.recortar(m['clave_cifrada'], 16)}", e.MAGENTA)
        if "privada" in m:
            self._paso(s, 6, x, w, "⑥ Usa SU clave PRIVADA (solo en su memoria)",
                       f"    sk = {e.recortar(m['privada'], 40)}", e.ROJO)
            if 6 in self.pasos:
                candado = iconos.candado(18, e.ROJO)
                s.blit(candado, (x + 8, self.Y_PASO + self.ALTO_PASO + 22))
            self._paso(s, 7, x, w, "⑦ Kyber.Desencapsular(sk, kem) → s",
                       f"s = {e.recortar(m['secreto'], 26)}  ✔ el mismo", e.VERDE)
            self._paso(s, 8, x, w, "⑧ Descifra K' con s → clave AES en claro",
                       f"K = {e.recortar(m['clave_aes'], 42)} ✔", e.AMARILLO,
                       (f"K' = {e.recortar(m['clave_cifrada'], 47)}", e.MAGENTA))

    def _conversacion(self, s):
        """Franja inferior: conversación abierta y sus mensajes, cifrados solo con AES."""
        if 9 not in self.pasos:
            return
        m = self.msg
        a = min(1.0, (self.edad - self.pasos[9]) / 0.4)
        x, w = self.X_EMISOR, self.X_RECEPTOR + self.ANCHO_RECEPTOR - self.X_EMISOR
        caja = pygame.Rect(x, self.Y_SESION, w, 64)
        e.panel(s, caja, e.mezclar(e.PANEL, e.VERDE, 0.14), e.VERDE, radio=10, alfa=235 * a, grosor=2)
        candado = iconos.candado(18, e.VERDE)
        s.blit(candado, (x + 10, caja.y + 7))
        e.texto(s, f"Conversación {m['emisor']} ↔ {m['receptor']} abierta · los dos tienen K "
                   f"({m.get('huella_sesion', '')}) · los mensajes van SOLO con AES-GCM y K, sin Kyber",
                (x + 34, caja.y + 9), 13, e.VERDE, negrita=True, alfa=255 * a)
        cx = x + 10
        for msg in self.mensajes:
            flecha = "→" if msg["emisor"] == m["emisor"] else "←"
            if msg["tipo"] is None:
                texto, color = f"seq{msg['seq']} {flecha} AES_K(▒▒▒▒)", e.MAGENTA
            else:
                texto, color = f"seq{msg['seq']} {flecha} {msg['tipo']} ✔", e.VERDE
            ancho = e.ancho_texto(texto, 11, mono=True) + 18
            if cx + ancho > x + w - 6:
                break
            k = min(1.0, (self.edad - msg["edad"]) / 0.3)
            e.chip(s, (cx, caja.y + 34, ancho, 22), texto, color, tam=11, alfa=255 * k * a)
            cx += ancho + 6
        if not self.mensajes:
            e.texto(s, "esperando el primer mensaje…", (x + 14, caja.y + 38), 12, e.TENUE, alfa=255 * a)

class Escena:
    """Todo lo que se ve durante la simulación."""

    def __init__(self):
        """Estaciones, paneles y capas vacías."""
        self.estaciones = {n: Estacion(n) for n in X_ESTACION}
        self.paneles = {"lista": PanelLista(), "censo": PanelCenso(), "kb": PanelKb(), "urna": PanelUrna(),
                        "votante": PanelVotante(), "escrutinio": PanelEscrutinio(),
                        "kyber": PanelKyber()}
        self.enlaces = {}
        self.objetos = []
        self.encima = []
        self.particulas = Particulas()
        self.fase = 0
        self.narracion = ""
        self.edad_narracion = 0.0
        self.cable = []
        self.t = 0.0

    def estacion(self, entidad):
        """Estación de una entidad (los DNI van a la del votante)."""
        return self.estaciones.get(entidad, self.estaciones["VOTANTE"])

    def poner_fase(self, n):
        """Recoloca los paneles para la fase ``n``."""
        self.fase = n
        disposicion = DISPOSICION.get(n, {})
        for nombre, p in self.paneles.items():
            if nombre in disposicion:
                p.colocar(disposicion[nombre])
            else:
                p.ocultar()

    def narrar(self, texto):
        """Cambia el texto de la barra inferior."""
        if texto != self.narracion:
            self.narracion, self.edad_narracion = texto, 0.0

    def al_cable(self, texto, color=e.MAGENTA):
        """Añade una línea al monitor de lo que viaja por la red."""
        self.cable.append((texto, color))
        self.cable = self.cable[-2:]

    def abrir_enlace(self, a, b, huella):
        """Muestra el canal entre dos entidades."""
        clave = frozenset((a, b))
        self.enlaces[clave] = Enlace(self.estacion(a), self.estacion(b), huella)

    def cerrar_enlace(self, a, b):
        """Desvanece el canal entre dos entidades."""
        enlace = self.enlaces.get(frozenset((a, b)))
        if enlace:
            enlace.cerrar()

    def anadir(self, objeto, encima=False):
        """Añade un objeto animado a la escena."""
        (self.encima if encima else self.objetos).append(objeto)
        return objeto

    def update(self, dt):
        """Avanza todas las animaciones."""
        self.t += dt
        self.edad_narracion += dt
        for est in self.estaciones.values():
            est.update(dt)
        for p in self.paneles.values():
            p.update(dt)
        for enlace in list(self.enlaces.values()):
            enlace.update(dt)
        self.enlaces = {k: v for k, v in self.enlaces.items() if v.vivo}
        for capa in (self.objetos, self.encima):
            for o in list(capa):
                o.update(dt)
            capa[:] = [o for o in capa if o.vivo]
        self.particulas.update(dt)

    def draw(self, s):
        """Dibuja paneles, red, objetos y partículas."""
        for p in self.paneles.values():
            p.draw(s, self.t)
        for enlace in self.enlaces.values():
            enlace.draw(s, self.t)
        for est in self.estaciones.values():
            est.draw(s, self.t)
        self.particulas.draw(s)
        for o in self.objetos:
            o.draw(s, self.t)
        for o in self.encima:
            o.draw(s, self.t)
