"""Reloj real y reloj simulado.

Un instante lleva dos lecturas: la monótona mide duraciones y la UTC fecha los tramos.
"""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol


@dataclass(frozen=True)
class Instante:
    mono: timedelta
    utc: datetime


class Reloj(Protocol):
    def ahora(self) -> Instante: ...


class RelojSistema:
    def ahora(self) -> Instante:
        return Instante(timedelta(seconds=time.monotonic()), datetime.now(UTC))


class RelojSimulado:
    """Reloj de pruebas: el tiempo solo pasa cuando se le pide."""

    def __init__(self, utc: datetime = datetime(2027, 1, 11, 9, 0, tzinfo=UTC)) -> None:
        self._mono = timedelta(0)
        self._utc = utc

    def ahora(self) -> Instante:
        return Instante(self._mono, self._utc)

    def avanzar(self, lapso: timedelta) -> Instante:
        self._mono += lapso
        self._utc += lapso
        return self.ahora()

    def suspender(self, lapso: timedelta, mono_cuenta: bool = True) -> Instante:
        """Suspende el PC. Según el sistema, el reloj monótono sigue contando o se para."""
        if mono_cuenta:
            self._mono += lapso
        self._utc += lapso
        return self.ahora()

    def cambiar_hora(self, lapso: timedelta) -> Instante:
        """Ajuste de la hora del sistema, sin que pase tiempo."""
        self._utc += lapso
        return self.ahora()
