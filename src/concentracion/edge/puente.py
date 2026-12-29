"""Programa que lanza Edge para hablar con la aplicación.

Solo pasa bytes de un lado a otro. Vive mientras la extensión mantiene la conexión y, si la
aplicación está cerrada, espera a que se abra.
"""

import argparse
import os
import sys
import threading
from typing import NoReturn

from PySide6.QtCore import QCoreApplication, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalSocket

from . import canal
from .mensajes import empaquetar

REINTENTAR_MS = 1000


def _descriptor(flujo, numero: int) -> int:
    """Entrada (0) o salida (1). Un programa sin consola puede no tenerlas abiertas."""
    if flujo is not None:
        return flujo.fileno()
    if sys.platform != "win32":
        return numero
    import ctypes
    import msvcrt

    obtener = ctypes.WinDLL("kernel32").GetStdHandle
    obtener.restype = ctypes.c_void_p
    return msvcrt.open_osfhandle(obtener(-10 - numero), 0)


class Puente(QObject):
    recibido = Signal(bytes)
    terminado = Signal()

    def __init__(self, nombre: str, entrada: int, salida: int) -> None:
        super().__init__()
        self._nombre, self._entrada, self._salida = nombre, entrada, salida
        self._aplicacion = QLocalSocket(self)
        self._aplicacion.connected.connect(self._presentar)
        self._aplicacion.readyRead.connect(self._a_extension)
        self._aplicacion.disconnected.connect(self._reintentar)
        self._aplicacion.errorOccurred.connect(lambda _: self._reintentar())
        self.recibido.connect(self._a_aplicacion)
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.setInterval(REINTENTAR_MS)
        self._espera.timeout.connect(self._conectar)

    def empezar(self) -> None:
        threading.Thread(target=self._leer, daemon=True).start()
        self._conectar()

    def _conectar(self) -> None:
        self._aplicacion.connectToServer(self._nombre)

    def _reintentar(self) -> None:
        self._espera.start()

    def _presentar(self) -> None:
        # La ruta permite saber si la aplicación se ha movido a otra carpeta.
        self._aplicacion.write(empaquetar({"tipo": "puente", "ruta": sys.executable}))
        self._escribir(empaquetar({"tipo": "conectada"}))

    def _leer(self) -> None:
        while trozo := os.read(self._entrada, 65536):
            self.recibido.emit(trozo)
        self.terminado.emit()

    def _a_aplicacion(self, trozo: bytes) -> None:
        # Sin aplicación no se guarda nada: al conectar, la extensión vuelve a saludar.
        if self._aplicacion.state() == QLocalSocket.LocalSocketState.ConnectedState:
            self._aplicacion.write(trozo)

    def _a_extension(self) -> None:
        self._escribir(self._aplicacion.readAll().data())

    def _escribir(self, datos: bytes) -> None:
        try:
            while datos:
                datos = datos[os.write(self._salida, datos) :]
        except OSError:
            self.terminado.emit()  # Edge ha cerrado la conexión


def main() -> NoReturn:
    opciones = argparse.ArgumentParser()
    opciones.add_argument("--canal", default=canal())
    # Edge añade el origen de la extensión y otros datos que no hacen falta.
    elegido = opciones.parse_known_args()[0].canal
    entrada, salida = _descriptor(sys.stdin, 0), _descriptor(sys.stdout, 1)
    if sys.platform == "win32":
        import msvcrt

        for descriptor in (entrada, salida):
            msvcrt.setmode(descriptor, os.O_BINARY)
    app = QCoreApplication(sys.argv[:1])
    puente = Puente(elegido, entrada, salida)
    puente.terminado.connect(app.quit)
    # Ya dentro del bucle: si Edge cierra enseguida, el aviso no se pierde y el proceso acaba.
    QTimer.singleShot(0, puente.empezar)
    codigo = app.exec()
    # El hilo que lee puede seguir dentro de Qt. Desmontarlo a la vez hacía fallar el cierre.
    os._exit(codigo)


if __name__ == "__main__":
    main()
