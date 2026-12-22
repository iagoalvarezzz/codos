"""Lectura y escritura de la configuración del temporizador."""

from dataclasses import replace
from datetime import timedelta

from .datos.almacen import Almacen
from .dominio.plan import Config

DURACIONES = ("bloque", "descanso", "descanso_largo", "aviso_extra_cada")

ATAJOS = {"pausar": "Ctrl+Alt+P", "descansar": "Ctrl+Alt+D", "nota": "Ctrl+Alt+N"}


def leer_config(almacen: Almacen) -> Config:
    cambios: dict[str, timedelta | int] = {}
    for clave in DURACIONES:
        if (valor := almacen.ajuste(clave)) is not None:
            cambios[clave] = timedelta(seconds=int(valor))
    if (valor := almacen.ajuste("bloques_por_ciclo")) is not None:
        cambios["bloques_por_ciclo"] = int(valor)
    return replace(Config(), **cambios)


def guardar_config(almacen: Almacen, config: Config) -> None:
    ajustes = {c: str(int(getattr(config, c).total_seconds())) for c in DURACIONES}
    almacen.guardar_ajustes(ajustes | {"bloques_por_ciclo": str(config.bloques_por_ciclo)})


def leer_atajos(almacen: Almacen) -> dict[str, str]:
    """Combinación de cada atajo. Vacía si se ha quitado."""
    guardados = {nombre: almacen.ajuste(f"atajo_{nombre}") for nombre in ATAJOS}
    return {n: ATAJOS[n] if valor is None else valor for n, valor in guardados.items()}


def guardar_atajo(almacen: Almacen, nombre: str, combinacion: str) -> None:
    almacen.guardar_ajustes({f"atajo_{nombre}": combinacion})
