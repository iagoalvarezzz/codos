"""Nota rápida para apuntar una distracción y lista para verla en el descanso."""

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCursor, QGuiApplication, QKeyEvent
from PySide6.QtWidgets import QFrame, QLineEdit, QVBoxLayout, QWidget

from ..control import Control
from ..sistema.base import Sistema
from .estilo import TINTA, hoja, texto
from .piezas import boton, desplazable, etiqueta, fila, parrafo


class NotaRapida(QWidget):
    """Una línea sobre lo que estés haciendo. Intro guarda y Esc cierra."""

    def __init__(self, control: Control, sistema: Sistema) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self._control = control
        self._sistema = sistema
        self._anterior = 0
        self.setWindowTitle("Nota rápida")
        self.setStyleSheet(hoja() + f"QFrame#marco {{ border: 3px solid {TINTA}; }}")
        self.setFixedWidth(440)
        self.campo = QLineEdit(placeholderText="Apúntalo y sigue")
        self.campo.setFont(texto(17))
        self.campo.setMaxLength(300)
        self.campo.returnPressed.connect(self._guardar)

        marco = QFrame(objectName="marco")
        caja = QVBoxLayout(marco)
        caja.setContentsMargins(20, 18, 20, 18)
        caja.addWidget(etiqueta("Nota rápida"))
        caja.addWidget(self.campo)
        caja.addSpacing(6)
        caja.addWidget(parrafo("Intro guarda, Esc cierra. La verás en el descanso."))
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(marco)

    def abrir(self) -> None:
        if not self.isVisible():
            self._anterior = self._sistema.ventana_activa()
        pantalla = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        zona = pantalla.availableGeometry()
        self.adjustSize()
        self.move(zona.center().x() - self.width() // 2, zona.top() + zona.height() // 4)
        self.show()
        self.raise_()
        self.activateWindow()
        self.campo.setFocus()

    def _guardar(self) -> None:
        self._control.anotar(self.campo.text())
        self._cerrar()

    def _cerrar(self) -> None:
        self.campo.clear()
        self.hide()
        # Se vuelve a lo que se estaba haciendo, no a la ventana del temporizador.
        self._sistema.activar_ventana(self._anterior)

    def keyPressEvent(self, evento: QKeyEvent) -> None:
        if evento.key() == Qt.Key.Key_Escape:
            self._cerrar()
        else:
            super().keyPressEvent(evento)

    def changeEvent(self, evento: QEvent) -> None:
        # Al pulsar en otro sitio se esconde, pero lo escrito sigue ahí la próxima vez.
        if evento.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.hide()
        super().changeEvent(evento)


class Notas(QWidget):
    """Notas pendientes. Al marcarlas como hechas desaparecen."""

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._zona = desplazable(QWidget())
        caja = QVBoxLayout(self)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.addWidget(self._zona)

    def mostrar(self) -> None:
        lista = QWidget()
        caja = QVBoxLayout(lista)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(8)
        notas = self._control.notas()
        if notas:
            caja.addWidget(etiqueta("Notas"))
        for nota in notas:
            hecha = boton("Hecha", lambda n=nota: self._marcar(n), alto=32)
            linea = fila(parrafo(nota.texto), hecha)
            linea.setStretch(0, 1)
            caja.addLayout(linea)
        caja.addStretch(1)
        self._zona.setWidget(lista)

    def _marcar(self, nota) -> None:
        self._control.marcar_vista(nota)
        self.mostrar()
