"""Modo estricto: lo que hay que hacer para terminar antes de tiempo."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from ..control import Control
from ..dominio.estricto import FRASE, Salida
from ..dominio.motor import Estado
from .estilo import AMARILLO, TINTA, hoja, texto
from .piezas import Cifra, boton, etiqueta, frase, pagina, parrafo
from .textos import reloj


class SalidaEstricta(QWidget):
    seguir = Signal()
    terminar = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._salida: Salida | None = None
        self.contador = Cifra(maximo=120)
        self.campo = QLineEdit(placeholderText="Escribe la frase")
        self.campo.setFont(texto(17))
        self.campo.textChanged.connect(self.pintar)
        self.campo.returnPressed.connect(lambda: self.boton_terminar.click())
        self.boton_seguir = boton("Seguir estudiando", self.seguir.emit, macizo=True, alto=64)
        self.boton_terminar = boton("Terminar", self.terminar.emit)

        lamina, caja = pagina()
        caja.addStretch(2)
        caja.addWidget(etiqueta("¿Terminar antes de tiempo?"))
        caja.addSpacing(12)
        caja.addWidget(self.contador)
        caja.addSpacing(24)
        caja.addWidget(parrafo("Cuando llegue a cero, escribe esta frase:"))
        caja.addSpacing(8)
        caja.addWidget(frase(FRASE, 20))
        caja.addSpacing(12)
        caja.addWidget(self.campo)
        caja.addStretch(3)
        caja.addWidget(self.boton_seguir)
        caja.addSpacing(12)
        caja.addWidget(self.boton_terminar)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        """Volver a entrar empieza la cuenta de nuevo."""
        self._salida = Salida(self._control.ahora())
        self.campo.clear()
        estudiando = self._control.motor.estado in (Estado.BLOQUE, Estado.EXTRA)
        self.setStyleSheet(hoja(TINTA, AMARILLO) if estudiando else hoja())
        self.pintar()

    def pintar(self) -> None:
        if self._salida is None:
            return
        ahora = self._control.ahora()
        self.contador.setText(reloj(self._salida.falta(ahora), hacia_arriba=True))
        self.boton_terminar.setEnabled(self._salida.permite(self.campo.text(), ahora))
