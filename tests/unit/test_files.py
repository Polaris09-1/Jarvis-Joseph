import errno
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import jarvis.tools.filesystem.queries as files


class TestValidarRuta(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)

        self.home = self.base / "home"
        self.home.mkdir()

        self.outside = self.base / "outside"
        self.outside.mkdir()

        self.patch_home = patch.object(files, "HOME", self.home)
        self.patch_home.start()

    def tearDown(self):
        self.patch_home.stop()
        self.temp.cleanup()

    def test_acepta_archivo_dentro_de_home(self):
        archivo = self.home / "documento.txt"
        archivo.write_text("Hola Jarvis", encoding="utf-8")

        resultado = files.validar_ruta(self.home / "documento.txt")

        self.assertEqual(resultado, archivo.resolve())

    def test_rechaza_ruta_fuera_de_home(self):
        with self.assertRaises(PermissionError):
            files.validar_ruta(self.outside)

    def test_rechaza_directorios_protegidos(self):
        for nombre in [".ssh", ".gnupg", ".aws", ".venv"]:
            with self.subTest(nombre=nombre):
                carpeta = self.home / nombre
                carpeta.mkdir()
                (carpeta / "archivo.txt").write_text("privado")

                with self.assertRaises(PermissionError):
                    files.validar_ruta(carpeta / "archivo.txt")

    def test_rechaza_archivos_protegidos(self):
        for nombre in [
            ".env",
            "credentials",
            "id_rsa",
            "id_ed25519",
            "certificado.pem",
            "private.key",
            "backup.p12",
            "certificado.pfx",
        ]:
            with self.subTest(nombre=nombre):
                archivo = self.home / nombre
                archivo.write_text("dato privado")

                with self.assertRaises(PermissionError):
                    files.validar_ruta(archivo)

    def test_rechaza_variantes_de_env(self):
        for nombre in [
            ".env.production",
            ".env.local",
            ".env.development",
        ]:
            with self.subTest(nombre=nombre):
                archivo = self.home / nombre
                archivo.write_text("TOKEN=privado")

                with self.assertRaises(PermissionError):
                    files.validar_ruta(archivo)

    def test_rechaza_enlace_duro_a_archivo_protegido(self):
        carpeta = self.home / ".ssh"
        carpeta.mkdir()

        objetivo = carpeta / "id_rsa"
        objetivo.write_text("clave privada")

        enlace_duro = self.home / "documento.txt"
        enlace_duro.hardlink_to(objetivo)

        with self.assertRaises(PermissionError):
            files.validar_ruta(enlace_duro)

    def test_rechaza_ruta_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            files.validar_ruta(self.home / "no_existe.txt")

    def test_rechaza_enlace_simbolico_fuera_de_home(self):
        objetivo = self.outside / "privado.txt"
        objetivo.write_text("No debería poder leerse")

        enlace = self.home / "enlace.txt"
        enlace.symlink_to(objetivo)

        with self.assertRaises(PermissionError):
            files.validar_ruta(enlace)

    def test_rechaza_enlace_a_directorio_protegido(self):
        carpeta = self.home / ".ssh"
        carpeta.mkdir()

        objetivo = carpeta / "id_rsa"
        objetivo.write_text("clave privada")

        enlace = self.home / "enlace.txt"
        enlace.symlink_to(objetivo)

        with self.assertRaises(PermissionError):
            files.validar_ruta(enlace)


class TestOperacionesArchivos(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()

        self.patch_home = patch.object(files, "HOME", self.home)
        self.patch_home.start()

    def tearDown(self):
        self.patch_home.stop()
        self.temp.cleanup()

    def test_leer_archivo_texto(self):
        archivo = self.home / "nota.txt"
        archivo.write_text("Hola Jarvis", encoding="utf-8")

        resultado = files.leer_archivo(archivo)

        self.assertEqual(resultado, "Hola Jarvis")

    def test_leer_archivo_vacio(self):
        archivo = self.home / "vacio.txt"
        archivo.write_text("", encoding="utf-8")

        resultado = files.leer_archivo(archivo)

        self.assertEqual(resultado, "")

    def test_leer_archivo_rechaza_crecimiento_durante_lectura(self):
        archivo = self.home / "crecimiento.txt"
        archivo.write_bytes(b"a" * files.MAX_READ_SIZE)

        lectura_real = os.read
        crecimiento_realizado = False

        def lectura_con_crecimiento(descriptor, cantidad):
            nonlocal crecimiento_realizado

            if not crecimiento_realizado:
                with archivo.open("ab") as salida:
                    salida.write(b"b")

                crecimiento_realizado = True

            return lectura_real(descriptor, cantidad)

        with patch.object(
            files.os,
            "read",
            side_effect=lectura_con_crecimiento,
        ):
            with self.assertRaises(ValueError):
                files.leer_archivo(archivo)

        self.assertTrue(crecimiento_realizado)

    def test_leer_archivo_tamano_maximo(self):
        archivo = self.home / "maximo.txt"
        contenido = b"A" * files.MAX_READ_SIZE
        archivo.write_bytes(contenido)

        resultado = files.leer_archivo(archivo)

        self.assertEqual(len(resultado), files.MAX_READ_SIZE)

    def test_rechaza_directorio_como_archivo(self):
        carpeta = self.home / "documentos"
        carpeta.mkdir()

        with self.assertRaises(ValueError):
            files.leer_archivo(carpeta)

    def test_leer_archivo_rechaza_enlace_simbolico(self):
        objetivo = self.home / "original.txt"
        objetivo.write_text("Contenido privado")

        enlace = self.home / "enlace.txt"
        enlace.symlink_to(objetivo)

        with self.assertRaises(OSError) as contexto:
            files.leer_archivo(enlace)

        self.assertEqual(contexto.exception.errno, errno.ELOOP)

    def test_leer_archivo_rechaza_directorio_enlace_simbolico(self):
        carpeta = self.home / "documentos"
        carpeta.mkdir()

        archivo = carpeta / "nota.txt"
        archivo.write_text("Contenido privado")

        enlace = self.home / "alias"
        enlace.symlink_to(carpeta, target_is_directory=True)

        with self.assertRaises(OSError) as contexto:
            files.leer_archivo(enlace / "nota.txt")

        self.assertIn(
            contexto.exception.errno,
            (errno.ELOOP, errno.ENOTDIR),
        )

    def test_leer_archivo_rechaza_enlaces_duro(self):
        original = self.home / "original.txt"
        original.write_text("Contenido privado")

        enlace_duro = self.home / "copia.txt"
        enlace_duro.hardlink_to(original)

        with self.assertRaises(PermissionError):
            files.leer_archivo(enlace_duro)

    def test_rechaza_archivo_binario(self):
        archivo = self.home / "imagen.png"
        archivo.write_bytes(b"\x89PNG\r\n\x1a\n")

        with self.assertRaises(ValueError):
            files.leer_archivo(archivo)

    def test_rechaza_archivo_mayor_al_limite(self):
        archivo = self.home / "grande.txt"
        archivo.write_bytes(b"A" * (files.MAX_READ_SIZE + 1))

        with self.assertRaises(ValueError):
            files.leer_archivo(archivo)

    def test_obtiene_informacion_del_archivo(self):
        archivo = self.home / "nota.txt"
        archivo.write_text("Hola", encoding="utf-8")

        resultado = files.informacion_archivo(archivo)

        self.assertEqual(resultado["nombre"], "nota.txt")
        self.assertEqual(resultado["extension"], ".txt")
        self.assertEqual(resultado["tamaño_bytes"], 4)

    def test_informacion_archivo_ruta_relativa(self):
        archivo = self.home / "documento.txt"
        archivo.write_text("Hola Jarvis")

        resultado = files.informacion_archivo("documento.txt")

        self.assertEqual(resultado["nombre"], "documento.txt")
        self.assertEqual(resultado["tamaño_bytes"], 11)

    def test_informacion_archivo_rechaza_enlace_duro(self):
        original = self.home / "original.txt"
        original.write_text("Contenido")

        enlace_duro = self.home / "copia.txt"
        enlace_duro.hardlink_to(original)

        with self.assertRaises(PermissionError):
            files.informacion_archivo(enlace_duro)

    def test_informacion_archivo_enlace_simbolico(self):
        original = self.home / "original.txt"
        original.write_text("Contenido")

        enlace = self.home / "alias.txt"
        enlace.symlink_to(original)

        with self.assertRaises(OSError) as contexto:
            files.informacion_archivo(enlace)

        self.assertEqual(contexto.exception.errno, errno.ELOOP)

    def test_lista_directorio(self):
        (self.home / "documento.txt").write_text("Hola")
        (self.home / "carpeta").mkdir()

        resultado = files.listar_directorio(self.home)

        nombres = {elemento["nombre"] for elemento in resultado}

        self.assertEqual(nombres, {"documento.txt", "carpeta"})

    def test_lista_directorio_omite_enlaces_simbolicos(self):
        original = self.home / "original.txt"
        original.write_text("Contenido")

        enlace = self.home / "alias.txt"
        enlace.symlink_to(original)

        resultados = files.listar_directorio(self.home)

        nombres = [elemento["nombre"] for elemento in resultados]

        self.assertIn("original.txt", nombres)
        self.assertNotIn("alias.txt", nombres)

    def test_lista_directorio_maneja_error_de_acceso(self):
        with patch.object(
            files.Path,
            "iterdir",
            side_effect=PermissionError("Acceso denegado"),
        ):
            resultado = files.listar_directorio(self.home)

        self.assertEqual(resultado, [])

    def test_busca_archivos(self):
        (self.home / "informe.txt").write_text("Contenido")
        (self.home / "foto.png").write_bytes(b"PNG")

        resultado = files.buscar_archivos(
            "informe",
            ruta=self.home,
        )

        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["nombre"], "informe.txt")

    def test_busqueda_omite_directorios_env(self):
        carpeta = self.home / ".env.production"
        carpeta.mkdir()
        (carpeta / "token.txt").write_text("TOKEN=privado")

        observado = {}

        def fake_walk(ruta, topdown, followlinks, onerror):
            directorios = [".env.production"]
            yield str(self.home), directorios, []
            observado["directorios"] = list(directorios)

        with patch.object(files.os, "walk", side_effect=fake_walk):
            resultado = files.buscar_archivos(
                    "token",
                    ruta=self.home,
            )

        self.assertEqual(resultado, [])
        self.assertNotIn(".env.production", observado["directorios"])

    def test_busqueda_omite_directorios_enlaces_simbolicos(self):
        carpeta = self.home / "documentos"
        carpeta.mkdir()

        archivo = carpeta / "nota.txt"
        archivo.write_text("Contenido")

        enlace = self.home / "alias"
        enlace.symlink_to(carpeta, target_is_directory=True)

        resultados = files.buscar_archivos("nota", self.home)

        rutas = [elemento["ruta"] for elemento in resultados]

        self.assertEqual(len(rutas), 1)
        self.assertEqual(rutas[0], str(archivo))

    def test_busqueda_maneja_error_de_recorrido(self):
        errores = []

        def fake_walk(ruta, topdown, followlinks, onerror):
            onerror(PermissionError("Acceso denegado"))
            errores.append(True)
            yield str(self.home), [], ["informe.txt"]

        (self.home / "informe.txt").write_text("Contenido")

        with patch.object(files.os, "walk", side_effect=fake_walk):
            resultado = files.buscar_archivos(
                "informe",
                ruta=self.home,
            )

        self.assertTrue(errores)
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["nombre"], "informe.txt")

    def test_rechaza_busqueda_vacia(self):
        with self.assertRaises(ValueError):
            files.buscar_archivos("   ", ruta=self.home)

    def test_abrir_archivo_seguro(self):
        archivo = self.home / "nota.txt"
        archivo.write_text("Hola Jarvis", encoding="utf-8")

        descriptor, relativa, original = files._abrir_archivo_seguro(
            archivo
        )

        try:
            self.assertEqual(os.fstat(descriptor).st_size, 11)
            self.assertEqual(relativa, Path("nota.txt"))
            self.assertEqual(original, archivo)
        finally:
            os.close(descriptor)

    def test_informacion_archivo_rechaza_directorio(self):
        carpeta = self.home / "documentos"
        carpeta.mkdir()

        with self.assertRaises(ValueError):
            files.informacion_archivo(carpeta)

if __name__ == "__main__":
    unittest.main()
