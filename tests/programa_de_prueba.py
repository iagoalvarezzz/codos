"""Un programa cualquiera para las pruebas de Windows.

pythonw programa_de_prueba.py REGISTRO [cierra | pregunta | se esconde]

Apunta en REGISTRO cuándo aparece y cuándo le piden que se cierre.
"""

import sys
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

REGISTRO, AL_CERRAR = sys.argv[1], sys.argv[2]


def apuntar(que):
    with open(REGISTRO, "a", encoding="utf-8") as archivo:
        archivo.write(f"{que} {time.time()}\n")


class Ventana(QWidget):
    def closeEvent(self, evento):
        apuntar("cierre")
        if AL_CERRAR == "pregunta":
            evento.ignore()
            respuesta = QMessageBox.question(self, "Sin guardar", "¿Guardar los cambios?")
            apuntar(f"respuesta-{respuesta.name}")
        elif AL_CERRAR == "se esconde":
            evento.ignore()
            self.hide()


app = QApplication([])
app.setQuitOnLastWindowClosed(AL_CERRAR == "cierra")
ventana = Ventana()
ventana.setWindowTitle("Programa de prueba")
ventana.resize(320, 200)
ventana.show()
QTimer.singleShot(0, lambda: apuntar("abierto"))
sys.exit(app.exec())
