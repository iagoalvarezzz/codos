"""Totales de estudio por día y asignatura."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import UTC, date, datetime, time, timedelta, tzinfo

from .tramos import ESTUDIO, Tramo


def inicio_del_dia(dia: date, zona: tzinfo | None = None, hora_cambio: int = 0) -> datetime:
    """Instante UTC en que empieza un día. Sin zona se usa la del sistema."""
    return datetime.combine(dia, time(hora_cambio), tzinfo=zona).astimezone(UTC)


def dia_de(momento: datetime, zona: tzinfo | None = None, hora_cambio: int = 0) -> date:
    dia = momento.astimezone(zona).date()
    if momento < inicio_del_dia(dia, zona, hora_cambio):
        dia -= timedelta(days=1)
    return dia


def repartir_por_dia(
    tramo: Tramo, zona: tzinfo | None = None, hora_cambio: int = 0
) -> Iterator[tuple[date, timedelta]]:
    inicio = tramo.inicio
    while inicio < tramo.fin:
        dia = dia_de(inicio, zona, hora_cambio)
        fin = min(inicio_del_dia(dia + timedelta(days=1), zona, hora_cambio), tramo.fin)
        yield dia, fin - inicio
        inicio = fin


def totales(
    tramos: Iterable[tuple[str, Tramo]], zona: tzinfo | None = None, hora_cambio: int = 0
) -> dict[date, dict[str, timedelta]]:
    """Estudio por día y asignatura a partir de pares (asignatura, tramo)."""
    resultado: dict[date, dict[str, timedelta]] = defaultdict(lambda: defaultdict(timedelta))
    for asignatura, tramo in tramos:
        if tramo.tipo in ESTUDIO:
            for dia, duracion in repartir_por_dia(tramo, zona, hora_cambio):
                resultado[dia][asignatura] += duracion
    return {dia: dict(por_asignatura) for dia, por_asignatura in resultado.items()}
