"""Reparto de las horas de estudio en bloques y descansos."""

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

CERO = timedelta(0)


def minutos(n: float) -> timedelta:
    return timedelta(minutes=n)


@dataclass(frozen=True)
class Config:
    bloque: timedelta = minutos(25)
    descanso: timedelta = minutos(5)
    descanso_largo: timedelta = minutos(15)
    bloques_por_ciclo: int = 4
    divisor_descanso: int = 5
    tope_descanso: timedelta = minutos(20)
    # Un resto más corto que esto se suma al último bloque.
    bloque_minimo: timedelta = minutos(15)
    aviso_extra_cada: timedelta = minutos(30)
    # Un hueco mayor entre dos actualizaciones se interpreta como PC suspendido.
    salto_maximo: timedelta = timedelta(seconds=30)

    def __post_init__(self) -> None:
        if min(self.bloque, self.descanso, self.descanso_largo, self.aviso_extra_cada) <= CERO:
            raise ValueError("Las duraciones deben ser mayores que cero")
        if self.bloques_por_ciclo < 1 or self.divisor_descanso < 1:
            raise ValueError("El ciclo y el divisor del descanso deben ser al menos 1")


class TipoPaso(StrEnum):
    ESTUDIO = "estudio"
    DESCANSO = "descanso"


@dataclass(frozen=True)
class Paso:
    tipo: TipoPaso
    duracion: timedelta


def duracion_bloque(config: Config, restante: timedelta | None) -> timedelta:
    """Duración del siguiente bloque. `restante` es None si no hay objetivo de horas."""
    if restante is None or restante <= CERO:
        return config.bloque
    if restante - config.bloque < config.bloque_minimo:
        return restante
    return config.bloque


def duracion_descanso(config: Config, trabajado: timedelta, largo: bool) -> timedelta:
    """El mayor entre el descanso base y una parte de lo trabajado, con tope."""
    base = config.descanso_largo if largo else config.descanso
    return max(base, min(trabajado / config.divisor_descanso, config.tope_descanso))


def planificar(config: Config, restante: timedelta, ciclo: int = 0) -> list[Paso]:
    """Bloques y descansos que faltan para completar `restante`, sin descanso al final."""
    pasos: list[Paso] = []
    while restante > CERO:
        bloque = duracion_bloque(config, restante)
        pasos.append(Paso(TipoPaso.ESTUDIO, bloque))
        restante -= bloque
        ciclo += 1
        if restante > CERO:
            largo = ciclo >= config.bloques_por_ciclo
            pasos.append(Paso(TipoPaso.DESCANSO, duracion_descanso(config, bloque, largo)))
            if largo:
                ciclo = 0
    return pasos
