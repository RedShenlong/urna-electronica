"""Pruebas de almacenamiento/censo.py, almacenamiento/urna.py y matematicas/codificacion.py."""

import copy
import unittest

import config
from almacenamiento import censo, comun, urna
from matematicas import codificacion
from entidades.administrador import Administrador
from matematicas import zp
from tests.apoyo import P_PRUEBA as P, ConDatosTemporales, personas_de_prueba, publicar_opciones

ADMIN = config.ENTIDAD_ADMIN
SKGA = config.ENTIDAD_SKGA
RECOGIDA = config.ENTIDAD_RECOGIDA
RECUENTO = config.ENTIDAD_RECUENTO
SEP = config.TXT_SEPARADOR
DNI_VALIDO = personas_de_prueba(1)[0]["dni"]


def escribir_txt(ruta, texto):
    """Escribe un fichero a mano para probar la lectura."""
    ruta.write_text(texto, encoding=config.CODIFICACION)


class TestListaVotantes(ConDatosTemporales):

    def test_lista_del_proyecto_es_valida(self):
        personas = censo.cargar_lista_votantes()
        self.assertEqual(len(personas), config.NUM_VOTANTES)
        self.assertTrue(all(censo.dni_valido(p["dni"]) for p in personas))

    def test_lista_escrita_a_mano(self):
        ruta = self.dir_datos / "lista.txt"
        escribir_txt(ruta, "# dni;nombre\n\n10000001r ; Ana López\n")
        self.assertEqual(censo.cargar_lista_votantes(ruta), [{"dni": "10000001R", "nombre": "Ana López"}])

    def test_linea_mal_formada(self):
        ruta = self.dir_datos / "lista.txt"
        escribir_txt(ruta, "10000001R;Ana;sobra\n")
        with self.assertRaises(ValueError):
            censo.cargar_lista_votantes(ruta)

    def test_dni_valido(self):
        self.assertTrue(censo.dni_valido("00000000T"))
        for malo in ("00000000A", "1234567Z", "ABCDEFGHT", "", None):
            self.assertFalse(censo.dni_valido(malo))


class TestCenso(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        urna.preparar_directorios()
        self.personas = personas_de_prueba()
        self.dni = self.personas[0]["dni"]
        censo.crear_censo(self.personas, ADMIN)

    def test_crear_censo_tiene_forma_correcta(self):
        self.assertEqual(censo.cargar_censo(), {"votantes": [dict(p, marca=None) for p in self.personas]})

    def test_censo_txt_tiene_una_linea_por_persona(self):
        esperado = [SEP.join([p["dni"], p["nombre"], config.TXT_SIN_MARCA]) for p in self.personas]
        self.assertEqual(comun.leer_lineas_utiles(config.RUTA_CENSO), esperado)

    def test_marca_se_escribe_en_el_txt(self):
        censo.escribir_marca(self.dni, "bWFyY2E=", RECOGIDA)
        self.assertEqual(comun.leer_lineas_utiles(config.RUTA_CENSO)[0],
                         SEP.join([self.dni, "Persona 01", "bWFyY2E="]))

    def test_nombres_con_acentos(self):
        censo.crear_censo([{"dni": DNI_VALIDO, "nombre": "Ana López Muñoz"}], ADMIN)
        self.assertEqual(censo.cargar_censo()["votantes"][0]["nombre"], "Ana López Muñoz")

    def test_campo_que_rompe_el_formato_lanza_value_error(self):
        for malo in (f"Ana{SEP}López", "Ana\nLópez", "", "   "):
            with self.assertRaises(ValueError, msg=repr(malo)):
                censo.crear_censo([{"dni": DNI_VALIDO, "nombre": malo}], ADMIN)
        for dni in (f"1{SEP}2", "10000001A"):
            with self.assertRaises(ValueError):
                censo.crear_censo([{"dni": dni, "nombre": "Ana"}], ADMIN)

    def test_mas_personas_que_columnas_lanza_value_error(self):
        with self.assertRaises(ValueError):
            censo.crear_censo(personas_de_prueba(config.NUM_COLUMNAS + 1), ADMIN)

    def test_dni_repetido_lanza_value_error(self):
        with self.assertRaises(ValueError):
            censo.crear_censo([self.personas[0], self.personas[0]], ADMIN)

    def test_censo_txt_escrito_a_mano_se_lee(self):
        escribir_txt(config.RUTA_CENSO, "# dni;nombre;marca\n\n10000001R;Ana López;-\n"
                                        "# comentario\n10000002W;Luis Pérez;Zk3q==\n")
        self.assertEqual(censo.cargar_censo(), {"votantes": [
            {"dni": "10000001R", "nombre": "Ana López", "marca": None},
            {"dni": "10000002W", "nombre": "Luis Pérez", "marca": "Zk3q=="},
        ]})

    def test_permisos_del_censo(self):
        with self.assertRaises(PermissionError):
            censo.crear_censo(self.personas, SKGA)
        for quien in (SKGA, RECUENTO, self.dni):
            with self.assertRaises(PermissionError):
                censo.escribir_marca(self.dni, "x", quien)
        with self.assertRaises(PermissionError):
            censo.guardar_censo(censo.cargar_censo(), SKGA)
        self.assertFalse(censo.ya_voto(self.dni))

    def test_cargar_censo_inexistente(self):
        config.RUTA_CENSO.unlink()
        with self.assertRaises(FileNotFoundError):
            censo.cargar_censo()

    def test_esta_en_censo_ya_voto_y_marca(self):
        self.assertTrue(censo.esta_en_censo(self.dni))
        self.assertFalse(censo.esta_en_censo("00000000T"))
        self.assertFalse(censo.ya_voto(self.dni))
        self.assertIsNone(censo.leer_marca(self.dni))
        censo.escribir_marca(self.dni, "bWFyY2E=", RECOGIDA)
        self.assertTrue(censo.ya_voto(self.dni))
        self.assertEqual(censo.leer_marca(self.dni), "bWFyY2E=")
        self.assertFalse(censo.ya_voto(self.personas[1]["dni"]))

    def test_segunda_marca_lanza_value_error(self):
        censo.escribir_marca(self.dni, "primera", RECOGIDA)
        with self.assertRaises(ValueError):
            censo.escribir_marca(self.dni, "segunda", RECOGIDA)
        self.assertEqual(censo.leer_marca(self.dni), "primera")

    def test_dni_desconocido_lanza_key_error(self):
        with self.assertRaises(KeyError):
            censo.ya_voto("00000000T")
        with self.assertRaises(KeyError):
            censo.escribir_marca("00000000T", "x", RECOGIDA)

    def test_con_marca_no_toca_el_original(self):
        original = censo.cargar_censo()
        nuevo = censo.con_marca(original, self.dni, "x")
        self.assertIsNone(censo.buscar(original, self.dni)["marca"])
        self.assertEqual(censo.buscar(nuevo, self.dni)["marca"], "x")

    def test_guardar_censo_restaura_copia(self):
        copia = censo.cargar_censo()
        censo.escribir_marca(self.dni, "x", RECOGIDA)
        censo.guardar_censo(copia, RECOGIDA)
        self.assertFalse(censo.ya_voto(self.dni))


class TestComprobantes(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        urna.preparar_directorios()

    def test_guardar_y_cargar_comprobante(self):
        dni = "10000001R"
        comprobante = {"dni": dni, "coeficientes": [1, 2, P - 1], "alfas": list(range(1, 11)),
                       "h": 4, "valor": 99, "fila": 0}
        censo.guardar_comprobante(comprobante, dni)
        self.assertEqual(censo.cargar_comprobante(dni), comprobante)

    def test_comprobante_ajeno_lanza_permission_error(self):
        comprobante = {"dni": "10000001R", "coeficientes": [], "alfas": [], "h": 0, "valor": 0, "fila": 0}
        for quien in ("10000002W", RECOGIDA, ADMIN):
            with self.assertRaises(PermissionError):
                censo.guardar_comprobante(comprobante, quien)


class TestUrna(ConDatosTemporales):

    def setUp(self):
        super().setUp()
        urna.preparar_directorios()
        publicar_opciones()
        urna.crear_urna(SKGA)
        self.alfas = list(range(1, config.NUM_COLUMNAS + 1))

    def test_crear_urna_vacia(self):
        self.assertEqual(urna.cargar_urna(), {"alfas": [], "control": [], "votos": [], "resultado": None})
        self.assertEqual(comun.leer_lineas_utiles(config.RUTA_URNA), [config.URNA_ALFAS, config.URNA_CONTROL])

    def test_permisos_de_la_urna(self):
        for quien in (ADMIN, "10000001R"):
            with self.assertRaises(PermissionError):
                urna.crear_urna(quien)
            with self.assertRaises(PermissionError):
                urna.anadir_fila_voto([0] * config.NUM_COLUMNAS, quien)
        self.assertEqual(urna.leer_filas_voto(), [])

    def test_cargar_urna_inexistente(self):
        config.RUTA_URNA.unlink()
        with self.assertRaises(FileNotFoundError):
            urna.cargar_urna()

    def test_fila_alfas(self):
        urna.escribir_fila_alfas(self.alfas, SKGA)
        self.assertEqual(urna.leer_fila_alfas(), self.alfas)
        with self.assertRaises(ValueError):
            urna.escribir_fila_alfas(self.alfas, SKGA)

    def test_fila_alfas_no_valida(self):
        for malos in ([1] * config.NUM_COLUMNAS, self.alfas[:-1], [0] + self.alfas[1:]):
            with self.assertRaises(ValueError):
                urna.escribir_fila_alfas(malos, SKGA)

    def test_fila_control(self):
        celdas = [f"celda{m}" for m in range(config.NUM_COLUMNAS)]
        urna.escribir_fila_control(celdas, SKGA)
        self.assertEqual(urna.leer_fila_control(), celdas)
        with self.assertRaises(ValueError):
            urna.escribir_fila_control(celdas[:-1], RECOGIDA)

    def test_anadir_fila_voto(self):
        self.assertEqual(urna.anadir_fila_voto([1] * config.NUM_COLUMNAS, RECOGIDA), 0)
        self.assertEqual(urna.anadir_fila_voto([P - 1] * config.NUM_COLUMNAS, RECOGIDA), 1)
        self.assertEqual(urna.leer_filas_voto(), [[1] * config.NUM_COLUMNAS, [P - 1] * config.NUM_COLUMNAS])
        for mala in ([1] * 9, [P] * 10, ["1"] * 10):
            with self.assertRaises(ValueError):
                urna.anadir_fila_voto(mala, RECOGIDA)

    def test_con_voto_no_toca_el_original(self):
        original = urna.cargar_urna()
        nueva = urna.con_voto(original, [1] * config.NUM_COLUMNAS, ["c"] * config.NUM_COLUMNAS)
        self.assertEqual(original["votos"], [])
        self.assertEqual(len(nueva["votos"]), 1)

    def test_guardar_urna_restaura_copia(self):
        copia = copy.deepcopy(urna.cargar_urna())
        urna.anadir_fila_voto([7] * config.NUM_COLUMNAS, RECOGIDA)
        urna.guardar_urna(copia, RECOGIDA)
        self.assertEqual(urna.leer_filas_voto(), [])

    def test_urna_completa_en_txt(self):
        celdas = [f"c{m}==" for m in range(config.NUM_COLUMNAS)]
        voto = [10 + m for m in range(config.NUM_COLUMNAS)]
        columnas = [config.RESULTADO_SI] * (config.NUM_COLUMNAS - 1) + [config.RESULTADO_NULO]
        resultado = {"columnas": columnas, "totales": {"SI": 9, "NO": 0, "ABSTENCION": 0, "NULO": 1}}
        urna.escribir_fila_alfas(self.alfas, SKGA)
        urna.escribir_fila_control(celdas, SKGA)
        urna.anadir_fila_voto(voto, RECOGIDA)
        urna.escribir_resultado(resultado, RECUENTO)

        def linea(etiqueta, valores):
            return SEP.join([etiqueta] + [str(v) for v in valores])

        self.assertEqual(comun.leer_lineas_utiles(config.RUTA_URNA), [
            linea(config.URNA_ALFAS, self.alfas),
            linea(config.URNA_CONTROL, celdas),
            linea(config.URNA_VOTO, voto),
            linea(config.URNA_RESULTADO, columnas),
            linea(config.URNA_TOTALES, ["SI=9", "NO=0", "ABSTENCION=0", "NULO=1"]),
        ])
        self.assertEqual(urna.cargar_urna()["resultado"], resultado)

    def test_urna_txt_escrito_a_mano_se_lee(self):
        alfas = SEP.join(str(a) for a in self.alfas)
        control = SEP.join(f"c{m}" for m in range(config.NUM_COLUMNAS))
        voto = SEP.join(["5"] * config.NUM_COLUMNAS)
        escribir_txt(config.RUTA_URNA, f"# Urna\nALFAS;{alfas}\n\nCONTROL;{control}\nVOTO;{voto}\n")
        self.assertEqual(urna.cargar_urna(), {
            "alfas": self.alfas, "control": [f"c{m}" for m in range(config.NUM_COLUMNAS)],
            "votos": [[5] * config.NUM_COLUMNAS], "resultado": None,
        })

    def test_etiqueta_desconocida(self):
        escribir_txt(config.RUTA_URNA, "ALFAS\nCONTROL\nRARA;1\n")
        with self.assertRaises(ValueError):
            urna.cargar_urna()

    def test_limpiar_datos_solo_admin(self):
        with self.assertRaises(PermissionError):
            urna.limpiar_datos(SKGA)
        urna.limpiar_datos(ADMIN)
        self.assertFalse(config.RUTA_URNA.exists())
        self.assertTrue(config.DIR_COMPROBANTES.is_dir())


class TestOpciones(ConDatosTemporales):

    def test_guardar_y_cargar_opciones(self):
        opciones = codificacion.crear_opciones(P)
        urna.guardar_opciones(opciones, ADMIN)
        self.assertEqual(urna.cargar_opciones(), opciones)
        self.assertEqual(urna.primo_publicado(), P)
        with self.assertRaises(PermissionError):
            urna.guardar_opciones(codificacion.crear_opciones(P), RECOGIDA)

    def test_opciones_sin_primo_valido_se_rechazan(self):
        for malo in (P + 2, 1, None):
            opciones = codificacion.crear_opciones(P)
            opciones["p"] = malo
            with self.assertRaises(ValueError):
                urna.guardar_opciones(opciones, ADMIN)

    def test_cada_votacion_publica_un_primo_aleatorio_distinto(self):
        """El administrador genera un p nuevo cada vez que se inicializa el sistema."""
        admin = Administrador()
        primos = []
        for _ in range(3):
            admin.crear_opciones()
            opciones = urna.cargar_opciones()
            p = opciones["p"]
            self.assertTrue(zp.es_primo(p))
            self.assertEqual(p.bit_length(), config.BITS_PRIMO)
            for _, (a, b) in codificacion.rangos_publicados(opciones).items():
                self.assertTrue(1 <= a <= b < p, "Los C_i caen dentro de Z_p")
            primos.append(p)
        self.assertEqual(len(set(primos)), 3)


class TestCodificacion(unittest.TestCase):

    def setUp(self):
        self.opciones = codificacion.crear_opciones(P)
        rangos = codificacion.rangos_publicados(self.opciones)
        self.si, self.no = rangos[config.OPCION_SI], rangos[config.OPCION_NO]

    def test_crear_opciones_con_rangos_dados(self):
        self.assertEqual(codificacion.crear_opciones(P, [(5, 9), (20, 30)]), {
            "p": P,
            "opciones": [
                {"codigo": config.OPCION_SI, "nombre": "Sí", "rango": [5, 9]},
                {"codigo": config.OPCION_NO, "nombre": "No", "rango": [20, 30]},
            ],
            "abstencion": config.VALOR_ABSTENCION,
        })

    def test_conjuntos_sorteados_validos(self):
        """Disjuntos, sin el 0, dentro de Z_p y con el tamaño acordado."""
        for _ in range(200):
            si, no = codificacion.sortear_conjuntos(P)
            self.assertFalse(si[0] <= no[1] and no[0] <= si[1], "C_Sí y C_No no se pisan")
            for a, b in (si, no):
                self.assertTrue(1 <= a <= b < P)
                self.assertTrue(config.TAM_MIN_CONJUNTO <= b - a + 1 <= config.TAM_MAX_CONJUNTO)

    def test_conjuntos_cambian_en_cada_votacion(self):
        """No son predecibles: dos votaciones no repiten C_i ni el orden es siempre el mismo."""
        sorteos = [codificacion.sortear_conjuntos(P) for _ in range(50)]
        self.assertEqual(len({tuple(s) for s in sorteos}), 50)
        self.assertEqual({si < no for si, no in sorteos}, {True, False}, "A veces C_Sí va antes y a veces después")

    def test_elegir_valor_cae_en_su_rango(self):
        for _ in range(200):
            self.assertTrue(self.si[0] <= codificacion.elegir_valor(config.OPCION_SI, self.opciones) <= self.si[1])
            self.assertTrue(self.no[0] <= codificacion.elegir_valor(config.OPCION_NO, self.opciones) <= self.no[1])
        self.assertGreater(len({codificacion.elegir_valor(config.OPCION_SI, self.opciones) for _ in range(20)}), 1)

    def test_abstencion_y_nulo(self):
        self.assertEqual(codificacion.elegir_valor(config.OPCION_ABSTENCION, self.opciones), 0)
        for _ in range(200):
            nulo = codificacion.elegir_valor(config.OPCION_NULO, self.opciones)
            self.assertEqual(codificacion.decodificar(nulo, self.opciones), config.RESULTADO_NULO)

    def test_opcion_inexistente(self):
        with self.assertRaises(ValueError):
            codificacion.elegir_valor(5, self.opciones)

    def test_decodificar(self):
        opciones = codificacion.crear_opciones(P, [(100, 200), (50, 60)])
        casos = {
            0: config.RESULTADO_ABSTENCION,
            100: config.RESULTADO_SI, 200: config.RESULTADO_SI,
            50: config.RESULTADO_NO, 60: config.RESULTADO_NO,
            61: config.RESULTADO_NULO, 99: config.RESULTADO_NULO, 201: config.RESULTADO_NULO,
            P - 1: config.RESULTADO_NULO,
        }
        for diferencia, esperado in casos.items():
            self.assertEqual(codificacion.decodificar(diferencia, opciones), esperado, diferencia)

    def test_mismo_c_cambia_de_significado_entre_votaciones(self):
        """Un c del Sí en una votación no vale como Sí en otra con C_i nuevos."""
        primera = codificacion.crear_opciones(P, [(100, 200), (300, 400)])
        segunda = codificacion.crear_opciones(P, [(300, 400), (100, 200)])

        self.assertEqual(codificacion.decodificar(150, primera), config.RESULTADO_SI)
        self.assertEqual(codificacion.decodificar(150, segunda), config.RESULTADO_NO)

    def test_rango_de(self):
        self.assertEqual(codificacion.rango_de(config.OPCION_SI, self.opciones), self.si)
        self.assertEqual(codificacion.rango_de(config.OPCION_ABSTENCION, self.opciones), (0, 0))
        self.assertIsNone(codificacion.rango_de(config.OPCION_NULO, self.opciones))


if __name__ == "__main__":
    unittest.main()
