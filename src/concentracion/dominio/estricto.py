"""Modo estricto: terminar antes de tiempo cuesta un minuto de espera y escribir una frase.

Pone un obstáculo, no un candado: esperar y escribir siempre funciona.
"""

from datetime import timedelta

from .reloj import Instante

ESPERA = timedelta(seconds=60)
FRASE = "Quiero dejar de estudiar"


class Salida:
    def __init__(self, ahora: Instante) -> None:
        self._desde = ahora.mono

    def falta(self, ahora: Instante) -> timedelta:
        return max(ESPERA - (ahora.mono - self._desde), timedelta(0))

    def permite(self, escrito: str, ahora: Instante) -> bool:
        """Da igual cómo se pongan las mayúsculas, los espacios y el punto final."""
        escrito = " ".join(escrito.split()).rstrip(".").casefold()
        return not self.falta(ahora) and escrito == FRASE.casefold()
