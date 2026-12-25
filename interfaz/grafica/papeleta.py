"""Papeleta de votación que rellena el usuario (ventana modal)."""

import pygame

import config
from interfaz.grafica import estilo as e
from interfaz.grafica import iconos

OPCIONES = [
    (config.OPCION_SI, "Sí", e.VERDE, "1"),
    (config.OPCION_NO, "No", e.ROJO, "2"),
    (config.OPCION_ABSTENCION, "Abstención", e.GRIS, "3"),
    (config.OPCION_NULO, "Nulo", e.NARANJA, "4"),
]
TECLAS = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
          pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2, pygame.K_KP4: 3}
TARJETA = pygame.Rect(0, 0, 620, 440)
TARJETA.center = (e.ANCHO // 2, e.ALTO // 2 + 10)


class Papeleta:
    """Papeleta con cuatro casillas; llama a ``al_elegir(opcion)`` al marcar una."""

    def __init__(self, datos, al_elegir, al_automatico, al_terminar=None):
        """Papeleta para el votante de ``datos``."""
        self.datos = datos
        self.al_elegir = al_elegir
        self.al_automatico = al_automatico
        self.al_terminar = al_terminar
        self.edad = 0.0
        self.encima = None
        self.elegida = None
        self.edad_marca = 0.0
        self.terminada = False
        self.boton_auto = pygame.Rect(0, 0, 270, 34)
        self.boton_auto.midbottom = (TARJETA.centerx - 145, TARJETA.bottom - 16)
        self.boton_fin = pygame.Rect(0, 0, 270, 34)
        self.boton_fin.midbottom = (TARJETA.centerx + 145, TARJETA.bottom - 16)

    def _casilla(self, i):
        """Rectángulo de la casilla ``i``."""
        fila, col = divmod(i, 2)
        return pygame.Rect(TARJETA.x + 40 + col * 280, TARJETA.y + 176 + fila * 84, 260, 70)

    def _elegir(self, i):
        """Marca la casilla ``i`` (una sola vez)."""
        if self.elegida is None:
            self.elegida = i
            self.edad_marca = 0.0

    def manejar(self, evento):
        """Ratón y teclado: 1-4 marcan, A vota al resto automáticamente, T termina."""
        if self.elegida is not None:
            return
        if evento.type == pygame.MOUSEMOTION:
            self.encima = next((i for i in range(4) if self._casilla(i).collidepoint(evento.pos)), None)
        elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
            for i in range(4):
                if self._casilla(i).collidepoint(evento.pos):
                    self._elegir(i)
            if self.boton_auto.collidepoint(evento.pos):
                self._automatico()
            elif self.boton_fin.collidepoint(evento.pos):
                self._terminar()
        elif evento.type == pygame.KEYDOWN:
            if evento.key in TECLAS:
                self._elegir(TECLAS[evento.key])
            elif evento.key == pygame.K_a:
                self._automatico()
            elif evento.key == pygame.K_t:
                self._terminar()

    def _automatico(self):
        """El resto de votantes (incluido este) vota con el ejemplo del enunciado."""
        self.terminada = True
        self.al_automatico()

    def _terminar(self):
        """Termina la votación: este votante se va sin votar y se pasa al recuento."""
        if self.al_terminar:
            self.terminada = True
            self.al_terminar()

    def update(self, dt):
        """Animación de entrada y de la marca; al terminar entrega la opción."""
        self.edad += dt
        if self.elegida is not None and not self.terminada:
            self.edad_marca += dt
            if self.edad_marca > 0.7:
                self.terminada = True
                self.al_elegir(OPCIONES[self.elegida][0])

    def draw(self, s):
        """Velo, papeleta de papel y casillas."""
        entrada = e.salida(min(1.0, self.edad / 0.35))
        salida = e.suave(max(0.0, (self.edad_marca - 0.45) / 0.25)) if self.elegida is not None else 0.0
        visible = entrada * (1 - salida)
        velo = pygame.Surface((e.ANCHO, e.ALTO), pygame.SRCALPHA)
        velo.fill((*e.FONDO_1, int(170 * visible)))
        s.blit(velo, (0, 0))
        capa = pygame.Surface(TARJETA.size, pygame.SRCALPHA)
        self._tarjeta(capa)
        escala = 0.85 + 0.15 * e.rebote(min(1.0, self.edad / 0.4))
        if salida:
            escala *= 1 - 0.3 * salida
        capa = pygame.transform.rotozoom(capa, (1 - entrada) * 6 + salida * -8, escala)
        capa.set_alpha(int(255 * visible))
        dy = salida * -120
        s.blit(capa, capa.get_rect(center=(TARJETA.centerx, TARJETA.centery + dy)))

    def _tarjeta(self, c):
        """Contenido de la papeleta en coordenadas locales."""
        r = c.get_rect()
        pygame.draw.rect(c, e.PAPEL, r, border_radius=14)
        pygame.draw.rect(c, (205, 196, 170), r, 3, border_radius=14)
        pygame.draw.rect(c, e.TINTA, (0, 0, r.w, 64), border_top_left_radius=14, border_top_right_radius=14)
        e.texto(c, "PAPELETA DE VOTACIÓN", (24, 12), 24, e.PAPEL, negrita=True)
        e.texto(c, "Referéndum · urna electrónica de Borrell y Rifà", (24, 40), 13, (200, 200, 215))
        u = iconos.urna(48, e.CIAN)
        c.blit(u, (r.w - 66, 8))
        d = self.datos
        e.texto(c, f"{d['nombre']}  ·  {d['dni']}", (24, 80), 17, e.TINTA, negrita=True)
        e.texto(c, "¿Apruebas la propuesta?", (24, 106), 15, e.TINTA)
        franja = pygame.Rect(24, 132, r.w - 48, 30)
        pygame.draw.rect(c, (228, 222, 202), franja, border_radius=8)
        e.texto(c, f"tu columna secreta h = {d['h'] + 1}    p(α_h) = {e.recortar(d['p_alfa_h'], 22)}",
                (franja.x + 12, franja.centery), 13, (70, 70, 90), mono=True, ancla="midleft")
        for i, (_, nombre, color, tecla) in enumerate(OPCIONES):
            caja = self._casilla(i).move(-TARJETA.x, -TARJETA.y)
            encima = self.encima == i and self.elegida is None
            marcada = self.elegida == i
            fondo = e.mezclar(e.PAPEL, color, 0.28 if marcada else 0.16 if encima else 0.06)
            pygame.draw.rect(c, fondo, caja, border_radius=12)
            pygame.draw.rect(c, color if (encima or marcada) else (190, 182, 160), caja, 3, border_radius=12)
            cuadro = pygame.Rect(caja.x + 18, caja.centery - 18, 36, 36)
            pygame.draw.rect(c, (255, 255, 252), cuadro, border_radius=6)
            pygame.draw.rect(c, e.TINTA, cuadro, 3, border_radius=6)
            if marcada:
                self._aspa(c, cuadro, min(1.0, self.edad_marca / 0.3))
            e.texto(c, nombre, (caja.x + 70, caja.centery - 2), 24, e.TINTA, negrita=True, ancla="midleft")
            e.texto(c, f"[{tecla}]", (caja.right - 16, caja.centery), 13, (120, 120, 135), mono=True, ancla="midright")
        for i, linea in enumerate((
                "Al marcar, tu dispositivo suma a p(α_h) un error c elegido al azar del conjunto",
                "de tu opción. El voto viaja cifrado y en la urna nadie puede separar c de p(α_h).")):
            e.texto(c, linea, (r.w / 2, 346 + 18 * i), 12, (95, 95, 115), ancla="midtop")
        boton = self.boton_auto.move(-TARJETA.x, -TARJETA.y)
        pygame.draw.rect(c, (228, 222, 202), boton, border_radius=17)
        e.texto(c, "[A] Votar automáticamente al resto", boton.center, 13, (70, 70, 90), ancla="center")
        boton = self.boton_fin.move(-TARJETA.x, -TARJETA.y)
        pygame.draw.rect(c, (240, 210, 190), boton, border_radius=17)
        e.texto(c, "[T] Terminar la votación", boton.center, 13, (130, 60, 30), ancla="center")

    def _aspa(self, c, cuadro, k):
        """Dibuja la X a mano alzada progresivamente."""
        g = 6
        a0, a1 = (cuadro.x + 6, cuadro.y + 6), (cuadro.right - 6, cuadro.bottom - 6)
        b0, b1 = (cuadro.right - 6, cuadro.y + 6), (cuadro.x + 6, cuadro.bottom - 6)
        k1, k2 = min(1.0, k * 2), max(0.0, k * 2 - 1)
        pygame.draw.line(c, (25, 60, 160), a0, (a0[0] + (a1[0] - a0[0]) * k1, a0[1] + (a1[1] - a0[1]) * k1), g)
        if k2 > 0:
            pygame.draw.line(c, (25, 60, 160), b0, (b0[0] + (b1[0] - b0[0]) * k2, b0[1] + (b1[1] - b0[1]) * k2), g)
