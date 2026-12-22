"""Qué programas se cierran al estudiar y cuándo. No sabe nada de Windows."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from pathlib import PureWindowsPath

# Para guardar antes de pedir el cierre y, si se ha elegido forzar, para contestar después.
PLAZO = timedelta(seconds=10)
# Si se ha cancelado el cierre, cada cuánto se vuelve a pedir.
INSISTIR = timedelta(minutes=1)
# Un programa que cambia de ventana al arrancar no cuenta como abierto dos veces.
OLVIDO = timedelta(seconds=3)


@dataclass(frozen=True)
class Programa:
    exe: str  # nombre del archivo en minúsculas: «discord.exe»
    nombre: str
    forzar: bool = False


@dataclass(frozen=True)
class Reglas:
    """La lista dice qué se cierra o, si es de permitidos, lo único que no se cierra."""

    permitir: bool = False
    programas: tuple[Programa, ...] = ()

    def prohibe(self, exe: str) -> bool:
        # Una lista vacía nunca cierra nada, tampoco la de permitidos.
        en_lista = any(p.exe == exe for p in self.programas)
        return bool(self.programas) and en_lista != self.permitir

    @property
    def forzados(self) -> frozenset[str]:
        return frozenset(p.exe for p in self.programas if p.forzar and not self.permitir)


def es_del_sistema(ruta: str, windows: str) -> bool:
    """Lo que nunca se toca: lo que hay en la carpeta de Windows y lo que no se identifica."""
    if not ruta:
        return True
    archivo = PureWindowsPath(ruta)
    if archivo.is_relative_to(PureWindowsPath(windows)):
        return True
    partes = [parte.lower() for parte in archivo.parts]
    # Piezas de Windows que se instalan fuera: antivirus, widgets y teclado táctil.
    return (
        "windows defender" in partes
        or any(p.startswith(("microsoftwindows.", "microsoft.sechealthui")) for p in partes)
        or partes[-3:-1] == ["microsoft shared", "ink"]
    )


class Orden(StrEnum):
    INTENTO = "intento"
    PEDIR = "pedir"
    FORZAR = "forzar"


@dataclass
class _Seguido:
    programa: Programa
    cierra: timedelta
    visto: timedelta
    pedido: timedelta | None = None
    forzado: bool = False
    intocable: bool = False

    def cerrado(self, ahora: timedelta) -> bool:
        # Si ya se le había pedido, no hay duda: volver a abrirlo es otro intento.
        margen = OLVIDO if self.pedido is None else timedelta(0)
        return ahora - self.visto > margen


class Vigilante:
    """Sigue los programas prohibidos desde que aparecen hasta que se cierran.

    Dura lo que dura el bloqueo: al volver de un descanso empieza otro.
    """

    def __init__(self, reglas: Reglas) -> None:
        self._reglas = reglas
        self._seguidos: dict[str, _Seguido] = {}
        self._revisado: timedelta | None = None

    def revisar(
        self, ahora: timedelta, abiertos: Iterable[Programa]
    ) -> list[tuple[Orden, Programa]]:
        """Recibe los programas abiertos y devuelve lo que hay que hacer con ellos."""
        ordenes = []
        for programa in abiertos:
            if not self._reglas.prohibe(programa.exe):
                continue
            seguido = self._seguidos.get(programa.exe)
            if seguido is None:
                seguido = _Seguido(programa, cierra=ahora + PLAZO, visto=ahora)
                self._seguidos[programa.exe] = seguido
                # Lo que ya estaba abierto al empezar se cierra, pero no es un intento.
                if self._revisado is not None:
                    ordenes.append((Orden.INTENTO, programa))
            seguido.visto = ahora
            if orden := self._siguiente(seguido, ahora):
                ordenes.append((orden, programa))
        self._revisado = ahora
        self._seguidos = {exe: s for exe, s in self._seguidos.items() if not s.cerrado(ahora)}
        return ordenes

    def _siguiente(self, s: _Seguido, ahora: timedelta) -> Orden | None:
        if s.pedido is not None and ahora - s.pedido >= INSISTIR:
            # Sigue ahí. Se avisa otra vez, salvo que ya se sepa que no se puede cerrar.
            s.cierra = ahora if s.intocable else ahora + PLAZO
            s.pedido, s.forzado = None, False
        if s.pedido is None:
            if ahora < s.cierra:
                return None
            s.pedido = ahora
            return Orden.PEDIR
        fuerza = s.programa.exe in self._reglas.forzados and not s.forzado
        if fuerza and ahora - s.pedido >= PLAZO:
            s.forzado = True
            return Orden.FORZAR
        return None

    def no_se_deja(self, exe: str) -> bool:
        """Windows ha impedido cerrarlo. Dice si es la primera vez, para avisar solo una."""
        seguido = self._seguidos.get(exe)
        if seguido is None or seguido.intocable:
            return False
        seguido.intocable = True
        return True

    def por_cerrar(self, ahora: timedelta) -> list[tuple[Programa, timedelta]]:
        """Los que están en la cuenta atrás y lo que les queda."""
        return [
            (s.programa, max(s.cierra - ahora, timedelta(0)))
            for s in self._seguidos.values()
            if s.pedido is None and s.visto == self._revisado
        ]
