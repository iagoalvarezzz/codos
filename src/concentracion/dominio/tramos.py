"""Tramos de una sesión y su recorte."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum


class TipoTramo(StrEnum):
    BLOQUE = "bloque"
    EXTRA = "extra"
    DESCANSO = "descanso"
    PAUSA = "pausa"
    DESCARTADO = "descartado"


ESTUDIO = frozenset({TipoTramo.BLOQUE, TipoTramo.EXTRA})


@dataclass(frozen=True)
class Tramo:
    tipo: TipoTramo
    inicio: datetime
    fin: datetime
    bloque: int
    # Solo en los descartados: qué era antes, para poder deshacer el recorte.
    original: TipoTramo | None = None

    @property
    def duracion(self) -> timedelta:
        return self.fin - self.inicio


def total_estudio(tramos: Iterable[Tramo]) -> timedelta:
    return sum((t.duracion for t in tramos if t.tipo in ESTUDIO), timedelta(0))


def estudio_entre(tramos: Iterable[Tramo], desde: datetime, hasta: datetime) -> timedelta:
    """Tiempo de estudio que cae dentro de un intervalo."""
    total = timedelta(0)
    for t in tramos:
        if t.tipo in ESTUDIO:
            total += max(min(t.fin, hasta) - max(t.inicio, desde), timedelta(0))
    return total


def descartar(tramos: Iterable[Tramo], desde: datetime, hasta: datetime) -> list[Tramo]:
    """Marca como descartado el estudio de un intervalo, sin borrar nada."""
    resultado: list[Tramo] = []
    for t in tramos:
        a, b = max(t.inicio, desde), min(t.fin, hasta)
        if t.tipo not in ESTUDIO or a >= b:
            resultado.append(t)
            continue
        if t.inicio < a:
            resultado.append(replace(t, fin=a))
        resultado.append(Tramo(TipoTramo.DESCARTADO, a, b, t.bloque, original=t.tipo))
        if b < t.fin:
            resultado.append(replace(t, inicio=b))
    return resultado


def descartar_final(tramos: Iterable[Tramo], cantidad: timedelta) -> list[Tramo]:
    """Descarta los últimos `cantidad` de estudio, saltando pausas y descansos."""
    tramos = list(tramos)
    if cantidad <= timedelta(0) or not tramos:
        return tramos
    desde = tramos[0].inicio
    for t in reversed(tramos):
        if t.tipo not in ESTUDIO:
            continue
        if t.duracion >= cantidad:
            desde = t.fin - cantidad
            break
        cantidad -= t.duracion
    return descartar(tramos, desde, tramos[-1].fin)
