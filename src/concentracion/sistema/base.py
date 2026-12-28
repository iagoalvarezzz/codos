"""Interfaz con el sistema operativo. Esta versión no hace nada."""

from collections.abc import Collection, Iterable
from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QStandardPaths, Signal

from ..dominio.programas import Programa


def carpeta_datos() -> Path:
    ubicacion = QStandardPaths.StandardLocation.AppLocalDataLocation
    return Path(QStandardPaths.writableLocation(ubicacion))


class Sistema(QObject):
    se_suspende = Signal()
    # Se ha vuelto a abrir la aplicación cuando ya estaba en marcha.
    abrir = Signal()
    # El instalador va a cambiar o a quitar el programa y pide que se cierre.
    cerrar = Signal()

    hay_arranque = False
    hay_edge = False
    hay_programas = False

    def sin_entrada(self) -> timedelta | None:
        """Tiempo desde la última pulsación o movimiento. None si no se puede saber."""
        return None

    def mantener_despierto(self, activo: bool) -> None:
        """Impide que el PC se suspenda por inactividad. La pantalla sí se puede apagar."""

    def ventana_activa(self) -> int:
        return 0

    def activar_ventana(self, ventana: int) -> None:
        """Devuelve el foco a la ventana que lo tenía."""

    def tapada(self, ventana: int, puntos: Iterable[QPoint]) -> bool:
        """Si otro programa está por encima de la ventana en alguno de esos puntos.

        Los puntos son píxeles de pantalla, contados desde la esquina del contenido.
        """
        return False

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
