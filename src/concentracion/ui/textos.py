"""Duraciones y horas como se leen en pantalla."""

import math
from datetime import date, datetime, timedelta


def reloj(duracion: timedelta, hacia_arriba: bool = False) -> str:
    """12:05 o 1:02:05. Una cuenta atrás redondea hacia arriba: acaba en 00:00, no antes."""
    segundos = duracion.total_seconds()
    total = math.ceil(segundos) if hacia_arriba else math.floor(segundos)
    horas, resto = divmod(total, 3600)
    minutos, segs = divmod(resto, 60)
    return f"{horas}:{minutos:02}:{segs:02}" if horas else f"{minutos:02}:{segs:02}"


def largo(duracion: timedelta) -> str:
    """45 min, 2 h o 2 h 15 min."""
    horas, minutos = divmod(round(duracion.total_seconds() / 60), 60)
    if not horas:
        return f"{minutos} min"
    return f"{horas} h {minutos} min" if minutos else f"{horas} h"


def hora(momento: datetime) -> str:
    return momento.astimezone().strftime("%H:%M")


DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def dia_corto(dia: date) -> str:
    """Lunes 11 ene. No depende del idioma de Windows."""
    return f"{DIAS[dia.weekday()].capitalize()} {dia.day} {MESES[dia.month - 1]}"
