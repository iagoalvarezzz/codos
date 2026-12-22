"""Ventana única. Cada pantalla ocupa toda la ventana y no hay diálogos que rellenar."""

from datetime import timedelta

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QStackedWidget, QWidget

from ..control import Control
from ..datos.almacen import Resultado, SesionInterrumpida
from .ajustes import Ajustes
from .cierre import Cierre
from .diario import Diario
from .estilo import RECURSOS, hoja
from .inicio import Inicio
from .marcha import Marcha
from .textos import hora


class Ventana(QMainWindow):
    def __init__(self, control: Control, interrumpidas: list[SesionInterrumpida] = ()) -> None:
        super().__init__()
        self.control = control
        self.setWindowTitle("Concentración")
        self.setWindowIcon(QIcon(str(RECURSOS / "icono.png")))
        self.setStyleSheet(hoja())
        self.setMinimumSize(380, 640)
        self.resize(440, 720)

        self.inicio = Inicio(control)
        self.marcha = Marcha(control)
        self.cierre = Cierre()
        self.diario = Diario(control)
        self.ajustes = Ajustes(control)
        self.pantallas = QStackedWidget()
        for pantalla in (self.inicio, self.marcha, self.cierre, self.diario, self.ajustes):
            self.pantallas.addWidget(pantalla)
        self.setCentralWidget(self.pantallas)

        self.inicio.empezar.connect(self.empezar)
        self.inicio.diario.connect(self.abrir_diario)
        self.inicio.ajustes.connect(lambda: self._ir(self.ajustes))
        self.diario.volver.connect(self.volver)
        self.ajustes.volver.connect(self.volver)
        self.marcha.terminar.connect(self.terminar)
        self.marcha.avisado.connect(self._avisar)
        self.cierre.guardar.connect(self.guardar)

        self.temporizador = QTimer(self)
        self.temporizador.setInterval(250)
        self.temporizador.timeout.connect(self.marcha.latido)
        self._hora_inicio = QTimer(self)
        self._hora_inicio.setInterval(10_000)
        self._hora_inicio.timeout.connect(self.inicio.actualizar_hora)
        self.volver()
        if interrumpidas:
            ultima = interrumpidas[-1]
            self.inicio.aviso.setText(
                f"La sesión de {ultima.asignatura} se cortó. "
                f"Está guardada hasta las {hora(ultima.fin)}."
            )
            self.inicio.aviso.show()

    def _ir(self, pantalla: QWidget) -> None:
        self.pantallas.setCurrentWidget(pantalla)
        # Sin esto Qt pasaría el foco al primer botón y parecería elegido.
        pantalla.setFocus()

    def volver(self) -> None:
        self.inicio.mostrar()
        self._ir(self.inicio)
        self._hora_inicio.start()

    def abrir_diario(self) -> None:
        self.diario.mostrar()
        self._ir(self.diario)

    def empezar(self, asignatura: str, objetivo: str) -> None:
        self.control.iniciar(asignatura, objetivo, self.control.previsto)
        self._hora_inicio.stop()
        self.inicio.aviso.hide()
        self.inicio.objetivo.clear()
        self.marcha.mostrar()
        self._ir(self.marcha)
        self.temporizador.start()

    def terminar(self) -> None:
        self.temporizador.stop()
        self.cierre.mostrar(self.control.terminar(), self.control.objetivo)
        self._ir(self.cierre)

    def guardar(self, recorte: timedelta, resultado: Resultado | None) -> None:
        self.control.archivar(recorte, resultado)
        self.volver()

    def _avisar(self) -> None:
        QApplication.beep()
        QApplication.alert(self)

    def _confirmar_salida(self) -> bool:
        pregunta = QMessageBox(self)
        pregunta.setWindowTitle("Concentración")
        pregunta.setText("Hay una sesión en marcha.")
        salir = pregunta.addButton("Terminar y salir", QMessageBox.ButtonRole.AcceptRole)
        seguir = pregunta.addButton("Seguir", QMessageBox.ButtonRole.RejectRole)
        pregunta.setDefaultButton(seguir)
        pregunta.exec()
        return pregunta.clickedButton() is salir

    def closeEvent(self, evento: QCloseEvent) -> None:
        if self.control.en_marcha:
            cerrando = self.pantallas.currentWidget() is self.cierre
            if not cerrando and not self._confirmar_salida():
                evento.ignore()
                return
            self.temporizador.stop()
            self.control.archivar(self.cierre.recorte if cerrando else timedelta(0), None)
        evento.accept()
