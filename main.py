"""Punto de entrada. Uso: python main.py [--gui [--demo] | --auto]"""

import argparse

from almacenamiento import censo, claves_publicas, urna
from interfaz import consola, registro
from proceso.votacion import Votacion, eleccion_de_ejemplo

ERRORES_ESPERABLES = (ValueError, RuntimeError, PermissionError, KeyError, OSError)


def votacion_automatica(detalle=True):
    """Votación completa con el ejemplo del enunciado y los intentos de fraude."""
    votacion = Votacion()
    with consola.narrar(detalle):
        votacion.preparar()
        print(consola.tenue("  (Ctrl+C = terminar la votación ya y pasar al recuento)"))
        try:
            votacion.votar_todos(eleccion_de_ejemplo(votacion.personas))
        except KeyboardInterrupt:
            votacion.terminar()
        votacion.intentos_de_fraude()
        resultado = votacion.cerrar_y_recontar()
    consola.mostrar_resultados(resultado)


def pausa_entre_votos(votacion):
    """Antes de cada voto manual: ver el censo o la urna las veces que se quiera, y seguir o terminar."""
    while True:
        accion = consola.menu_entre_votos()
        if accion == "censo":
            consola.mostrar_censo(censo.cargar_censo())
        elif accion == "urna":
            consola.mostrar_urna(urna.cargar_urna())
        elif accion == "claves":
            consola.mostrar_claves_kyber(claves_publicas.cargar(), claves_publicas.cargar_exposicion())
        elif accion == "registro":
            consola.mostrar_registro(registro.leer_registro())
        else:
            if accion == "terminar":
                votacion.terminar()
            return


def votacion_interactiva():
    """Votación en la que el usuario elige quién vota y rellena cada papeleta.

    Cada votación nueva empieza de cero: ``Votacion.preparar()`` borra censo, urna,
    comprobantes y registro de la anterior antes de crear los nuevos.
    """
    votacion = Votacion()
    with consola.narrar(detalle=True):
        votacion.preparar()
        while not votacion.terminada:
            pendientes = votacion.pendientes_de_votar()
            if not pendientes:
                print(consola.verde("\nTodo el censo ha votado."))
                break
            try:
                pausa_entre_votos(votacion)
                if votacion.terminada:
                    break
                dni = consola.pedir_votante(pendientes)
                if not dni:
                    votacion.terminar()
                    break
                estado = votacion.votar(dni, consola.pedir_opcion_voto)
            except KeyboardInterrupt:
                votacion.terminar()
                break
            if not estado["aceptado"] and not votacion.terminada:
                print(consola.rojo(f"  Voto rechazado: {estado['motivo']}"))
        resultado = votacion.cerrar_y_recontar()
    consola.mostrar_resultados(resultado)


def abrir_ventana(demo=False):
    """Lanza la interfaz gráfica (requiere pygame-ce); ``demo`` empieza la votación automática."""
    try:
        from interfaz.grafica.app import ejecutar
    except ImportError as error:
        print(consola.rojo(f"No se puede abrir la ventana: {error}"))
        print("Instala las dependencias con:  pip install -r requirements.txt")
        return
    ejecutar(automatico_directo=True if demo else None)


def menu():
    """Bucle del menú principal de la terminal."""
    acciones = {
        "1": votacion_automatica,
        "2": votacion_interactiva,
        "3": abrir_ventana,
        "4": lambda: consola.mostrar_urna(urna.cargar_urna()),
        "5": lambda: consola.mostrar_censo(censo.cargar_censo()),
        "6": lambda: consola.mostrar_registro(registro.leer_registro()),
        "7": lambda: consola.mostrar_claves_kyber(claves_publicas.cargar(), claves_publicas.cargar_exposicion()),
    }
    while True:
        opcion = consola.menu_principal()
        if opcion == "0":
            break
        try:
            acciones[opcion]()
        except FileNotFoundError:
            print(consola.amarillo("Todavía no se ha hecho ninguna votación."))
        except ERRORES_ESPERABLES as error:
            print(consola.rojo(f"Error: {error}"))
        except KeyboardInterrupt:
            print(consola.amarillo("\nInterrumpido."))
        input("\nPulsa Enter para volver al menú...")


def main():
    """Interpreta los argumentos y arranca la interfaz pedida."""
    parser = argparse.ArgumentParser(description="Urna electrónica (Borrell y Rifà)")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--gui", action="store_true", help="abre directamente la ventana gráfica")
    grupo.add_argument("--auto", action="store_true", help="votación automática sin menú")
    parser.add_argument("--demo", action="store_true", help="con --gui, empieza la demo automática")
    argumentos = parser.parse_args()
    try:
        if argumentos.gui:
            abrir_ventana(argumentos.demo)
        elif argumentos.auto:
            votacion_automatica()
        else:
            menu()
    except (KeyboardInterrupt, EOFError):
        print()


if __name__ == "__main__":
    main()
