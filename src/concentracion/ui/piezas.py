"""Piezas que comparten las pantallas."""

from collections.abc import Callable

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .estilo import texto, titular

MARGEN = 24


def etiqueta(contenido: str = "") -> QLabel:
    """Rótulo pequeño en mayúsculas encima de una cifra."""
    rotulo = QLabel(contenido.upper())
    rotulo.setFont(titular(13, 104))
    return rotulo


def frase(contenido: str = "", px: int = 14) -> QLabel:
    rotulo = QLabel(contenido)
    rotulo.setFont(titular(px, 99))
    rotulo.setWordWrap(True)
    rotulo.setTextFormat(Qt.TextFormat.PlainText)
    return rotulo


def parrafo(contenido: str = "") -> QLabel:
    rotulo = QLabel(contenido)
    rotulo.setFont(texto())
    rotulo.setWordWrap(True)
    rotulo.setTextFormat(Qt.TextFormat.PlainText)
    return rotulo


def boton(
    contenido: str, accion: Callable | None = None, macizo: bool = False, alto: int = 58
) -> QPushButton:
    """Píldora: maciza para la acción principal, con borde para las demás."""
    pieza = QPushButton(contenido)
    pieza.setProperty("macizo", macizo)
    pieza.setFont(titular(14 if alto > 44 else 13, 99))
    pieza.setFixedHeight(alto)
    pieza.setStyleSheet(f"border-radius: {alto // 2}px;")
    if alto <= 44:
        pieza.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    pieza.setCursor(Qt.CursorShape.PointingHandCursor)
    # Solo se marca el foco al ir con el tabulador, no tras cada clic.
    pieza.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    if accion:
        pieza.clicked.connect(lambda: accion())
    return pieza


def pagina() -> tuple[QWidget, QVBoxLayout]:
    hoja = QWidget()
    caja = QVBoxLayout(hoja)
    caja.setContentsMargins(MARGEN, 20, MARGEN, MARGEN)
    caja.setSpacing(0)
    return hoja, caja


def fila(*piezas: QWidget | None, espacio: int = 10) -> QHBoxLayout:
    """Piezas en horizontal. None es un hueco que empuja."""
    caja = QHBoxLayout()
    caja.setSpacing(espacio)
    for pieza in piezas:
        if pieza is None:
            caja.addStretch(1)
        else:
            caja.addWidget(pieza)
    return caja


def cabecera(titulo: str, volver: Callable) -> QHBoxLayout:
    linea = fila(boton("Volver", volver, alto=40), frase(titulo, 26), espacio=14)
    linea.setStretch(1, 1)
    return linea


class Cifra(QLabel):
    """La cifra grande de cada pantalla. Encoge si no cabe, sin mover lo demás."""

    def __init__(self, contenido: str = "", maximo: int = 108) -> None:
        super().__init__(contenido)
        self._maximo = maximo
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # 0,85 es lo que sube el punto de la «i», lo más alto que se escribe aquí.
        self.setFixedHeight(round(maximo * 0.87))
        self.setMinimumWidth(1)

    def paintEvent(self, _evento) -> None:
        ancho = QFontMetricsF(titular(100, 100)).horizontalAdvance(self.text())
        px = min(self._maximo, int(100 * self.width() / max(ancho, 1)))
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        pintor.setFont(titular(px, 100))
        pintor.setPen(self.palette().color(self.foregroundRole()))
        # Unbounded deja un margen a la izquierda del primer trazo; se compensa.
        pintor.drawText(round(-px * 0.03), round(self.height() - self._maximo * 0.02), self.text())


class Pasos(QWidget):
    """Botones − y + que recorren una lista de valores."""

    cambiado = Signal(int)

    def __init__(self, valores: list[int], valor: int, alto: int = 44) -> None:
        super().__init__()
        self.menos = self._boton("−", -1, alto, "Menos")
        self.mas = self._boton("+", 1, alto, "Más")
        caja = fila(self.menos, self.mas, espacio=8)
        caja.setContentsMargins(0, 0, 0, 0)
        self.setLayout(caja)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.poner(valor, valores)

    def _boton(self, signo: str, salto: int, alto: int, nombre: str) -> QPushButton:
        pieza = boton(signo, lambda: self._mover(salto), alto=alto)
        pieza.setFixedWidth(alto)
        pieza.setStyleSheet(f"border-radius: {alto // 2}px; padding: 0;")
        pieza.setFont(titular(18))
        pieza.setAutoRepeat(True)
        pieza.setAccessibleName(nombre)
        return pieza

    @property
    def valor(self) -> int:
        return self._valores[self._indice]

    def poner(self, valor: int, valores: list[int] | None = None) -> None:
        """Se coloca en el valor de la lista más cercano, sin avisar del cambio."""
        if valores is not None:
            self._valores = valores
        self._indice = min(range(len(self._valores)), key=lambda i: abs(self._valores[i] - valor))
        self._activar()

    def _mover(self, salto: int) -> None:
        self._indice = min(max(self._indice + salto, 0), len(self._valores) - 1)
        self._activar()
        self.cambiado.emit(self.valor)

    def _activar(self) -> None:
        self.menos.setEnabled(self._indice > 0)
        self.mas.setEnabled(self._indice < len(self._valores) - 1)


class Flujo(QLayout):
    """Coloca las piezas en línea y salta de renglón cuando no caben."""

    def __init__(self, espacio: int = 8) -> None:
        super().__init__()
        self._piezas = []
        self._espacio = espacio
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, pieza) -> None:
        self._piezas.append(pieza)

    def count(self) -> int:
        return len(self._piezas)

    def itemAt(self, i: int):
        return self._piezas[i] if 0 <= i < len(self._piezas) else None

    def takeAt(self, i: int):
        return self._piezas.pop(i) if 0 <= i < len(self._piezas) else None

    def vaciar(self) -> None:
        while pieza := self.takeAt(0):
            pieza.widget().hide()
            pieza.widget().deleteLater()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, ancho: int) -> int:
        return self._colocar(QRect(0, 0, ancho, 0), mover=False)

    def setGeometry(self, zona: QRect) -> None:
        super().setGeometry(zona)
        self._colocar(zona, mover=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        alto = max((p.sizeHint().height() for p in self._piezas), default=0)
        return QSize(1, alto)

    def _colocar(self, zona: QRect, mover: bool) -> int:
        x, y, alto = zona.x(), zona.y(), 0
        for pieza in self._piezas:
            medida = pieza.sizeHint()
            ancho = min(medida.width(), zona.width())
            if x > zona.x() and x + ancho > zona.right() + 1:
                x, y, alto = zona.x(), y + alto + self._espacio, 0
            if mover:
                pieza.setGeometry(QRect(QPoint(x, y), QSize(ancho, medida.height())))
            x += ancho + self._espacio
            alto = max(alto, medida.height())
        return y + alto - zona.y()


class Barras(QWidget):
    """Una barra por día. Al elegir una, la pantalla enseña ese día."""

    elegido = Signal(object)

    ALTO = 110
    GROSOR = 24

    def __init__(self, letras: str) -> None:
        super().__init__()
        self._letras = letras
        self._valores = [0.0] * len(letras)
        self._textos = [""] * len(letras)
        self._hoy = 0
        self.seleccion: int | None = None
        self.setFixedHeight(self.ALTO + 34)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Estudio por día")

    def poner(self, valores: list[float], textos: list[str], hoy: int) -> None:
        self._valores, self._textos, self._hoy = valores, textos, hoy
        self.seleccion = None
        self.update()

    def elegir(self, dia: int | None) -> None:
        """Elegir otra vez el mismo día vuelve a la semana."""
        self.seleccion = None if dia == self.seleccion else dia
        self.update()
        self.elegido.emit(self.seleccion)

    def _columna(self, x: float) -> int:
        n = len(self._valores)
        return min(max(int(x * n / max(self.width(), 1)), 0), n - 1)

    def mousePressEvent(self, evento) -> None:
        self.elegir(self._columna(evento.position().x()))

    def keyPressEvent(self, evento) -> None:
        saltos = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}
        if evento.key() in saltos:
            origen = self._hoy if self.seleccion is None else self.seleccion
            dia = min(max(origen + saltos[evento.key()], 0), len(self._valores) - 1)
            if dia != self.seleccion:
                self.elegir(dia)
        else:
            super().keyPressEvent(evento)

    def event(self, evento) -> bool:
        if evento.type() == QEvent.Type.ToolTip:
            QToolTip.showText(evento.globalPos(), self._textos[self._columna(evento.x())], self)
            return True
        return super().event(evento)

    def paintEvent(self, _evento) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        tinta = self.palette().color(self.foregroundRole())
        tenue = QColor(tinta)
        tenue.setAlphaF(0.3)
        ancho = self.width() / len(self._valores)
        tope = max(self._valores) or 1
        pintor.fillRect(0, self.ALTO, self.width(), 3, tinta)
        pintor.setFont(titular(13))
        for i, valor in enumerate(self._valores):
            centro = (i + 0.5) * ancho
            color = tinta if self.seleccion in (None, i) else tenue
            if valor:
                alto = max(valor / tope * (self.ALTO - 4), 4)
                x, y, g = centro - self.GROSOR / 2, self.ALTO - alto, self.GROSOR
                # Redondeada por arriba y recta en la base.
                barra = QPainterPath()
                barra.addRoundedRect(x, y, g, alto + 4, 4, 4)
                recorte = QPainterPath()
                recorte.addRect(x, y, g, alto)
                pintor.fillPath(barra.intersected(recorte), color)
            zona = QRect(round(i * ancho), self.ALTO + 9, round(ancho), 18)
            pintor.setPen(color)
            pintor.drawText(zona, Qt.AlignmentFlag.AlignCenter, self._letras[i])
            if i == self._hoy:
                pintor.fillRect(round(centro) - 8, self.ALTO + 30, 16, 3, color)
