"""Aviso de que un programa se va a cerrar, encima de todo y sin quitar el teclado."""

import math
from datetime import timedelta

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QApplication, QFrame, QVBoxLayout, QWidget

from ..dominio.programas import Programa
from .estilo import TINTA, hoja
from .piezas import etiqueta, fila, frase, parrafo

MARGEN = 24
CABEN = 3


class AvisoCierre(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Programa bloqueado")
        self.setStyleSheet(hoja() + f"QFrame#marco {{ border: 3px solid {TINTA}; }}")
        self.setFixedWidth(400)
        self._exes: set[str] = set()
        self.rotulo = etiqueta()
        self.programas = frase(px=20)
        self.segundos = frase(px=44)
        self.segundos.setWordWrap(False)
        self.segundos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # Con el ancho de «10» desde el principio, al llegar a 9 no se mueve nada.
        self.segundos.setFixedWidth(84)

        texto = QVBoxLayout()
        texto.setSpacing(6)
        texto.addWidget(self.rotulo)
        texto.addWidget(self.programas)
        texto.addWidget(parrafo("Guarda lo que tengas abierto."))
        self._marco = QFrame(objectName="marco")
        linea = fila()
        linea.setContentsMargins(20, 18, 20, 18)
        linea.addLayout(texto, 1)
        linea.addWidget(self.segundos)
        self._marco.setLayout(linea)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(self._marco)

    def poner(self, pendientes: list[tuple[Programa, timedelta]]) -> None:
        exes = {programa.exe for programa, _ in pendientes}
        anteriores, self._exes = self._exes, exes
        if not pendientes:
            self.hide()
            return
        nombres = [programa.nombre for programa, _ in pendientes]
        segundos = math.ceil(min(queda for _, queda in pendientes).total_seconds())
        self.rotulo.setText("SE CIERRA EN" if len(nombres) == 1 else "SE CIERRAN EN")
        self.programas.setText(juntar(nombres))
        self.segundos.setText(str(segundos))
        self.setAccessibleName(f"{juntar(nombres)}: se cierra en {segundos} segundos")
        if exes != anteriores:
            # Qt aún recuerda el alto de los nombres anteriores.
            self._marco.updateGeometry()
            self.setFixedHeight(self.heightForWidth(self.width()))
        if exes - anteriores:
            self._colocar()
            QApplication.beep()  # a pantalla completa puede que no se vea

    def _colocar(self) -> None:
        """Arriba y en el centro de la pantalla en la que está el ratón."""
        pantalla = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        zona = pantalla.availableGeometry()
        self.move(zona.center().x() - self.width() // 2, zona.top() + MARGEN)
        self.show()
        self.raise_()


def juntar(nombres: list[str]) -> str:
    """Discord, Steam y Spotify. A partir de cinco, los tres primeros y cuántos más."""
    if len(nombres) > CABEN + 1:
        nombres = [*nombres[:CABEN], f"{len(nombres) - CABEN} más"]
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]] if len(nombres) > 1 else nombres)
