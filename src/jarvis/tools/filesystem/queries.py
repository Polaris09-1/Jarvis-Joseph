
"""Herramientas seguras de consulta del sistema de archivos."""

import os
import stat
from pathlib import Path

HOME = Path.home().resolve()
MAX_READ_SIZE = 1_000_000  # 1 MB
MAX_RESULTS = 200

# Directorios que Jarvis no debe explorar.
EXCLUDED_DIRS = {
    ".ssh",
    ".gnupg",
    ".aws",
    ".azure",
    ".kube",
    ".cache",
    ".venv",
    ".git",
    "node_modules",
}

# Nombres de archivos protegidos.
PROTECTED_NAMES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "credentials",
    "secrets",
}

PROTECTED_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
}

def validar_ruta(ruta):
    """Valida una ruta antes y después de resolverla."""

    ruta = Path(ruta).expanduser()

    if not ruta.is_absolute():
        ruta = HOME / ruta

    def comprobar_componentes(partes):
        partes = [parte.lower() for parte in partes]

        if any(parte in EXCLUDED_DIRS for parte in partes):
            raise PermissionError("Este directorio está protegido.")

        if any(
            parte in PROTECTED_NAMES
            or parte.startswith(".env.")
            or "credentials" in parte
            or "secret" in parte
            or Path(parte).suffix.lower() in PROTECTED_SUFFIXES
            for parte in partes
        ):
            raise PermissionError("Esta ruta contiene información protegida.")

    # Primera comprobación: antes de resolver la ruta.
    try:
        ruta_relativa = ruta.relative_to(HOME)
    except ValueError:
        raise PermissionError(
            "No puedes acceder fuera de tu directorio personal."
        ) from None

    comprobar_componentes(ruta_relativa.parts)

    # Segunda comprobación: después de resolver enlaces simbólicos.
    try:
        ruta_resuelta = ruta.resolve(strict=True)
        ruta_resuelta.relative_to(HOME)
    except FileNotFoundError:
        raise FileNotFoundError("La ruta indicada no existe.") from None
    except (ValueError, RuntimeError, OSError):
        raise PermissionError(
            "La ruta no es válida o está fuera de tu directorio personal."
        ) from None

    comprobar_componentes(ruta_resuelta.relative_to(HOME).parts)

    # Rechazar archivos con multiples enlaces duros.
    if ruta_resuelta.is_file() and ruta_resuelta.stat().st_nlink > 1:
        raise PermissionError(
            "No se permiten archivos con múltiples enlaces duros."
        )

    return ruta_resuelta

def listar_directorio(ruta="~", mostrar_ocultos=False):
    """Lista los archivos y carpetas de un directorio."""
    carpeta = validar_ruta(ruta)

    if not carpeta.is_dir():
        raise NotADirectoryError(f"No es un directorio: {carpeta}")

    resultados = []

    try:
        elementos = sorted(
            carpeta.iterdir(),
            key=lambda p: p.name.lower()
        )
    except OSError:
        return resultados

    for elemento in elementos:
        if not mostrar_ocultos and elemento.name.startswith("."):
            continue

        try:
            if elemento.is_symlink():
                continue

            valido = validar_ruta(elemento)
            tipo = "Carpeta" if valido.is_dir() else "Archivo"

            resultados.append({
                "nombre": valido.name,
                "tipo": tipo,
                "ruta": str(valido),
            })

        except (PermissionError, FileNotFoundError, OSError):
            continue

    return resultados


def buscar_archivos(termino, ruta="~", limite=50):
    """Busca archivos y carpetas sin recorrer directorios excluidos."""

    if not termino or not termino.strip():
        raise ValueError("Debes indicar un término de búsqueda.")

    carpeta = validar_ruta(ruta)

    if not carpeta.is_dir():
        raise NotADirectoryError(f"No es un directorio: {carpeta}")

    encontrados = []
    limite = max(1, min(int(limite), MAX_RESULTS))
    termino_lower = termino.lower()

    def ignorar_directorio(nombre):
        nombre_lower = nombre.lower()

        return (
            nombre_lower in EXCLUDED_DIRS
            or nombre_lower in PROTECTED_NAMES
            or nombre_lower.startswith(".env.")
            or "credentials" in nombre_lower
            or "secret" in nombre_lower
            or Path(nombre_lower).suffix.lower() in PROTECTED_SUFFIXES
        )

    for raiz, directorios, archivos in os.walk(
        carpeta,
        topdown=True,
        followlinks=False,
        onerror=lambda error: None,
    ):
        # Evitar entrar en directorios protegidos.
        directorios[:] = [
            nombre for nombre in directorios
            if (
                not ignorar_directorio(nombre)
                and not (Path(raiz) / nombre).is_symlink()
            )
        ]

        elementos = directorios + archivos

        for nombre in elementos:
            if termino_lower not in nombre.lower():
                continue

            ruta_elemento = Path(raiz) / nombre

            try:
                valido = validar_ruta(ruta_elemento)

                # No seguir enlaces simbólicos.
                if ruta_elemento.is_symlink():
                    continue

                encontrados.append({
                    "nombre": valido.name,
                    "tipo": "Carpeta" if valido.is_dir() else "Archivo",
                    "ruta": str(valido),
                })

            except (PermissionError, FileNotFoundError, OSError):
                continue

            if len(encontrados) >= limite:
                return encontrados

    return encontrados

def _abrir_archivo_seguro(ruta):
    """Abre un archivo dentro de HOME sin seguir enlaces simbólicos."""

    ruta_original = Path(ruta).expanduser()

    if not ruta_original.is_absolute():
        ruta_original = HOME / ruta_original

    try:
        relativa = ruta_original.relative_to(HOME)
    except ValueError:
        raise PermissionError(
            "No puedes acceder fuera de tu directorio personal."
        ) from None

    if not relativa.parts or any(
        parte in (".", "..") for parte in relativa.parts
    ):
        raise PermissionError("La ruta no es válida.")

    validar_ruta(ruta_original)

    flags_directorio = (
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    )

    flags_archivo = (
        os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    )

    descriptor_directorio = os.open(HOME, flags_directorio)

    try:
        for componente in relativa.parts[:-1]:
            nuevo_descriptor = os.open(
                componente,
                flags_directorio,
                dir_fd=descriptor_directorio,
            )

            os.close(descriptor_directorio)
            descriptor_directorio = nuevo_descriptor

        descriptor_archivo = os.open(
            relativa.parts[-1],
            flags_archivo,
            dir_fd=descriptor_directorio,
        )

    finally:
        os.close(descriptor_directorio)

    return descriptor_archivo, relativa, ruta_original


def informacion_archivo(ruta):
    """Obtiene información básica de un archivo mediante un descriptor seguro."""

    descriptor_archivo, relativa, ruta_original = _abrir_archivo_seguro(
        ruta
    )

    try:
        datos = os.fstat(descriptor_archivo)

        if not stat.S_ISREG(datos.st_mode):
            raise ValueError("Solo se permiten archivos normales.")

        if datos.st_nlink > 1:
            raise PermissionError(
                "No se permiten archivos con múltiples enlaces duros."
            )

        return {
            "nombre": relativa.parts[-1],
            "ruta": str(ruta_original),
            "extension": Path(relativa.parts[-1]).suffix,
            "tamaño_bytes": datos.st_size,
            "tamaño_mb": round(datos.st_size / (1024 * 1024), 2),
        }

    finally:
        os.close(descriptor_archivo)


def leer_archivo(ruta):
    """Lee archivos de texto pequeños usando descriptores seguros."""

    descriptor_archivo, _, _ = _abrir_archivo_seguro(ruta)

    try:
        datos = os.fstat(descriptor_archivo)

        if not stat.S_ISREG(datos.st_mode):
            raise ValueError("Solo se permiten archivos normales.")

        if datos.st_nlink > 1:
            raise PermissionError(
                "No se permiten archivos con múltiples enlaces duros."
            )

        if datos.st_size > MAX_READ_SIZE:
            raise ValueError(
                "El archivo supera el límite de lectura de 1 MB."
            )

        contenido = bytearray()

        while len(contenido) <= MAX_READ_SIZE:
            restante = MAX_READ_SIZE + 1 - len(contenido)

            bloque = os.read(
                descriptor_archivo,
                min(65536, restante),
            )

            if not bloque:
                break

            contenido.extend(bloque)

        if len(contenido) > MAX_READ_SIZE:
            raise ValueError(
                "El archivo supera el límite de lectura de 1 MB."
            )

        try:
            return contenido.decode("utf-8")

        except UnicodeDecodeError:
            raise ValueError("Este archivo no es texto UTF-8 legible.") from None

    finally:
        os.close(descriptor_archivo)
