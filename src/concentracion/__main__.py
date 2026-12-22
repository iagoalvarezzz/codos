"""Arranque de la aplicación."""

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QStandardPaths, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .control import Control
from .datos.almacen import Almacen
from .datos.esquema import EsquemaMasNuevo
from .dominio.reloj import RelojSistema
from .ui.estilo import cargar_fuentes, texto
from .ui.ventana import Ventana


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Concentracion")
    app.setStyle("Fusion")
    cargar_fuentes()
    app.setFont(texto())
    traductor = QTranslator(app)
    ruta_qt = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(QLocale.Language.Spanish), "qtbase", "_", ruta_qt):
        app.installTranslator(traductor)

    ubicacion = QStandardPaths.StandardLocation.AppLocalDataLocation
    carpeta = Path(QStandardPaths.writableLocation(ubicacion))
    carpeta.mkdir(parents=True, exist_ok=True)
    cerrojo = QLockFile(str(carpeta / "concentracion.lock"))
    cerrojo.setStaleLockTime(0)
    if not cerrojo.tryLock(100):
        QMessageBox.information(None, "Concentración", "La aplicación ya está abierta.")
        return 0

    try:
        almacen = Almacen(carpeta / "concentracion.db")
    except EsquemaMasNuevo:
        QMessageBox.critical(
            None,
            "Concentración",
            "Los datos son de una versión más nueva. Actualiza la aplicación para abrirlos.",
        )
        return 1
    ventana = Ventana(Control(almacen, RelojSistema()), almacen.cerrar_interrumpidas())
    ventana.show()
    codigo = app.exec()
    almacen.cerrar()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
