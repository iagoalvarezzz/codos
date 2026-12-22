"""Duraciones y horas como se leen en pantalla."""

import math
import re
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


def semana_corta(lunes: date, hoy: date) -> str:
    """Esta semana, Semana pasada o 28 dic a 3 ene."""
    dias = (hoy - lunes).days
    if dias < 7:
        return "Esta semana"
    if dias < 14:
        return "Semana pasada"
    domingo = lunes + timedelta(days=6)
    desde = str(lunes.day)
    if lunes.month != domingo.month:
        desde += f" {MESES[lunes.month - 1]}"
    titulo = f"{desde} a {domingo.day} {MESES[domingo.month - 1]}"
    # Hace casi un año o más, el mes solo ya no basta.
    return f"{titulo} {domingo.year}" if dias > 300 else titulo


_HORAS = r"(?:(\d{1,2}(?:[.,]\d+)?)\s*h(?:oras?)?)?"
_MINUTOS = r"(?:(\d{1,4})\s*(?:m|min|mins|minutos?)?\.?)?"


def leer_minutos(escrito: str) -> int | None:
    """Entiende 47, 47 min, 1:30, 1h30, 1,5 h y 2 h. Un número solo son minutos.

    0 o «libre» es estudiar sin límite. None es que no se entiende.
    """
    escrito = escrito.strip().lower()
    if escrito == "libre":
        return 0
    if partes := re.fullmatch(r"(\d{1,2}):([0-5]\d)", escrito):
        return int(partes[1]) * 60 + int(partes[2])
    partes = re.fullmatch(rf"{_HORAS}\s*{_MINUTOS}", escrito)
    if not escrito or not partes:
        return None
    horas = float((partes[1] or "0").replace(",", "."))
    return round(horas * 60) + int(partes[2] or 0)
