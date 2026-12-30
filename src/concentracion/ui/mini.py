"""Mini contador: lo que se lleva de bloque a la vista cuando la ventana no lo está."""

from collections.abc import Callable
from itertools import product

from PySide6.QtCore import (
    QElapsedTimer,
    QMargins,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .dibujo import HOJA, Dibujo
from .espiral import Espiral
from .estilo import AMARILLO, TINTA, titular

MARGEN = 20
# Cada cuánto se pinta la figura: en el tiempo extra avanza sin parar; antes, solo late.
DEPRISA_MS, DESPACIO_MS = 40, 100

# Radio de la espiral cuando está completa y, con el tiempo, del extremo redondo que la rodea.
PUNTO = 29
AGARRE = 19  # lo que se puede pulsar aunque la espiral esté empezando
EXTREMO = 34
ANCHO = 192
# La ventana tiene la espiral en el centro y sitio para el tiempo a los dos lados.
CENTRO = QPoint(ANCHO - EXTREMO, EXTREMO)


class Mini(QWidget):
    """Una figura que cambia con el tiempo y, si se pide en los ajustes, también las cifras.

    Pulsarlo abre la ventana y arrastrarlo lo mueve. Cómo es solo se cambia en los ajustes.
    """

    CENTRO: QPoint  # el de la figura, dentro de la ventana
    ZONA: QRect  # lo que hay que volver a pintar cuando la figura se mueve
    ESQUINA: int  # radio de las del fondo
    # Si un descanso a mitad de bloque enseña la figura solo hasta donde se había llegado.
    desde_lo_hecho = False

    abrir = Signal()
    movido = Signal()

    def __init__(
        self, menu: QMenu, figura: Espiral | Dibujo, medida: QSize, relleno: bool, reloj: bool
    ) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        # La ventana nunca está activa, y sin esto no saldrían los textos de ayuda.
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)
        self.setWindowTitle("Mini contador")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(medida)
        self.figura = figura
        self.relleno = relleno
        self.reloj = reloj
        self._menu = menu
        self._rotulo = self._tiempo = ""
        self._negro = True
        self._agarre: QPoint | None = None
        self._arrastrando = False
        self._desde = QElapsedTimer()
        self._pulso = QTimer(self)
        self._pulso.timeout.connect(self._mover_figura)

    def poner(
        self,
        rotulo: str,
        tiempo: str,
        negro: bool,
        parte: float,
        sin_fin: bool = False,
        bloque: int = 0,
    ) -> None:
        """`parte` va de 0 a 1: cuánto se ve de la figura. `sin_fin`, si sigue avanzando sola."""
        self.figura.poner(parte, sin_fin, bloque)
        nuevo = (rotulo.upper(), tiempo, negro)
        if nuevo != (self._rotulo, self._tiempo, self._negro):
            self._rotulo, self._tiempo, self._negro = nuevo
            self.setAccessibleName(f"{rotulo}, {tiempo}")
            if not self.reloj:
                self.setToolTip(self.accessibleName())
            self.update()

    def _mover_figura(self) -> None:
        # Si el PC se ha parado un rato, sigue donde estaba en vez de dar un salto.
        self.figura.avanzar(min(self._desde.restart() / 1000, 0.25))
        self._pulso.setInterval(DEPRISA_MS if self.figura.en_marcha else DESPACIO_MS)
        self.update(self.ZONA)

    # Sitio

    @property
    def centro(self) -> QPoint:
        """El centro de la figura en la pantalla. Es lo que se recuerda."""
        return self.pos() + self.CENTRO

    def colocar(self, centro: QPoint | None, margen: int = 0) -> None:
        """En su último sitio o, si ya no hay pantalla ahí, abajo a la derecha."""
        if centro is None or QGuiApplication.screenAt(centro) is None:
            centro = QGuiApplication.primaryScreen().availableGeometry().bottomRight()
            margen = MARGEN
        self._elegir_lado(centro)
        self._mover(centro, margen=margen)

    def _elegir_lado(self, centro: QPoint) -> None:
        """A qué lado va el tiempo, si puede ir a más de uno."""

    def _hueco(self) -> QMargins:
        """Lo que tiene que caber en la pantalla alrededor del centro."""
        raise NotImplementedError

    @staticmethod
    def _zona(punto: QPoint) -> QRect:
        pantalla = QGuiApplication.screenAt(punto) or QGuiApplication.primaryScreen()
        return pantalla.availableGeometry()

    def _mover(self, centro: QPoint, raton: QPoint | None = None, margen: int = 0) -> None:
        """Sin salirse de la pantalla."""
        zona = self._zona(raton or centro).marginsRemoved(self._hueco() + margen)
        x = min(max(centro.x(), zona.left()), zona.right())
        y = min(max(centro.y(), zona.top()), zona.bottom())
        self.move(QPoint(x, y) - self.CENTRO)

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._agarre = None  # si se escondió mientras se arrastraba, no llegó el final
        self.colocar(self.centro)  # puede haber cambiado la pantalla
        self._desde.start()
        self._pulso.start(DESPACIO_MS)

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._pulso.stop()

    # Ratón

    def _forma(self) -> QRectF:
        """Lo que ocupa a la vista. El resto de la ventana es transparente."""
        raise NotImplementedError

    def mousePressEvent(self, evento) -> None:
        if not self._forma().contains(evento.position()):
            evento.ignore()
        elif evento.button() == Qt.MouseButton.LeftButton:
            self._agarre = evento.globalPosition().toPoint() - self.centro
            self._arrastrando = False

    def mouseMoveEvent(self, evento) -> None:
        if self._agarre is None:
            return
        raton = evento.globalPosition().toPoint()
        destino = raton - self._agarre
        lejos = (destino - self.centro).manhattanLength() >= QApplication.startDragDistance()
        if self._arrastrando or lejos:
            self._arrastrando = True
            self._mover(destino, raton)

    def mouseReleaseEvent(self, evento) -> None:
        if evento.button() != Qt.MouseButton.LeftButton or self._agarre is None:
            return
        self._agarre = None
        if self._arrastrando:
            self.movido.emit()
        else:
            self.abrir.emit()

    def contextMenuEvent(self, evento) -> None:
        self._menu.popup(evento.globalPos())

    # Dibujo

    def paintEvent(self, evento) -> None:
        fondo, tinta = (TINTA, AMARILLO) if self._negro else (AMARILLO, TINTA)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.relleno:
            # El borde separa el contador del fondo sea cual sea el programa de debajo.
            pintor.setPen(QPen(QColor(tinta), 2))
            pintor.setBrush(QColor(fondo))
            marco = self._forma().adjusted(1, 1, -1, -1)
            pintor.drawRoundedRect(marco, self.ESQUINA, self.ESQUINA)
        else:
            # Esto no se ve, pero Windows ya no deja pasar los clics a lo de debajo.
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(0, 0, 0, 1))
            self._pintar_sin_fondo(pintor, fondo, tinta)
        if self.reloj and not self.ZONA.contains(evento.rect()):
            self._pintar_cifras(pintor, fondo, tinta)
        self._pintar_figura(pintor, fondo, tinta)

    def _pintar_sin_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        """Por dónde se puede pulsar aunque no haya nada dibujado."""
        raise NotImplementedError

    def _pintar_cifras(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        raise NotImplementedError

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        raise NotImplementedError

    @staticmethod
    def _letra(zona: QRect, letra: str, px: int, espaciado: int) -> QFont:
        """Más pequeña si no cabe a lo ancho."""
        ancho = QFontMetricsF(titular(100, espaciado)).horizontalAdvance(letra)
        return titular(min(px, int(100 * (zona.width() - 2) / max(ancho, 1))), espaciado)


class MiniEspiral(Mini):
    """La espiral, que se separa sola de lo de debajo. Con el tiempo a un lado lleva fondo."""

    CENTRO = CENTRO
    ZONA = QRect(CENTRO.x() - 31, CENTRO.y() - 31, 62, 62)
    ESQUINA = EXTREMO - 1

    def __init__(self, menu: QMenu, reloj: bool = False) -> None:
        super().__init__(menu, Espiral(), QSize(2 * CENTRO.x(), 2 * CENTRO.y()), reloj, reloj)
        self.a_la_izquierda = True  # dónde va el tiempo

    def _elegir_lado(self, centro: QPoint) -> None:
        """Cambia de lado solo si no cabe en el que estaba."""
        zona = self._zona(centro)
        cabe_a_la_izquierda = centro.x() - CENTRO.x() >= zona.left()
        cabe_a_la_derecha = centro.x() + CENTRO.x() <= zona.right()
        if self.a_la_izquierda and not cabe_a_la_izquierda:
            self.a_la_izquierda = False
        elif not self.a_la_izquierda and not cabe_a_la_derecha:
            self.a_la_izquierda = True

    def _hueco(self) -> QMargins:
        hueco = QMargins(EXTREMO, EXTREMO, EXTREMO, EXTREMO)
        if self.reloj:
            largo = ANCHO - 2 * EXTREMO
            hueco += QMargins(largo, 0, 0, 0) if self.a_la_izquierda else QMargins(0, 0, largo, 0)
        return hueco

    def _forma(self) -> QRectF:
        if not self.reloj:
            return QRectF(CENTRO.x() - PUNTO, CENTRO.y() - PUNTO, 2 * PUNTO, 2 * PUNTO)
        return QRectF(0 if self.a_la_izquierda else CENTRO.x() - EXTREMO, 0, ANCHO, 2 * EXTREMO)

    def _pintar_sin_fondo(self, pintor: QPainter, _fondo: str, _tinta: str) -> None:
        pintor.drawEllipse(CENTRO, AGARRE, AGARRE)

    def _pintar_cifras(self, pintor: QPainter, _fondo: str, tinta: str) -> None:
        x = 20 if self.a_la_izquierda else CENTRO.x() + PUNTO + 6
        ancho = CENTRO.x() - PUNTO - 26
        rotulo = QRect(x, EXTREMO - 20, ancho, 12), self._rotulo, 9, 104
        tiempo = QRect(x - 1, EXTREMO - 9, ancho + 2, 28), self._tiempo, 28, 100
        pintor.setPen(QColor(tinta))
        for zona, letra, px, espaciado in (rotulo, tiempo):
            pintor.setFont(self._letra(zona, letra, px, espaciado))
            pintor.drawText(zona, Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip, letra)

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        self.figura.pintar(pintor, QPointF(CENTRO), fondo, tinta)


LADO = 112  # de la hoja del dibujo
AIRE = 14  # entre la hoja y el borde
MARCO = LADO + 2 * AIRE
CIFRAS = 24  # lo que crece por debajo con el tiempo


class MiniDibujo(Mini):
    """Un dibujo que se va formando y, si se pide, el tiempo debajo.

    Sin el fondo, cuatro esquinas marcan desde el principio todo lo que va a ocupar.
    """

    CENTRO = QPoint(MARCO // 2, MARCO // 2)
    ZONA = QRect(AIRE - 4, AIRE - 4, LADO + 8, LADO + 8)
    ESQUINA = 22
    desde_lo_hecho = True

    def __init__(
        self,
        menu: QMenu,
        sacar: Callable[[], int],
        relleno: bool = True,
        reloj: bool = False,
    ) -> None:
        medida = QSize(MARCO, MARCO + CIFRAS * reloj)
        super().__init__(menu, Dibujo(sacar), medida, relleno, reloj)

    def _hueco(self) -> QMargins:
        centro = self.CENTRO
        return QMargins(
            centro.x(), centro.y(), self.width() - centro.x(), self.height() - centro.y()
        )

    def _forma(self) -> QRectF:
        return QRectF(self.rect())

    def _pintar_sin_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        pintor.drawRect(self._forma())
        medio, alto = self.width() / 2, self.height() / 2
        esquina = QPainterPath(QPointF(medio - 3.5, alto - 28))
        esquina.lineTo(medio - 3.5, alto - 20)
        esquina.quadTo(medio - 3.5, alto - 3.5, medio - 20, alto - 3.5)
        esquina.lineTo(medio - 28, alto - 3.5)
        for x, y in product((1, -1), repeat=2):
            pintor.save()
            pintor.translate(medio, alto)
            pintor.scale(x, y)
            for color, ancho in ((fondo, 7), (tinta, 3)):
                redondo = (Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                lapiz = QPen(QColor(color), ancho, Qt.PenStyle.SolidLine, *redondo)
                pintor.strokePath(esquina, lapiz)
            pintor.restore()

    def _pintar_cifras(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        zona = QRect(AIRE, AIRE + LADO + 2, LADO, 26)
        if not self.relleno:
            zona.adjust(6, 0, -6, 0)
        fuente = self._letra(zona, self._tiempo, 22, 100)
        if not self.relleno:
            # Sobre el texto de otro programa las cifras no se leerían.
            sobra = zona.width() - QFontMetricsF(fuente).horizontalAdvance(self._tiempo) - 14
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(fondo))
            pintor.drawRoundedRect(QRectF(zona).adjusted(sobra / 2, 1, -sobra / 2, -1), 9, 9)
        pintor.setPen(QColor(tinta))
        pintor.setFont(fuente)
        pintor.drawText(zona, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, self._tiempo)

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        self.figura.pintar(pintor, QPointF(self.CENTRO), LADO / HOJA, fondo, tinta)
