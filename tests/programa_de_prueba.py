"""Un programa cualquiera para las pruebas de Windows.

pythonw programa_de_prueba.py REGISTRO [cierra | pregunta | se esconde]

Apunta en REGISTRO cuándo aparece y cuándo le piden que se cierre.
"""

import ctypes
import sys
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget

REGISTRO, AL_CERRAR = sys.argv[1], sys.argv[2]
MB_YESNOCANCEL = 0x3


def apuntar(que):
    with open(REGISTRO, "a", encoding="utf-8") as archivo:
        archivo.write(f"{que} {time.time()}\n")


class Ventana(QWidget):
    def closeEvent(self, evento):
        apuntar("cierre")
        if AL_CERRAR == "pregunta":
            evento.ignore()
            # Al salir de aquí: mientras tanto, Qt descartaría por su cuenta otro cierre.
            QTimer.singleShot(0, self.preguntar)
        elif AL_CERRAR == "se esconde":
            evento.ignore()
            self.hide()

    def preguntar(self):
        # El cuadro de Windows, como el del Bloc de notas: a los suyos Qt también los protege.
        ctypes.windll.user32.MessageBoxW(
            int(self.winId()), "¿Guardar los cambios?", "Sin guardar", MB_YESNOCANCEL
        )
        apuntar("respuesta")


app = QApplication([])
app.setQuitOnLastWindowClosed(AL_CERRAR == "cierra")
ventana = Ventana()
ventana.setWindowTitle("Programa de prueba")
ventana.resize(320, 200)
ventana.show()
QTimer.singleShot(0, lambda: apuntar("abierto"))
sys.exit(app.exec())
