"""Prueba sin pantalla: python web/prueba.py. Vota a mano, automático y terminando antes."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import navegador  # noqa: E402  (prepara las rutas)
from interfaz.grafica import papeleta as mod  # noqa: E402

TOTAL = {"SI": 5, "NO": 3, "ABSTENCION": 1, "NULO": 1}


def partida(app, automatico, al_votar=None):
    app.iniciar(automatico)
    app.velocidad = len(navegador.ventana.VELOCIDADES) - 1
    for _ in range(60000):
        app.update(0.05)
        assert app.error is None, app.error
        p = app.papeleta
        if p and p.elegida is None and not p.terminada:
            al_votar(p)
        if app.final:
            return app.final["resultado"]["totales"]
    raise AssertionError("la votación no termina")


app = navegador.AppWeb()
assert partida(app, True) == TOTAL
print("automática ✔")
assert partida(app, False, lambda p: p._elegir(1)) == {"SI": 0, "NO": 10, "ABSTENCION": 0, "NULO": 0}
print("a mano ✔")
votos = []


def dos_y_fin(p):
    if len(votos) == 2:
        return p._terminar()
    votos.append(1)
    p._elegir(0)


assert partida(app, False, dos_y_fin) == {"SI": 2, "NO": 0, "ABSTENCION": 8, "NULO": 0}
print("terminada antes ✔")
app.iniciar(False)
for _ in range(50):
    app.update(0.05)
app.al_titulo()
assert mod and app.estado == "titulo"
print("volver al menú ✔")
