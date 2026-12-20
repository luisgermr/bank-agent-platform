"""Errores de aplicación compartidos por los adaptadores de entrada."""


class ConfigurationError(Exception):
    """Configuración inválida; el mensaje nombra la variable y la regla, nunca su valor."""
