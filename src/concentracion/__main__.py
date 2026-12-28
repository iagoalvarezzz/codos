"""Arranque de la aplicación."""

import sys
from contextlib import suppress

from PySide6.QtCore import QLibraryInfo, QLocale, QLockFile, QTranslator
from PySide6.QtWidgets import QApplication, QMessageBox

from . import NOMBRE
from .control import Control
from .datos.almacen import Almacen
from .datos.esquema import EsquemaMasNuevo
from .dominio.reloj import RelojSistema
from .edge import canal
from .edge.instalar import version
from .edge.servidor import ServidorEdge
from .sistema import avisar_a_la_abierta, carpeta_datos, crear_sistema
from .ui.estilo import cargar_fuentes, texto
from .ui.ventana import Ventana


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Concentracion")  # la carpeta de los datos se llama así
    app.setStyle("Fusion")
    cargar_fuentes()
    app.setFont(texto())
    traductor = QTranslator(app)
    ruta_qt = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load(QLocale(QLocale.Language.Spanish), "qtbase", "_", ruta_qt):
        app.installTranslator(traductor)

    carpeta = carpeta_datos()
    carpeta.mkdir(parents=True, exist_ok=True)
    cerrojo = QLockFile(str(carpeta / "concentracion.lock"))
    cerrojo.setStaleLockTime(0)
    if not cerrojo.tryLock(100):
        if not avisar_a_la_abierta():
            QMessageBox.information(None, NOMBRE, "La aplicación ya está abierta.")
        return 0

    try:
        almacen = Almacen(carpeta / "concentracion.db")
    except EsquemaMasNuevo:
        QMessageBox.critical(
            None,
            NOMBRE,
            "Los datos son de una versión más nueva. Actualiza la aplicación para abrirlos.",
        )
        return 1
    sistema = crear_sistema()
    control = Control(almacen, RelojSistema(), sistema.sin_entrada)
    if sistema.hay_edge and control.preferencia("edge"):
        # Por si esta versión trae otra extensión o está en otra carpeta.
        with suppress(OSError):
            sistema.conectar_edge()
    edge = ServidorEdge(control.ahora, canal(), version())
    ventana = Ventana(control, almacen.cerrar_interrumpidas(), sistema, edge)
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
