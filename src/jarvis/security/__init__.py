"""Motor central de seguridad.

Flujo de una operación (ver :class:`jarvis.security.engine.SecurityEngine`)::

    identificar -> clasificar riesgo -> evaluar política -> autorizar
        -> (confirmación humana) -> revalidar -> ejecutar -> auditar

Ningún otro módulo decide por su cuenta si algo puede ejecutarse.
"""
