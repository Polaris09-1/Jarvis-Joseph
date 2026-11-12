
"""Router seguro para ejecutar herramientas autorizadas."""

from jarvis.tools.filesystem import queries as files


HERRAMIENTAS = {
    "listar_directorio": {
        "funcion": "listar_directorio",
        "requeridos": {},
        "opcionales": {
            "ruta": str,
            "mostrar_ocultos": bool,
        },
    },
    "buscar_archivos": {
        "funcion": "buscar_archivos",
        "requeridos": {
            "termino": str,
        },
        "opcionales": {
            "ruta": str,
            "limite": int,
        },
    },
    "informacion_archivo": {
        "funcion": "informacion_archivo",
        "requeridos": {
            "ruta": str,
        },
        "opcionales": {},
    },
    "leer_archivo": {
        "funcion": "leer_archivo",
        "requeridos": {
            "ruta": str,
        },
        "opcionales": {},
    },
}


def ejecutar_herramienta(nombre, argumentos):
    """Valida y ejecuta una herramienta autorizada."""

    if not isinstance(nombre, str) or nombre not in HERRAMIENTAS:
        return {
            "ok": False,
            "error": "Herramienta desconocida o no autorizada.",
        }

    if not isinstance(argumentos, dict):
        return {
            "ok": False,
            "error": "Los argumentos deben ser un diccionario.",
        }

    if not all(isinstance(clave, str) for clave in argumentos):
        return {
            "ok": False,
            "error": "Las claves de los argumentos deben ser texto.",
        }

    herramienta = HERRAMIENTAS[nombre]
    requeridos = herramienta["requeridos"]
    opcionales = herramienta["opcionales"]

    faltantes = requeridos.keys() - argumentos.keys()
    adicionales = argumentos.keys() - (requeridos.keys() | opcionales.keys())

    if faltantes:
        return {
            "ok": False,
            "error": f"Faltan argumentos obligatorios: {sorted(faltantes)}",
        }

    if adicionales:
        return {
            "ok": False,
            "error": f"Argumentos no permitidos: {sorted(adicionales)}",
        }

    for clave, valor in argumentos.items():
        tipo_esperado = requeridos.get(clave, opcionales.get(clave))

        if (
            not isinstance(valor, tipo_esperado)
            or (
                tipo_esperado is int
                and isinstance(valor, bool)
            )
        ):
            return {
                "ok": False,
                "error": f"Tipo de argumento inválido: {clave}.",
            }

    try:
        funcion = getattr(files, herramienta["funcion"])
        resultado = funcion(**argumentos)

        return {
            "ok": True,
            "resultado": resultado,
        }

    except Exception:
        return {
            "ok": False,
            "error": "No se pudo ejecutar la herramienta.",
        }
