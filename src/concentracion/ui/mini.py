"""Mini contador: el tiempo a la vista cuando la ventana no lo está."""

from collections.abc import Callable

from PySide6.QtCore import (
    QEasingCurve,
    QElapsedTimer,
    QMargins,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .dibujo import HOJA, Dibujo
from .espiral import Espiral
from .estilo import AMARILLO, TINTA, titular

MARGEN = 20
DESPLEGAR_MS = 180
# Cada cuánto se pinta la figura: en el tiempo extra avanza sin parar; antes, solo late.
DEPRISA_MS, DESPACIO_MS = 40, 100

# Radio de la espiral cuando está completa y, desplegado, del extremo redondo que la rodea.
PUNTO = 29
AGARRE = 19  # lo que se puede pulsar aunque la espiral esté empezando
EXTREMO = 34
ANCHO = 192
# La ventana tiene la espiral en el centro y sitio para desplegarse a los dos lados.
CENTRO = QPoint(ANCHO - EXTREMO, EXTREMO)


class Mini(QWidget):
    """Una figura que cambia con el tiempo y, desplegado, también las cifras.

    La ventana no cambia de tamaño: así desplegar no mueve la figura ni un píxel. Lo transparente
    deja pasar el ratón a lo de debajo.
    """

    CENTRO: QPoint  # el de la figura, dentro de la ventana
    VENTANA: QSize
    ZONA: QRect  # lo que hay que volver a pintar cuando la figura se mueve
    ESQUINA: int  # radio de las del fondo
    PRISA: float  # al desplegarse, cuánto antes que del todo es opaco el fondo
    # Si un descanso a mitad de bloque enseña la figura solo hasta donde se había llegado.
    desde_lo_hecho = False

    abrir = Signal()
    cambiado = Signal()  # de sitio, de lado o de forma: hay que recordarlo

    def __init__(self, menu: QMenu, figura: Espiral | Dibujo, plegado: bool = False) -> None:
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
        self.setMouseTracking(True)
        self.setFixedSize(self.VENTANA)
        self.plegado = plegado
        self.figura = figura
        self._menu = menu
        self._rotulo = self._tiempo = ""
        self._negro = True
        self._agarre: QPoint | None = None
        self._arrastrando = False
        self._abierto = 0.0 if plegado else 1.0
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animacion.valueChanged.connect(self._desplegar_hasta)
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
            if self.plegado:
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
        """Hacia dónde se despliega, si puede ser hacia más de uno."""

    def _hueco(self) -> QMargins:
        """Lo que tiene que caber en la pantalla alrededor del centro."""
        raise NotImplementedError

    @staticmethod
    def _zona(punto: QPoint) -> QRect:
        pantalla = QGuiApplication.screenAt(punto) or QGuiApplication.primaryScreen()
        return pantalla.availableGeometry()

    def _mover(self, centro: QPoint, raton: QPoint | None = None, margen: int = 0) -> None:
        """Sin salirse de la pantalla. Plegado, deja hueco para poder desplegarse ahí mismo."""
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

    # Plegar y desplegar

    def plegar(self, plegado: bool) -> None:
        if not plegado:
            self._elegir_lado(self.centro)
        self.plegado = plegado
        self._mover(self.centro)
        self.setToolTip(self.accessibleName() if plegado else "")
        self._animacion.stop()
        self._animacion.setStartValue(self._abierto)
        self._animacion.setEndValue(0.0 if plegado else 1.0)
        self._animacion.setDuration(DESPLEGAR_MS)
        self._animacion.start()
        self.cambiado.emit()

    def _desplegar_hasta(self, abierto: float) -> None:
        self._abierto = abierto
        self.update()

    def _forma(self, abierto: float) -> QRectF:
        """Lo que se ve, de 0 (solo la figura) a 1 (entero)."""
        raise NotImplementedError

    # Ratón

    def _en_la_figura(self, sitio: QPoint) -> bool:
        """Desplegado, si pulsar ahí pliega. En el resto abre la ventana."""
        raise NotImplementedError

    def mousePressEvent(self, evento) -> None:
        sitio = evento.position().toPoint()
        if not self._forma(0.0 if self.plegado else 1.0).contains(sitio):
            evento.ignore()
        elif evento.button() == Qt.MouseButton.LeftButton:
            self._agarre = evento.globalPosition().toPoint() - self.centro
            self._arrastrando = False

    def mouseMoveEvent(self, evento) -> None:
        if self._agarre is None:
            self._mirar(evento.position().toPoint())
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
        agarre, self._agarre = self._agarre, None
        if self._arrastrando:
            self.cambiado.emit()
        elif self.plegado or self._en_la_figura(agarre + self.CENTRO):
            self.plegar(not self.plegado)
        else:
            self.abrir.emit()

    def _mirar(self, sitio: QPoint) -> None:
        if not self.plegado:
            self.setToolTip("Minimizar" if self._en_la_figura(sitio) else "")

    def enterEvent(self, evento) -> None:
        # Si el ratón entra de golpe, Windows no manda además un movimiento.
        self._mirar(evento.position().toPoint())

    def contextMenuEvent(self, evento) -> None:
        self._menu.popup(evento.globalPos())

    # Dibujo

    def paintEvent(self, evento) -> None:
        fondo, tinta = (TINTA, AMARILLO) if self._negro else (AMARILLO, TINTA)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Esto no se ve, pero Windows ya no deja pasar los clics a lo de debajo.
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(0, 0, 0, 1))
        self._pintar_agarre(pintor)
        if self._abierto:
            pintor.save()
            self._pintar_fondo(pintor, fondo, tinta)
            pintor.restore()
            if not self.ZONA.contains(evento.rect()):
                pintor.save()
                pintor.setOpacity(self._abierto**2)
                pintor.setPen(QColor(tinta))
                pintor.setClipPath(self._contorno())
                self._pintar_cifras(pintor)
                pintor.restore()
        self._pintar_figura(pintor, fondo, tinta)

    def _pintar_agarre(self, pintor: QPainter) -> None:
        """Por dónde se puede pulsar aunque no haya nada dibujado."""
        raise NotImplementedError

    def _pintar_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        pintor.setOpacity(min(self._abierto * self.PRISA, 1))
        # El borde separa el contador del fondo sea cual sea el programa de debajo.
        pintor.setPen(QPen(QColor(tinta), 2))
        pintor.setBrush(QColor(fondo))
        pintor.drawPath(self._contorno())

    def _contorno(self) -> QPainterPath:
        marco = self._forma(self._abierto).adjusted(1, 1, -1, -1)
        esquina = min(self.ESQUINA, marco.height() / 2)
        contorno = QPainterPath()
        contorno.addRoundedRect(marco, esquina, esquina)
        return contorno

    def _pintar_cifras(self, pintor: QPainter) -> None:
        raise NotImplementedError

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        raise NotImplementedError

    @staticmethod
    def _escribir(
        pintor: QPainter, zona: QRect, letra: str, px: int, espaciado: int, centrada: bool = False
    ) -> None:
        """Encoge la letra si no cabe a lo ancho."""
        ancho = QFontMetricsF(titular(100, espaciado)).horizontalAdvance(letra)
        pintor.setFont(titular(min(px, int(100 * (zona.width() - 2) / max(ancho, 1))), espaciado))
        lado = Qt.AlignmentFlag.AlignHCenter if centrada else Qt.AlignmentFlag.AlignLeft
        opciones = lado | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip
        pintor.drawText(zona, opciones, letra)


class MiniEspiral(Mini):
    """La espiral y, a un lado, el rótulo y el tiempo."""

    CENTRO = CENTRO
    VENTANA = QSize(2 * CENTRO.x(), 2 * CENTRO.y())
    ZONA = QRect(CENTRO.x() - 31, CENTRO.y() - 31, 62, 62)
    ESQUINA = EXTREMO
    PRISA = 8

    def __init__(self, menu: QMenu, plegado: bool = False) -> None:
        super().__init__(menu, Espiral(), plegado)
        self.a_la_izquierda = True  # hacia dónde se despliega
        self._encima = False  # del botón de minimizar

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
        if not self.plegado:
            largo = ANCHO - 2 * EXTREMO
            hueco += QMargins(largo, 0, 0, 0) if self.a_la_izquierda else QMargins(0, 0, largo, 0)
        return hueco

    def _forma(self, abierto: float) -> QRectF:
        cerca = PUNTO + (EXTREMO - PUNTO) * abierto
        lejos = PUNTO + (CENTRO.x() - PUNTO) * abierto
        izquierda = lejos if self.a_la_izquierda else cerca
        return QRectF(CENTRO.x() - izquierda, CENTRO.y() - cerca, cerca + lejos, 2 * cerca)

    def _en_la_figura(self, sitio: QPoint) -> bool:
        """En todo el extremo, no solo sobre la espiral."""
        return abs(sitio.x() - CENTRO.x()) <= EXTREMO

    def _mirar(self, sitio: QPoint) -> None:
        super()._mirar(sitio)
        self._poner_encima(not self.plegado and self._en_la_figura(sitio))

    def _poner_encima(self, encima: bool) -> None:
        self._encima = encima
        self.update()

    def plegar(self, plegado: bool) -> None:
        self._poner_encima(False)
        super().plegar(plegado)

    def leaveEvent(self, _evento) -> None:
        self._poner_encima(False)

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._poner_encima(False)

    def _pintar_agarre(self, pintor: QPainter) -> None:
        pintor.drawEllipse(CENTRO, AGARRE, AGARRE)

    def _pintar_cifras(self, pintor: QPainter) -> None:
        x = 20 if self.a_la_izquierda else CENTRO.x() + PUNTO + 6
        ancho = CENTRO.x() - PUNTO - 26
        self._escribir(pintor, QRect(x, EXTREMO - 20, ancho, 12), self._rotulo, 9, 104)
        self._escribir(pintor, QRect(x - 1, EXTREMO - 9, ancho + 2, 28), self._tiempo, 28, 100)

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        if not self._encima:
            self.figura.pintar(pintor, QPointF(CENTRO), fondo, tinta)
            return
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(tinta))
        pintor.drawEllipse(CENTRO, PUNTO - 5, PUNTO - 5)
        pintor.fillRect(QRectF(CENTRO.x() - 7, CENTRO.y() - 1.5, 14, 3), QColor(fondo))


LADO = 112  # de la hoja del dibujo
AIRE = 14  # entre la hoja y el borde
CIFRAS = 38  # lo que ocupa el tiempo debajo
MARCO = LADO + 2 * AIRE  # lo que delimitan las cuatro esquinas


class MiniDibujo(Mini):
    """Un dibujo que se va formando y, desplegado, un fondo con el tiempo debajo.

    Sin el fondo, cuatro esquinas marcan desde el principio todo lo que va a ocupar.
    """

    CENTRO = QPoint(AIRE + LADO // 2, AIRE + LADO // 2)
    VENTANA = QSize(MARCO, LADO + AIRE + CIFRAS)
    ZONA = QRect(AIRE - 4, AIRE - 4, LADO + 8, LADO + 8)
    ESQUINA = 22
    PRISA = 1.5
    desde_lo_hecho = True

    def __init__(self, menu: QMenu, sacar: Callable[[], int], plegado: bool = False) -> None:
        super().__init__(menu, Dibujo(sacar), plegado)

    def _hueco(self) -> QMargins:
        """Siempre el del contador entero: al pie de la pantalla, el tiempo tiene que caber."""
        centro, medida = self.CENTRO, self.VENTANA
        derecha, abajo = medida.width() - centro.x(), medida.height() - centro.y()
        return QMargins(centro.x(), centro.y(), derecha, abajo)

    def _forma(self, abierto: float) -> QRectF:
        return QRectF(0, 0, MARCO, MARCO + (self.height() - MARCO) * abierto)

    def _en_la_figura(self, sitio: QPoint) -> bool:
        return sitio.y() < AIRE + LADO

    def _pintar_agarre(self, pintor: QPainter) -> None:
        pintor.drawRect(self._forma(0.0))

    def _pintar_cifras(self, pintor: QPainter) -> None:
        zona = QRect(AIRE, AIRE + LADO + 2, LADO, CIFRAS - 12)
        self._escribir(pintor, zona, self._tiempo, 22, 100, centrada=True)

    def _pintar_figura(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        if self._abierto < 1:
            self._pintar_esquinas(pintor, fondo, tinta)
        self.figura.pintar(pintor, QPointF(self.CENTRO), LADO / HOJA, fondo, tinta)

    def _pintar_esquinas(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        pintor.save()
        pintor.setOpacity(1 - self._abierto)
        pintor.translate(self.CENTRO)
        borde, curva, final = MARCO / 2 - 3.5, MARCO / 2 - 20, MARCO / 2 - 28
        esquina = QPainterPath(QPointF(borde, final))
        esquina.lineTo(borde, curva)
        esquina.quadTo(borde, borde, curva, borde)
        esquina.lineTo(final, borde)
        for _ in range(4):
            pintor.rotate(90)
            for color, ancho in ((fondo, 7), (tinta, 3)):
                redondo = (Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
                lapiz = QPen(QColor(color), ancho, Qt.PenStyle.SolidLine, *redondo)
                pintor.strokePath(esquina, lapiz)
        pintor.restore()
