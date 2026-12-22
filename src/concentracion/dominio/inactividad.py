"""Ratos sin teclado ni ratón, para sugerir qué recortar al cerrar la sesión.

No basta con mirar la última actividad al cerrar: al volver y mover el ratón, esa hora
ya es la de la vuelta. Por eso se anota cada ausencia mientras ocurre.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

UMBRAL = timedelta(minutes=30)


@dataclass(frozen=True)
class Ausencia:
    desde: datetime
    hasta: datetime


class DetectorInactividad:
    def __init__(self, umbral: timedelta = UMBRAL) -> None:
        self._umbral = umbral
        self._ausencias: list[Ausencia] = []
        self._ultima_entrada: datetime | None = None

    def observar(self, ahora: datetime, sin_entrada: timedelta) -> None:
        """`sin_entrada` es el tiempo desde la última pulsación o movimiento."""
        entrada = ahora - sin_entrada
        previa = self._ultima_entrada
        if previa is None:
            self._ultima_entrada = entrada
        elif entrada > previa:
            if entrada - previa >= self._umbral:
                self._ausencias.append(Ausencia(previa, entrada))
            self._ultima_entrada = entrada

    def ausencias(self, ahora: datetime) -> list[Ausencia]:
        """Ausencias terminadas y, si la hay, la que sigue en curso."""
        previa = self._ultima_entrada
        if previa is not None and ahora - previa >= self._umbral:
            return [*self._ausencias, Ausencia(previa, ahora)]
        return list(self._ausencias)
