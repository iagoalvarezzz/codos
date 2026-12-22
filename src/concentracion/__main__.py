"""Arranque de la aplicación."""

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QStandardPaths, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from .control import Control
from .datos.almacen import Almacen
from .datos.esquema import EsquemaMasNuevo
from .dominio.reloj import RelojSistema
from .sistema import avisar_a_la_abierta, crear_sistema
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
        if not avisar_a_la_abierta():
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
    sistema = crear_sistema()
    control = Control(almacen, RelojSistema(), sistema.sin_entrada)
    ventana = Ventana(control, almacen.cerrar_interrumpidas(), sistema)
    # Cerrar la ventana no siempre es salir: con una sesión en marcha sigue en la bandeja.
    app.setQuitOnLastWindowClosed(False)
    ventana.salir.connect(app.quit)
    # Al apagar Windows no da tiempo a preguntar nada: se guarda lo que haya.
    app.commitDataRequest.connect(lambda _: control.guardar())
    if "--oculta" not in sys.argv or not ventana.hay_bandeja:
        ventana.show()
    codigo = app.exec()
    almacen.cerrar()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
