"""Ventana principal: pantalla de título, simulación animada y final.

Controles: C claves públicas · K Kyber detallado/rápido · Espacio pausa · ←/→ velocidad · T terminar votación · F11 pantalla completa · Esc menú.
"""

import math
import os
import random

import pygame

import config
from interfaz.grafica import estilo as e
from interfaz.grafica import iconos
from interfaz.grafica.director import Director
from interfaz.grafica.escena import Escena, Valor
from interfaz.grafica.papeleta import Papeleta
from interfaz.grafica.puente import Puente

VELOCIDADES = [0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0]
VELOCIDAD_INICIAL = 2
VELOCIDAD_AUTOMATICA = 3
FASES = ["Censo", "Claves", "Votación", "Escrutinio"]


class Boton:
    """Botón con brillo al pasar el ratón."""

    def __init__(self, rect, texto, color, accion, tam=18):
        """Botón en ``rect`` que ejecuta ``accion`` al pulsarlo."""
        self.rect, self.texto, self.color, self.accion, self.tam = pygame.Rect(rect), texto, color, accion, tam
        self.encima = Valor()

    def manejar(self, evento):
        """Detecta el clic."""
        if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1 and self.rect.collidepoint(evento.pos):
            self.accion()
            return True
        return False

    def update(self, dt, raton):
        """Anima el brillo."""
        objetivo = 1 if self.rect.collidepoint(raton) else 0
        if objetivo != self.encima.destino:
            self.encima.ir(objetivo, 0.15)
        self.encima.update(dt)

    def draw(self, s):
        """Dibuja el botón."""
        k = self.encima.v
        if k > 0.01:
            e.brillo(s, self.rect.center, self.rect.w * 0.6, self.color, k * 0.8)
        e.panel(s, self.rect, e.mezclar(e.PANEL, self.color, 0.18 + 0.25 * k), self.color, radio=self.rect.h // 2, grosor=2)
        e.texto(s, self.texto, self.rect.center, self.tam, e.TEXTO, negrita=True, ancla="center")


class App:
    """Bucle de pygame con sus estados: título, simulación y final."""

    def __init__(self, capturas=None, automatico_directo=None, cerrar_al_terminar=False, velocidad=None):
        """Abre la ventana. Los argumentos extra sirven para demos y capturas."""
        pygame.init()
        e.reiniciar_caches()
        iconos.reiniciar_cache()
        pygame.display.set_caption("Urna electrónica · Borrell y Rifà")
        self.pantalla = pygame.display.set_mode((e.ANCHO, e.ALTO), pygame.SCALED | pygame.RESIZABLE)
        icono = iconos.urna(64, e.CIAN)
        pygame.display.set_icon(icono)
        self.reloj = pygame.time.Clock()
        self.fondo = e.degradado((e.ANCHO, e.ALTO), e.FONDO_1, e.FONDO_2)
        self.estrellas = [[random.uniform(0, e.ANCHO), random.uniform(0, e.ALTO), random.uniform(4, 18),
                           random.uniform(0.5, 1.6)] for _ in range(90)]
        self.t = 0.0
        self.estado = "titulo"
        self.velocidad = VELOCIDAD_INICIAL if velocidad is None else velocidad
        self.pausado = False
        self.escena = None
        self.director = None
        self.puente = None
        self.papeleta = None
        self.final = None
        self.error = None
        self.capturas = capturas
        self.cada_captura = 1.5
        self.siguiente_captura = 0.0
        self.num_captura = 0
        self.cerrar_al_terminar = cerrar_al_terminar
        self.automatico_directo = automatico_directo
        self.corriendo = True
        centro = e.ANCHO // 2
        self.botones_titulo = [
            Boton((centro - 240, 430, 480, 56), "Empezar: tú rellenas las papeletas", e.CIAN, lambda: self.iniciar(False)),
            Boton((centro - 240, 500, 480, 56), "Demo automática (ejemplo del enunciado)", e.VIOLETA, lambda: self.iniciar(True)),
            Boton((centro - 240, 570, 480, 48), "Salir", e.ROJO, self.salir, 16),
        ]
        self.botones_final = [
            Boton((e.ANCHO - 420, 660, 190, 44), "Repetir", e.CIAN, self.repetir, 16),
            Boton((e.ANCHO - 220, 660, 190, 44), "Menú", e.VIOLETA, self.al_titulo, 16),
        ]
        self.boton_terminar = Boton((e.ANCHO - 250, 660, 230, 44), "Terminar votación [T]", e.NARANJA,
                                    self.terminar_votacion, 15)

    def salir(self):
        """Cierra la aplicación."""
        self._detener()
        self.corriendo = False

    def _detener(self):
        """Cancela la votación en curso, si la hay."""
        if self.puente:
            self.puente.cancelar()

    def al_titulo(self):
        """Vuelve a la pantalla de título."""
        self._detener()
        self.estado = "titulo"
        self.escena = self.director = self.papeleta = self.final = self.error = None

    def iniciar(self, automatico):
        """Arranca una votación nueva con la lógica común en segundo plano."""
        self._detener()
        self.escena = Escena()
        self.director = Director(self.escena, self)
        self.puente = Puente(automatico)
        self.papeleta = self.final = self.error = None
        self.velocidad = VELOCIDAD_AUTOMATICA if automatico else VELOCIDAD_INICIAL
        self.estado = "simulacion"
        self.puente.iniciar()

    def terminar_votacion(self):
        """Termina la votación en este momento: nadie más vota y se pasa al recuento."""
        if self.puente and self.puente.puede_terminar:
            self.puente.terminar_votacion()

    def _puede_terminar(self):
        """True si hay que mostrar el botón de terminar la votación."""
        return self.puente is not None and self.final is None and self.puente.puede_terminar

    def repetir(self):
        """Nueva votación en el mismo modo que la anterior."""
        self.iniciar(self.puente.automatico_inicial)

    def abrir_papeleta(self, datos):
        """El director pide al usuario que rellene la papeleta."""
        def automatico():
            """Pasa a votación automática y acelera."""
            self.puente.votar_resto_automatico()
            self.puente.responder(None)
            self.velocidad = max(self.velocidad, VELOCIDAD_AUTOMATICA)
        self.papeleta = Papeleta(datos, self.puente.responder, automatico, self.terminar_votacion)
        return self.papeleta

    def mostrar_final(self, resultado):
        """Pantalla final con el ganador y confeti."""
        self.final = {"resultado": resultado, "edad": 0.0}
        for _ in range(6):
            self.escena.particulas.emitir(random.uniform(200, 1080), 120, random.choice(
                [e.VERDE, e.CIAN, e.AMARILLO, e.MAGENTA, e.VIOLETA]), 30, 380, 2.6, 4, 260)

    def mostrar_error(self, mensaje):
        """Muestra un error de la lógica."""
        self.error = mensaje

    def manejar(self, evento):
        """Eventos de teclado y ratón."""
        if evento.type == pygame.QUIT:
            self.salir()
            return
        if evento.type == pygame.KEYDOWN and evento.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
            return
        if self.estado == "titulo":
            if evento.type == pygame.KEYDOWN and evento.key == pygame.K_ESCAPE:
                self.salir()
            elif evento.type == pygame.KEYDOWN and evento.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.iniciar(False)
            for b in self.botones_titulo:
                if b.manejar(evento):
                    break
            return
        if self.papeleta and not self.papeleta.terminada:
            self.papeleta.manejar(evento)
            return
        if evento.type == pygame.KEYDOWN:
            if evento.key == pygame.K_ESCAPE:
                self.al_titulo()
            elif evento.key == pygame.K_SPACE:
                self.pausado = not self.pausado
            elif evento.key == pygame.K_t:
                self.terminar_votacion()
            elif evento.key == pygame.K_c:
                panel = self.escena.paneles["kyber"]
                panel.forzado = not panel.forzado
            elif evento.key == pygame.K_k:
                self.director.kyber_detallado = not self.director.kyber_detallado
            elif evento.key in (pygame.K_RIGHT, pygame.K_PLUS, pygame.K_KP_PLUS):
                self.velocidad = min(len(VELOCIDADES) - 1, self.velocidad + 1)
            elif evento.key in (pygame.K_LEFT, pygame.K_MINUS, pygame.K_KP_MINUS):
                self.velocidad = max(0, self.velocidad - 1)
        if self.final:
            for b in self.botones_final:
                if b.manejar(evento):
                    break
        elif self._puede_terminar():
            self.boton_terminar.manejar(evento)

    def update(self, dt):
        """Avanza el estado actual."""
        self.t += dt
        raton = pygame.mouse.get_pos()
        for estrella in self.estrellas:
            estrella[1] -= estrella[2] * dt
            if estrella[1] < 0:
                estrella[0], estrella[1] = random.uniform(0, e.ANCHO), e.ALTO
        if self.estado == "titulo":
            for b in self.botones_titulo:
                b.update(dt, raton)
            if self.automatico_directo is not None:
                self.iniciar(self.automatico_directo)
                self.automatico_directo = None
            return
        while not self.puente.cola.empty():
            self.director.recibir(*self.puente.cola.get_nowait())
        paso = 0.0 if self.pausado else dt * VELOCIDADES[self.velocidad]
        if self.papeleta:
            if self.capturas and self.papeleta.elegida is None and self.papeleta.edad > 1.6:
                self.papeleta.encima = self.papeleta.elegida = self.num_captura % 4
            self.papeleta.update(dt)
            if self.papeleta.terminada and self.papeleta.edad_marca > 0.7 or (
                    self.papeleta.terminada and self.papeleta.elegida is None):
                self.papeleta = None
        self.director.update(paso)
        self.escena.update(paso)
        self.boton_terminar.update(dt, raton)
        if self.final:
            self.final["edad"] += dt
            for b in self.botones_final:
                b.update(dt, raton)
            if self.cerrar_al_terminar and self.final["edad"] > 4:
                self.salir()

    def draw(self):
        """Dibuja el fotograma."""
        s = self.pantalla
        s.blit(self.fondo, (0, 0))
        self._dibujar_fondo(s)
        if self.estado == "titulo":
            self._dibujar_titulo(s)
        else:
            self.escena.draw(s)
            self._barra_superior(s)
            self._barra_inferior(s)
            if self.final:
                self._dibujar_final(s)
            if self.papeleta:
                self.papeleta.draw(s)
            if self.error:
                self._dibujar_error(s)
            if self.pausado:
                e.texto(s, "PAUSA", (e.ANCHO / 2, 250), 42, e.AMARILLO, negrita=True, ancla="center",
                        alfa=180 + 75 * math.sin(self.t * 4))
        pygame.display.flip()
        if self.capturas and self.t >= self.siguiente_captura:
            self.siguiente_captura = self.t + self.cada_captura
            os.makedirs(self.capturas, exist_ok=True)
            pygame.image.save(s, os.path.join(self.capturas, f"captura_{self.num_captura:03d}.png"))
            self.num_captura += 1

    def _dibujar_fondo(self, s):
        """Rejilla tenue y partículas flotantes."""
        color = e.mezclar(e.FONDO_1, e.BORDE, 0.18)
        desfase = (self.t * 8) % 40
        for x in range(0, e.ANCHO, 40):
            pygame.draw.line(s, color, (x, 0), (x, e.ALTO))
        for y in range(0, e.ALTO + 40, 40):
            pygame.draw.line(s, color, (0, y - desfase), (e.ANCHO, y - desfase))
        for x, y, _, tam in self.estrellas:
            pygame.draw.circle(s, e.mezclar(e.FONDO_2, e.CIAN, 0.35), (x, y), tam)

    def _dibujar_titulo(self, s):
        """Pantalla de inicio."""
        cx = e.ANCHO / 2
        e.brillo(s, (cx, 200), 260, e.CIAN, 0.55 + 0.15 * math.sin(self.t * 2))
        urna = iconos.urna(170, e.CIAN, True)
        s.blit(urna, urna.get_rect(center=(cx, 190 + math.sin(self.t * 2) * 6)))
        for i, ent in enumerate(("ADMIN", "SKGA", "RECUENTO", "VOTANTE")):
            a = self.t * 0.6 + i * math.pi / 2
            x, y = cx + math.cos(a) * 250, 200 + math.sin(a) * 70
            ic = iconos.de_entidad(ent, 54, e.COLOR_ENTIDAD[ent])
            s.blit(ic, ic.get_rect(center=(x, y)))
        e.texto(s, "URNA ELECTRÓNICA", (cx, 300), 56, e.TEXTO, negrita=True, ancla="midtop")
        e.texto(s, "Esquema de Borrell y Rifà  ·  AES-256-GCM protegido con Kyber (ML-KEM-768)", (cx, 372), 18, e.TENUE, ancla="midtop")
        for b in self.botones_titulo:
            b.draw(s)
        e.texto(s, "C: claves públicas   ·   K: Kyber detallado/rápido   ·   Espacio: pausa   ·   ← →: velocidad   "
                   "·   F11: pantalla completa   ·   Esc: menú",
                (cx, e.ALTO - 22), 13, e.TENUE, ancla="center")

    def _barra_superior(self, s):
        """Título, fases y velocidad."""
        e.panel(s, (0, 0, e.ANCHO, 60), e.FONDO_1, None, radio=0, alfa=220)
        pygame.draw.line(s, e.BORDE, (0, 60), (e.ANCHO, 60))
        e.texto(s, "URNA ELECTRÓNICA", (20, 18), 20, e.TEXTO, negrita=True)
        x = 280
        for i, nombre in enumerate(FASES, start=1):
            activa, hecha = self.escena.fase == i, self.escena.fase > i
            color = e.CIAN if activa else e.VERDE if hecha else e.BORDE
            ancho = e.ancho_texto(nombre, 14, True) + 52
            caja = pygame.Rect(x, 14, ancho, 32)
            if activa:
                e.brillo(s, caja.center, ancho * 0.7, e.CIAN, 0.5 + 0.2 * math.sin(self.t * 4))
            e.panel(s, caja, e.mezclar(e.PANEL, color, 0.25 if activa else 0.08), color, radio=16, grosor=2)
            pygame.draw.circle(s, color, (caja.x + 18, caja.centery), 10)
            e.texto(s, str(i), (caja.x + 18, caja.centery), 13, e.FONDO_1, negrita=True, ancla="center")
            e.texto(s, nombre, (caja.x + 34, caja.centery), 14, e.TEXTO if activa or hecha else e.TENUE,
                    negrita=True, ancla="midleft")
            if i < len(FASES):
                pygame.draw.line(s, e.BORDE, (caja.right + 4, caja.centery), (caja.right + 16, caja.centery), 2)
            x = caja.right + 20
        estado = "PAUSA" if self.pausado else f"×{VELOCIDADES[self.velocidad]:g}"
        e.texto(s, f"velocidad {estado}", (e.ANCHO - 20, 14), 14, e.AMARILLO, negrita=True, ancla="topright")
        modo = "detallado" if self.director.kyber_detallado else "rápido"
        e.texto(s, f"C claves públicas · K Kyber {modo} · Espacio pausa · ← → velocidad · T terminar · Esc menú",
                (e.ANCHO - 20, 36), 11, e.TENUE, ancla="topright")

    def _barra_inferior(self, s):
        """Narración y monitor de lo que viaja por la red."""
        caja = pygame.Rect(0, 646, e.ANCHO, e.ALTO - 646)
        e.panel(s, caja, e.FONDO_1, None, radio=0, alfa=225)
        pygame.draw.line(s, e.BORDE, caja.topleft, caja.topright)
        texto = self.escena.narracion
        visibles = int(self.escena.edad_narracion * 90)
        e.texto(s, texto[:visibles], (20, caja.y + 9), 17, e.TEXTO)
        con_boton = self._puede_terminar()
        if self.escena.cable:
            linea, color = self.escena.cable[-1]
            e.texto(s, e.recortar(linea, 140 if con_boton else 150), (20, caja.y + 38), 12, color, mono=True)
        if self.final:
            for b in self.botones_final:
                b.draw(s)
        elif con_boton:
            self.boton_terminar.draw(s)

    def _dibujar_final(self, s):
        """Cartel con el ganador sobre la red."""
        resultado = self.final["resultado"]
        k = e.rebote(min(1.0, self.final["edad"] / 0.6))
        totales = resultado["totales"]
        si, no = totales[config.RESULTADO_SI], totales[config.RESULTADO_NO]
        titulo, color = ("GANA EL SÍ", e.VERDE) if si > no else ("GANA EL NO", e.ROJO) if no > si else ("EMPATE", e.AMARILLO)
        caja = pygame.Rect(0, 0, 640 * k, 128 * k)
        caja.center = (e.ANCHO / 2, 144)
        if caja.w < 10:
            return
        e.brillo(s, caja.center, 360 * k, color, 0.7)
        e.panel(s, caja, e.mezclar(e.FONDO_1, color, 0.2), color, radio=20, alfa=245, grosor=3)
        e.texto(s, titulo, (caja.centerx, caja.y + 16 * k), int(46 * k) + 1, color, negrita=True, ancla="midtop")
        resumen = "   ".join(f"{e.TEXTO_RESULTADO[r]} {totales[r]}" for r in config.RESULTADOS)
        e.texto(s, resumen, (caja.centerx, caja.bottom - 30 * k), int(18 * k) + 1, e.TEXTO, ancla="center")

    def _dibujar_error(self, s):
        """Recuadro de error."""
        caja = pygame.Rect(0, 0, 760, 120)
        caja.center = (e.ANCHO / 2, e.ALTO / 2)
        e.panel(s, caja, e.FONDO_1, e.ROJO, radio=14, grosor=3)
        e.texto(s, "Error en la votación", (caja.centerx, caja.y + 22), 22, e.ROJO, negrita=True, ancla="midtop")
        e.texto(s, e.recortar(self.error, 90), (caja.centerx, caja.y + 66), 14, e.TEXTO, ancla="midtop")

    def ejecutar(self):
        """Bucle principal a 60 fps."""
        while self.corriendo:
            dt = min(0.05, self.reloj.tick(60) / 1000)
            for evento in pygame.event.get():
                self.manejar(evento)
            self.update(dt)
            self.draw()
        pygame.quit()


def ejecutar(**opciones):
    """Abre la ventana gráfica."""
    App(**opciones).ejecutar()
