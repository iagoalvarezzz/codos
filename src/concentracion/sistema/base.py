"""Interfaz con el sistema operativo. Esta versión no hace nada."""

from collections.abc import Collection
from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal

from ..dominio.programas import Programa


def carpeta_datos() -> Path:
    ubicacion = QStandardPaths.StandardLocation.AppLocalDataLocation
    return Path(QStandardPaths.writableLocation(ubicacion))


class Sistema(QObject):
    se_suspende = Signal()
    atajo = Signal(str)
    # Se ha vuelto a abrir la aplicación cuando ya estaba en marcha.
    abrir = Signal()

    hay_atajos = False
    hay_arranque = False
    hay_edge = False
    hay_programas = False

    def sin_entrada(self) -> timedelta | None:
        """Tiempo desde la última pulsación o movimiento. None si no se puede saber."""
        return None

    def mantener_despierto(self, activo: bool) -> None:
        """Impide que el PC se suspenda por inactividad. La pantalla sí se puede apagar."""

    def poner_atajos(self, atajos: dict[str, str]) -> set[str]:
        """Registra atajos globales, como {"nota": "Ctrl+Alt+N"}, en lugar de los anteriores.

        Devuelve los que no se han podido registrar porque los usa otro programa.
        """
        return set()

    def escribe_un_caracter(self, combinacion: str) -> bool:
        """Si en este teclado esa combinación escribe algo, como AltGr+E y «€»."""
        return False

    def ventana_activa(self) -> int:
        return 0

    def activar_ventana(self, ventana: int) -> None:
        """Devuelve el foco a la ventana que lo tenía."""

    def programas_abiertos(self, sin_ventana: Collection[str] = ()) -> list[Programa]:
        """Los que tienen ventana y, de `sin_ventana`, también los que siguen escondidos.

        Nunca incluye lo que es de Windows ni esta aplicación.
        """
        return []

    def pedir_cierre(self, exe: str) -> bool:
        """Como pulsar la X: el programa puede preguntar si guardar. False si no se permite."""
        return True

    def forzar_cierre(self, exe: str) -> bool:
        """Termina el programa y se pierde lo que no estuviera guardado."""
        return True

    def navegadores(self) -> list[Programa]:
        """Los instalados, menos Edge."""
        return []

    def arranca_con_windows(self) -> bool:
        return False

    def poner_arranque(self, activo: bool) -> None:
        pass

    def conectar_edge(self) -> Path:
        """Deja lista la conexión con Edge y devuelve la carpeta de la extensión."""
        return Path()
