"""Utilidades comunes de las pruebas."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config

# Primo fijo SOLO para las pruebas unitarias de la aritmética (M127). El programa
# genera uno aleatorio en cada votación (Administrador.generar_primo).
P_PRUEBA = 2**127 - 1


def con_par(*entidades):
    """Hace que un Administrador (Entidad Certificadora) emita el par de cada entidad.

    Devuelve el administrador, que ya tiene también su propio par.
    """
    from entidades.administrador import Administrador
    admin = Administrador()
    admin.generar_par_propio()
    for entidad in entidades:
        admin.certificar(entidad)
    return admin


def publicar_opciones(p=P_PRUEBA, rangos=None):
    """Publica opciones.json con el primo ``p`` (lo que hace el administrador en la fase 1)."""
    from almacenamiento import urna
    from matematicas import codificacion
    opciones = codificacion.crear_opciones(p, rangos)
    urna.guardar_opciones(opciones, config.ENTIDAD_ADMIN)
    return opciones


class ConDatosTemporales(unittest.TestCase):
    """Redirige todas las rutas de datos a una carpeta temporal por prueba."""

    def setUp(self):
        """Crea la carpeta temporal y parchea config."""
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        base = Path(temporal.name)
        parche = mock.patch.multiple(
            config,
            DIR_DATOS=base,
            RUTA_OPCIONES=base / "opciones.json",
            RUTA_CENSO=base / "censo.txt",
            RUTA_URNA=base / "urna.txt",
            DIR_COMPROBANTES=base / "comprobantes",
            RUTA_REGISTRO=base / "registro_canal.log",
            RUTA_CLAVES_PUBLICAS=base / "claves_publicas.json",
            DIR_CLAVES_KYBER=base / "claves_kyber",
        )
        parche.start()
        self.addCleanup(parche.stop)
        self.dir_datos = base


def personas_de_prueba(n=config.NUM_VOTANTES):
    """n personas ficticias con DNI válido."""
    personas = []
    for i in range(1, n + 1):
        numero = 10_000_000 + i
        personas.append({"dni": f"{numero}{config.LETRAS_DNI[numero % 23]}",
                         "nombre": f"Persona {i:02d}"})
    return personas
