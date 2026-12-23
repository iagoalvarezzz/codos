"""Piezas que comparten las pantallas."""

import math
from collections.abc import Callable

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .estilo import texto, titular

MARGEN = 24


def ficha(nombre: str, accion: Callable[[], None], antes: str = "") -> QPushButton:
    """Botón con un nombre que no es nuestro: se recorta si es largo y se respeta el «&»."""
    pieza = boton("", accion, alto=38)
    corto = pieza.fontMetrics().elidedText(nombre, Qt.TextElideMode.ElideRight, 280)
    pieza.setText(antes + corto.replace("&", "&&"))  # Qt usa «&» para marcar atajos
    pieza.setAccessibleName(nombre)
    return pieza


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


def vestir(pieza: QPushButton, macizo: bool = False, alto: int = 58) -> QPushButton:
    """Píldora: maciza para la acción principal, con borde para las demás."""
    pieza.setProperty("macizo", macizo)
    pieza.setFont(titular(14 if alto > 44 else 13, 99))
    pieza.setFixedHeight(alto)
    pieza.setStyleSheet(f"border-radius: {alto // 2}px;")
    if alto <= 44:
        pieza.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    pieza.setCursor(Qt.CursorShape.PointingHandCursor)
    # Solo se marca el foco al ir con el tabulador, no tras cada clic.
    pieza.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return pieza


def boton(
    contenido: str, accion: Callable | None = None, macizo: bool = False, alto: int = 58
) -> QPushButton:
    pieza = vestir(QPushButton(contenido), macizo, alto)
    if accion:
        pieza.clicked.connect(lambda: accion())
    return pieza


def desplazable(contenido: QWidget) -> QScrollArea:
    """Se desplaza en vertical solo si no cabe."""
    zona = QScrollArea(widgetResizable=True)
    zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    zona.setWidget(contenido)
    return zona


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


class SoloPara(QLabel):
    """Recuerda que lo que se está cambiando es de una sola asignatura."""

    def __init__(self) -> None:
        super().__init__()
        self.setFont(texto())
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setContentsMargins(0, 0, 0, 20)
        self.hide()

    def poner(self, asignatura: str) -> None:
        self.setText(f"Solo para {asignatura}")
        self.setVisible(bool(asignatura))


class Cifra(QLabel):
    """La cifra grande de cada pantalla. Encoge si no cabe, sin mover lo demás."""

    def __init__(self, contenido: str = "", maximo: int = 108) -> None:
        super().__init__(contenido)
        self._maximo = maximo
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # Lo más alto que se escribe aquí es el punto de la «i», que sube 0,85; las cifras
        # redondas bajan 0,02 de la línea. Lo que sobra evita que el borde las corte.
        self.setFixedHeight(round(maximo * 0.9))
        self.setMinimumWidth(1)

    def paintEvent(self, _evento) -> None:
        ancho = QFontMetricsF(titular(100, 100)).horizontalAdvance(self.text())
        px = min(self._maximo, int(100 * self.width() / max(ancho, 1)))
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        pintor.setFont(titular(px, 100))
        pintor.setPen(self.palette().color(self.foregroundRole()))
        # Unbounded deja un margen a la izquierda del primer trazo. Se compensa solo lo que
        # admite el «3», que es el que menos tiene: con más, se cortaría.
        base = self.height() - math.ceil(self._maximo * 0.03)
        pintor.drawText(QPointF(-px * 0.01, base), self.text())


class CifraEscrita(QLineEdit):
    """La cifra grande cuando además se puede escribir encima."""

    def __init__(self, maximo: int = 108) -> None:
        super().__init__()
        self._maximo = maximo
        self.setProperty("cifra", True)
        self.setMaxLength(14)
        # Con menos alto se corta el punto de la «i» de «Libre» y «5 min».
        self.setFixedHeight(round(maximo * 1.15))
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        self.setTextMargins(-3, 0, 0, 0)  # alinea el trazo con los rótulos sin cortarlo
        self.textChanged.connect(self._encajar)

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._encajar()

    def focusInEvent(self, evento) -> None:
        super().focusInEvent(evento)
        # Después del clic, que si no quitaría la selección.
        QTimer.singleShot(0, self.selectAll)

    def _encajar(self) -> None:
        ancho = QFontMetricsF(titular(100, 100)).horizontalAdvance(self.text())
        px = min(self._maximo, int(100 * (self.width() - 8) / max(ancho, 1)))
        self.setFont(titular(max(px, 20), 100))


class Pasos(QWidget):
    """Dos botones que recorren una lista ordenada de valores."""

    cambiado = Signal(int)

    def __init__(
        self,
        valores: list[int],
        valor: int,
        signos: tuple[str, str] = ("−", "+"),
        nombres: tuple[str, str] = ("Menos", "Más"),
    ) -> None:
        super().__init__()
        self._valores = valores
        self.menos = self._boton(signos[0], nombres[0], lambda: self._mover(self._anterior()))
        self.mas = self._boton(signos[1], nombres[1], lambda: self._mover(self._siguiente()))
        caja = fila(self.menos, self.mas, espacio=8)
        caja.setContentsMargins(0, 0, 0, 0)
        self.setLayout(caja)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.poner(valor)

    def _boton(self, signo: str, nombre: str, accion: Callable) -> QPushButton:
        pieza = boton(signo, accion, alto=44)
        pieza.setFixedWidth(44)
        pieza.setStyleSheet("border-radius: 22px; padding: 0;")
        pieza.setFont(titular(26 if signo in "‹›" else 18))
        pieza.setAutoRepeat(True)
        pieza.setAccessibleName(nombre)
        return pieza

    def poner(self, valor: int, valores: list[int] | None = None) -> None:
        """Fija el valor sin avisar del cambio. Puede ser uno que no esté en la lista."""
        if valores is not None:
            self._valores = valores
        self.valor = valor
        self.menos.setEnabled(self._anterior() is not None)
        self.mas.setEnabled(self._siguiente() is not None)

    def _anterior(self) -> int | None:
        return max((v for v in self._valores if v < self.valor), default=None)

    def _siguiente(self) -> int | None:
        return min((v for v in self._valores if v > self.valor), default=None)

    def _mover(self, valor: int | None) -> None:
        if valor is not None:
            self.poner(valor)
            self.cambiado.emit(valor)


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

    TECHO = 20  # sitio para el valor de la barra más alta
    ALTO = 130
    GROSOR = 24

    def __init__(self, letras: str) -> None:
        super().__init__()
        self._letras = letras
        self._valores = [0.0] * len(letras)
        self._textos = [""] * len(letras)
        self._etiquetas = [""] * len(letras)
        self._hoy: int | None = None
        self.seleccion: int | None = None
        self.setFixedHeight(self.ALTO + 34)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Estudio por día")

    def poner(
        self, valores: list[float], etiquetas: list[str], textos: list[str], hoy: int | None
    ) -> None:
        self._valores, self._etiquetas, self._textos = valores, etiquetas, textos
        self._hoy = hoy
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
            origen = self.seleccion
            if origen is None:
                origen = self._hoy or 0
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
        mayor = self._valores.index(max(self._valores))
        pintor.fillRect(0, self.ALTO, self.width(), 3, tinta)
        pintor.setFont(titular(13))
        for i, valor in enumerate(self._valores):
            centro = (i + 0.5) * ancho
            color = tinta if self.seleccion in (None, i) else tenue
            if valor:
                alto = max(valor / tope * (self.ALTO - self.TECHO), 4)
                x, y, g = centro - self.GROSOR / 2, self.ALTO - alto, self.GROSOR
                # Redondeada por arriba y recta en la base.
                barra = QPainterPath()
                barra.addRoundedRect(x, y, g, alto + 4, 4, 4)
                recorte = QPainterPath()
                recorte.addRect(x, y, g, alto)
                pintor.fillPath(barra.intersected(recorte), color)
                if i == mayor:
                    self._escribir_valor(pintor, i, centro, round(y))
            zona = QRect(round(i * ancho), self.ALTO + 9, round(ancho), 18)
            pintor.setPen(color)
            pintor.drawText(zona, Qt.AlignmentFlag.AlignCenter, self._letras[i])
            if i == self._hoy:
                pintor.fillRect(round(centro) - 8, self.ALTO + 30, 16, 3, color)

    def _escribir_valor(self, pintor: QPainter, i: int, centro: float, y: int) -> None:
        """Solo en la barra más alta: da la escala sin llenar el gráfico de números."""
        pintor.save()
        pintor.setFont(texto(12))
        pintor.setPen(self.palette().color(self.foregroundRole()))
        ancho = pintor.fontMetrics().horizontalAdvance(self._etiquetas[i]) + 2
        x = min(max(round(centro - ancho / 2), 0), self.width() - ancho)
        zona = QRect(x, y - self.TECHO, ancho, self.TECHO - 4)
        pintor.drawText(zona, Qt.AlignmentFlag.AlignCenter, self._etiquetas[i])
        pintor.restore()
