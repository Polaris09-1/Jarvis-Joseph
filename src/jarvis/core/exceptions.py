"""Jerarquía de excepciones de JARVIS.

Cada subsistema lanza excepciones propias para que las capas superiores puedan
distinguir un fallo de configuración de uno de seguridad o del modelo sin
inspeccionar mensajes de texto.
"""

from __future__ import annotations


class JarvisError(Exception):
    """Base de todos los errores propios."""


class ConfigError(JarvisError):
    """Configuración ausente, mal formada o con valores no permitidos."""


# --- Modelo -----------------------------------------------------------------


class ModelError(JarvisError):
    """Fallo al hablar con el servidor de modelos."""


class ModelUnavailableError(ModelError):
    """No se pudo conectar con el servidor (apagado, puerto incorrecto...)."""


class ModelNotFoundError(ModelError):
    """El servidor responde pero el modelo pedido no está instalado."""


class ModelTimeoutError(ModelError):
    """El servidor no respondió dentro del tiempo configurado."""


class ModelStreamError(ModelError):
    """La respuesta en streaming se interrumpió a medias."""


# --- Seguridad --------------------------------------------------------------


class SecurityError(JarvisError):
    """Base de los errores del motor de seguridad."""


class AuthorizationDenied(SecurityError):
    """La operación no puede ejecutarse.

    ``code`` es un identificador estable (apto para pruebas y auditoría) y
    ``reasons`` explica la decisión en lenguaje natural.
    """

    def __init__(self, code: str, reasons: tuple[str, ...] | list[str] = ()) -> None:
        self.code = code
        self.reasons = tuple(reasons)
        super().__init__(f"{code}: {'; '.join(self.reasons) or 'denegado'}")


class GrantError(SecurityError):
    """Autorización inexistente, caducada, revocada, usada o que no corresponde."""


class PathSecurityError(SecurityError):
    """Ruta rechazada por las protecciones del sistema de archivos."""


class AuditError(SecurityError):
    """No se pudo escribir o verificar el registro de auditoría."""


# --- Herramientas -----------------------------------------------------------


class ToolError(JarvisError):
    """Base de los errores de herramientas."""


class ToolNotFoundError(ToolError):
    """La herramienta pedida no está registrada."""


class ToolValidationError(ToolError):
    """Los argumentos no cumplen el esquema de la herramienta."""


class ToolExecutionError(ToolError):
    """La herramienta falló durante la ejecución."""


# --- Memoria ----------------------------------------------------------------


class MemoryStoreError(JarvisError):
    """Fallo del almacenamiento de memoria o historial."""


class MemoryCorruptionError(MemoryStoreError):
    """El almacén no supera la verificación de integridad."""


class MemoryValidationError(MemoryStoreError):
    """Dato rechazado antes de escribirse."""


# --- Orquestación -----------------------------------------------------------


class OrchestrationError(JarvisError):
    """Fallo al planificar o delegar una tarea."""
