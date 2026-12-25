"""Pruebas de matematicas/zp.py (incluido el primo aleatorio) y matematicas/polinomio.py."""

import unittest

import config
from matematicas import polinomio, zp
from tests.apoyo import P_PRUEBA as P


class TestPrimoAleatorio(unittest.TestCase):
    """El primo p de la votación se genera al azar."""

    def test_es_primo_y_tiene_los_bits_pedidos(self):
        for _ in range(5):
            p = zp.generar_primo(config.BITS_PRIMO)
            self.assertTrue(zp.es_primo(p))
            self.assertEqual(p.bit_length(), config.BITS_PRIMO)

    def test_cada_vez_sale_un_primo_distinto(self):
        primos = {zp.generar_primo(config.BITS_PRIMO) for _ in range(10)}
        self.assertEqual(len(primos), 10)

    def test_es_primo(self):
        for primo in (2, 3, 3329, P):
            self.assertTrue(zp.es_primo(primo))
        for no_primo in (0, 1, 4, 3329 * 3, P + 2, True, "7", 7.0):
            self.assertFalse(zp.es_primo(no_primo))

    def test_el_primo_tiene_sitio_para_los_conjuntos_c(self):
        p = zp.generar_primo(config.BITS_PRIMO)
        self.assertGreater(p, 4 * config.TAM_MAX_CONJUNTO)


class TestZp(unittest.TestCase):

    def test_reducir(self):
        self.assertEqual(zp.reducir(-1, P), P - 1)
        self.assertEqual(zp.reducir(P, P), 0)
        self.assertEqual(zp.reducir(10, 7), 3)

    def test_sumar_restar_multiplicar(self):
        self.assertEqual(zp.sumar(P - 1, 1, P), 0)
        self.assertEqual(zp.restar(0, 1, P), P - 1)
        self.assertEqual(zp.restar(2, 5, 7), 4)
        self.assertEqual(zp.multiplicar(3, 5, 7), 1)
        self.assertEqual(zp.multiplicar(P - 1, P - 1, P), 1)

    def test_p_es_obligatorio(self):
        with self.assertRaises(TypeError):
            zp.sumar(1, 2)

    def test_inverso_por_a_da_uno(self):
        for p in (7, P, zp.generar_primo(config.BITS_PRIMO)):
            for _ in range(20):
                a = zp.aleatorio_no_nulo(p)
                self.assertEqual(zp.multiplicar(a, zp.inverso(a, p), p), 1)

    def test_inverso_de_cero_lanza_error(self):
        for cero in (0, P):
            with self.assertRaises(ZeroDivisionError):
                zp.inverso(cero, P)

    def test_aleatorio_en_rango(self):
        for _ in range(200):
            self.assertIn(zp.aleatorio(5), range(5))
            self.assertIn(zp.aleatorio_no_nulo(5), range(1, 5))
        self.assertEqual(zp.aleatorio_no_nulo(2), 1)
        self.assertEqual({zp.aleatorio(5) for _ in range(500)}, set(range(5)))

    def test_aleatorios_distintos(self):
        alfas = zp.aleatorios_distintos(config.NUM_COLUMNAS, P)
        self.assertEqual(len(set(alfas)), config.NUM_COLUMNAS)
        self.assertTrue(all(0 < a < P for a in alfas))
        self.assertEqual(set(zp.aleatorios_distintos(4, 5)), {1, 2, 3, 4})
        with self.assertRaises(ValueError):
            zp.aleatorios_distintos(5, 5)


class TestPolinomio(unittest.TestCase):

    def test_grado_y_coeficiente_principal(self):
        coeficientes = polinomio.polinomio_aleatorio(P)
        self.assertEqual(len(coeficientes), config.GRADO_POLINOMIO + 1)
        self.assertNotEqual(coeficientes[-1], 0)
        self.assertTrue(all(0 <= a < P for a in coeficientes))
        for _ in range(100):
            self.assertEqual(polinomio.polinomio_aleatorio(2, 3)[-1], 1)

    def test_dos_polinomios_son_distintos(self):
        self.assertNotEqual(polinomio.polinomio_aleatorio(P), polinomio.polinomio_aleatorio(P))

    def test_evaluar(self):
        self.assertEqual(polinomio.evaluar([3, 2, 1], 5, P), 38)
        self.assertEqual(polinomio.evaluar([3, 2, 1], 5, 7), 3)
        self.assertEqual(polinomio.evaluar([1, 10], 2, P), 21)
        coeficientes = polinomio.polinomio_aleatorio(P)
        self.assertEqual(polinomio.evaluar(coeficientes, 0, P), coeficientes[0])
        self.assertIn(polinomio.evaluar(coeficientes, P - 1, P), range(P))

    def test_evaluar_en_alfas(self):
        coeficientes = polinomio.polinomio_aleatorio(P)
        alfas = zp.aleatorios_distintos(config.NUM_COLUMNAS, P)
        self.assertEqual(polinomio.evaluar_en_alfas(coeficientes, alfas, P),
                         [polinomio.evaluar(coeficientes, a, P) for a in alfas])

    def test_la_fila_de_voto_cancela_en_el_recuento(self):
        """Σ fila_v[m] − Σ p_v(alfa_m) = c en la columna h y 0 en las demás, con un p aleatorio."""
        p = zp.generar_primo(config.BITS_PRIMO)
        alfas = zp.aleatorios_distintos(config.NUM_COLUMNAS, p)
        polis = [polinomio.polinomio_aleatorio(p) for _ in range(3)]
        errores = {2: 123, 5: 1_500_000, 7: 0}
        filas, control = [], [0] * config.NUM_COLUMNAS
        for poli, (h, c) in zip(polis, errores.items()):
            evaluaciones = polinomio.evaluar_en_alfas(poli, alfas, p)
            fila = list(evaluaciones)
            fila[h] = zp.sumar(fila[h], c, p)
            filas.append(fila)
            control = [zp.sumar(a, b, p) for a, b in zip(control, evaluaciones)]
        for m in range(config.NUM_COLUMNAS):
            suma = sum(f[m] for f in filas) % p
            self.assertEqual(zp.restar(suma, control[m], p), errores.get(m, 0))


if __name__ == "__main__":
    unittest.main()
