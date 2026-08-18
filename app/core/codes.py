"""Generación de códigos de sala. Lógica pura, sin framework."""

import random
import string

_ALFABETO = string.ascii_uppercase + string.digits


def generar_codigo(longitud: int = 6) -> str:
    """Devuelve un código alfanumérico (A-Z y 0-9) de la longitud pedida."""
    return "".join(random.choices(_ALFABETO, k=longitud))
