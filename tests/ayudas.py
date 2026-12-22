from datetime import timedelta

from concentracion.dominio.motor import Aviso, Motor
from concentracion.dominio.reloj import RelojSimulado


def m(minutos: float) -> timedelta:
    return timedelta(minutes=minutos)


def correr(
    motor: Motor, reloj: RelojSimulado, lapso: timedelta, paso: timedelta = timedelta(seconds=1)
) -> list[Aviso]:
    """Deja pasar el tiempo actualizando el motor como hará la interfaz."""
    avisos: list[Aviso] = []
    while lapso > timedelta(0):
        tramo = min(paso, lapso)
        avisos += motor.actualizar(reloj.avanzar(tramo))
        lapso -= tramo
    return avisos
