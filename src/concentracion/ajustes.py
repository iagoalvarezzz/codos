"""Lectura y escritura de la configuración del temporizador."""

from dataclasses import replace
from datetime import timedelta

from .datos.almacen import GENERAL, Almacen
from .dominio.plan import Config

DURACIONES = ("bloque", "descanso", "descanso_largo", "aviso_extra_cada")
MODO_PROGRAMAS = "programas"
# Lo que puede tener propio una asignatura, además de sus listas.
DE_PERFIL = (*DURACIONES, "bloques_por_ciclo", MODO_PROGRAMAS)


def leer_config(almacen: Almacen, perfil: int = GENERAL) -> Config:
    cambios: dict[str, timedelta | int] = {}
    for clave in DURACIONES:
        if (valor := almacen.ajuste(clave, perfil)) is not None:
            cambios[clave] = timedelta(seconds=int(valor))
    if (valor := almacen.ajuste("bloques_por_ciclo", perfil)) is not None:
        cambios["bloques_por_ciclo"] = int(valor)
    return replace(Config(), **cambios)


def guardar_config(almacen: Almacen, config: Config, perfil: int = GENERAL) -> None:
    ajustes = {c: str(int(getattr(config, c).total_seconds())) for c in DURACIONES}
    ciclo = {"bloques_por_ciclo": str(config.bloques_por_ciclo)}
    almacen.guardar_ajustes(ajustes | ciclo, perfil)
