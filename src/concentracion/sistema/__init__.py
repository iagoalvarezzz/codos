"""Lo que depende de Windows. En otro sistema la aplicación funciona, pero sin ello."""

import sys

from .base import Sistema, carpeta_datos

__all__ = ["avisar_a_la_abierta", "carpeta_datos", "crear_sistema"]


def crear_sistema() -> Sistema:
    if sys.platform == "win32":
        from .windows import SistemaWindows

        return SistemaWindows()
    return Sistema()


def avisar_a_la_abierta() -> bool:
    """Pide a la aplicación que ya está abierta que se muestre. False si no se puede."""
    if sys.platform == "win32":
        from .windows import avisar_a_la_abierta as avisar

        return avisar()
    return False
