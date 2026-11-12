
import unittest
from unittest.mock import patch

import jarvis.tools.router as router


class TestEjecutarHerramienta(unittest.TestCase):

    def test_rechaza_herramienta_desconocida(self):
        resultado = router.ejecutar_herramienta(
            "ejecutar_comando",
            {},
        )

        self.assertFalse(resultado["ok"])

    def test_rechaza_argumentos_que_no_son_diccionario(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            "jarvis.py",
        )

        self.assertFalse(resultado["ok"])

    def test_rechaza_claves_que_no_son_texto(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {
                1: "valor",
                "termino": "jarvis.py",
            },
        )

        self.assertFalse(resultado["ok"])
        self.assertEqual(
            resultado["error"],
            "Las claves de los argumentos deben ser texto.",
        )

    def test_rechaza_argumentos_obligatorios_ausentes(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {},
        )

        self.assertFalse(resultado["ok"])
        self.assertIn("termino", resultado["error"])

    def test_rechaza_argumentos_adicionales(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {
                "termino": "jarvis.py",
                "comando": "rm -rf ~",
            },
        )

        self.assertFalse(resultado["ok"])

    @patch("jarvis.tools.router.files.buscar_archivos")
    def test_maneja_error_al_ejecutar_herramienta(self, buscar):
        buscar.side_effect = OSError("Error interno de prueba")

        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {"termino": "jarvis.py"},
        )

        self.assertFalse(resultado["ok"])
        self.assertEqual(
            resultado["error"],
            "No se pudo ejecutar la herramienta.",
        )

    def test_rechaza_booleano_como_limite(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {
                "termino": "jarvis.py",
                "limite": True,
            },
        )

        self.assertFalse(resultado["ok"])
        self.assertIn("Tipo de argumento inválido", resultado["error"])

    @patch("jarvis.tools.router.files.buscar_archivos")
    def test_ejecuta_busqueda_autorizada(self, buscar):
        buscar.return_value = [{"nombre": "jarvis.py"}]

        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {"termino": "jarvis.py"},
        )

        buscar.assert_called_once_with(
            termino="jarvis.py",
        )
        self.assertTrue(resultado["ok"])
        self.assertEqual(
            resultado["resultado"],
            [{"nombre": "jarvis.py"}],
        )

    def test_rechaza_tipo_de_argumento_incorrecto(self):
        resultado = router.ejecutar_herramienta(
            "buscar_archivos",
            {"termino": 123},
        )

        self.assertFalse(resultado["ok"])
        self.assertIn("Tipo de argumento inválido", resultado["error"])

if __name__ == "__main__":
    unittest.main()
