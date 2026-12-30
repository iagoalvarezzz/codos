"""Mini contador: el tiempo a la vista cuando la ventana no lo está."""

from PySide6.QtCore import (
    QEasingCurve,
    QElapsedTimer,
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

from .espiral import Espiral
from .estilo import AMARILLO, TINTA, titular

MARGEN = 20
# Radio de la espiral cuando está completa y, desplegado, del extremo redondo que la rodea.
PUNTO = 29
AGARRE = 19  # lo que se puede pulsar aunque la espiral esté empezando
EXTREMO = 34
ANCHO = 192
DESPLEGAR_MS = 180
# Cada cuánto se pinta la espiral: en el tiempo extra avanza sin parar; antes, solo late.
DEPRISA_MS, DESPACIO_MS = 40, 100
# La ventana no cambia de tamaño: tiene el punto en el centro y sitio para los dos lados. Así
# desplegar no lo mueve ni un píxel. Lo transparente deja pasar el ratón a lo de debajo.
CENTRO = QPoint(ANCHO - EXTREMO, EXTREMO)
VENTANA = QSize(2 * CENTRO.x(), 2 * CENTRO.y())
ZONA_ESPIRAL = QRect(CENTRO.x() - 31, CENTRO.y() - 31, 62, 62)


class Mini(QWidget):
    """Una espiral que crece con el tiempo y, desplegado, también las cifras."""

    abrir = Signal()
    cambiado = Signal()  # de sitio, de lado o de forma: hay que recordarlo

    def __init__(self, menu: QMenu, plegado: bool = False) -> None:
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
        self.setFixedSize(VENTANA)
        self.plegado = plegado
        self.a_la_izquierda = True  # hacia dónde se despliega
        self._menu = menu
        self._rotulo = self._tiempo = ""
        self._negro = True
        self.espiral = Espiral()
        self._encima = False  # del botón de minimizar
        self._agarre: QPoint | None = None
        self._arrastrando = False
        self._abierto = 0.0 if plegado else 1.0
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animacion.valueChanged.connect(self._desplegar_hasta)
        self._desde = QElapsedTimer()
        self._pulso = QTimer(self)
        self._pulso.timeout.connect(self._mover_espiral)

    def poner(
        self, rotulo: str, tiempo: str, negro: bool, parte: float, sin_fin: bool = False
    ) -> None:
        """`parte` va de 0 a 1: el tamaño de la espiral. `sin_fin`, si sigue avanzando sola."""
        self.espiral.parte, self.espiral.sin_fin = parte, sin_fin
        nuevo = (rotulo.upper(), tiempo, negro)
        if nuevo != (self._rotulo, self._tiempo, self._negro):
            self._rotulo, self._tiempo, self._negro = nuevo
            self.setAccessibleName(f"{rotulo}, {tiempo}")
            if self.plegado:
                self.setToolTip(self.accessibleName())
            self.update()

    def _mover_espiral(self) -> None:
        # Si el PC se ha parado un rato, sigue donde estaba en vez de dar un salto.
        self.espiral.avanzar(min(self._desde.restart() / 1000, 0.25))
        self._pulso.setInterval(DEPRISA_MS if self.espiral.en_marcha else DESPACIO_MS)
        self.update(ZONA_ESPIRAL)

    # Sitio

    @property
    def centro(self) -> QPoint:
        """El centro del punto en la pantalla. Es lo que se recuerda."""
        return self.pos() + CENTRO

    def colocar(self, centro: QPoint | None, a_la_izquierda: bool = True) -> None:
        """En su último sitio o, si ya no hay pantalla ahí, abajo a la derecha."""
        if centro is None or QGuiApplication.screenAt(centro) is None:
            esquina = QGuiApplication.primaryScreen().availableGeometry().bottomRight()
            centro = esquina - QPoint(MARGEN + EXTREMO, MARGEN + EXTREMO)
        self.a_la_izquierda = a_la_izquierda
        self._elegir_lado(centro)
        self._mover(centro)

    def _elegir_lado(self, centro: QPoint) -> None:
        """Cambia de lado solo si no cabe en el que estaba."""
        zona = self._zona(centro)
        cabe_a_la_izquierda = centro.x() - CENTRO.x() >= zona.left()
        cabe_a_la_derecha = centro.x() + CENTRO.x() <= zona.right()
        if self.a_la_izquierda and not cabe_a_la_izquierda:
            self.a_la_izquierda = False
        elif not self.a_la_izquierda and not cabe_a_la_derecha:
            self.a_la_izquierda = True

    @staticmethod
    def _zona(punto: QPoint) -> QRect:
        pantalla = QGuiApplication.screenAt(punto) or QGuiApplication.primaryScreen()
        return pantalla.availableGeometry()

    def _mover(self, centro: QPoint, raton: QPoint | None = None) -> None:
        """Sin salirse de la pantalla. Plegado, deja hueco para poder desplegarse ahí mismo."""
        zona = self._zona(raton or centro).adjusted(EXTREMO, EXTREMO, -EXTREMO, -EXTREMO)
        if not self.plegado:
            largo = ANCHO - 2 * EXTREMO
            zona.adjust(largo * self.a_la_izquierda, 0, -largo * (not self.a_la_izquierda), 0)
        x = min(max(centro.x(), zona.left()), zona.right())
        y = min(max(centro.y(), zona.top()), zona.bottom())
        self.move(QPoint(x, y) - CENTRO)

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._agarre = None  # si se escondió mientras se arrastraba, no llegó el final
        self.colocar(self.centro, self.a_la_izquierda)  # puede haber cambiado la pantalla
        self._desde.start()
        self._pulso.start(DESPACIO_MS)

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._pulso.stop()
        self._encima = False

    # Plegar y desplegar

    def plegar(self, plegado: bool) -> None:
        if not plegado:
            self._elegir_lado(self.centro)
        self.plegado = plegado
        self._encima = False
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
        """Lo que se ve, de 0 (solo el punto) a 1 (entero)."""
        cerca = PUNTO + (EXTREMO - PUNTO) * abierto
        lejos = PUNTO + (CENTRO.x() - PUNTO) * abierto
        izquierda = lejos if self.a_la_izquierda else cerca
        return QRectF(CENTRO.x() - izquierda, CENTRO.y() - cerca, cerca + lejos, 2 * cerca)

    # Ratón

    def _en_el_punto(self, sitio: QPoint) -> bool:
        """Desplegado se puede pulsar en todo el extremo, no solo sobre el punto."""
        return abs(sitio.x() - CENTRO.x()) <= EXTREMO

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
        elif self.plegado or self._en_el_punto(agarre + CENTRO):
            self.plegar(not self.plegado)
        else:
            self.abrir.emit()

    def _mirar(self, sitio: QPoint) -> None:
        if not self.plegado:
            self._encima = self._en_el_punto(sitio)
            self.setToolTip("Minimizar" if self._encima else "")
            self.update()

    def enterEvent(self, evento) -> None:
        # Si el ratón entra de golpe, Windows no manda además un movimiento.
        self._mirar(evento.position().toPoint())

    def leaveEvent(self, _evento) -> None:
        self._encima = False
        self.update()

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
        pintor.drawEllipse(CENTRO, AGARRE, AGARRE)
        if self._abierto:
            self._pintar_fondo(pintor, fondo, tinta)
            if not ZONA_ESPIRAL.contains(evento.rect()):
                self._pintar_cifras(pintor, tinta)
        if self._encima:
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(tinta))
            pintor.drawEllipse(CENTRO, PUNTO - 5, PUNTO - 5)
            pintor.fillRect(QRectF(CENTRO.x() - 7, CENTRO.y() - 1.5, 14, 3), QColor(fondo))
        else:
            self.espiral.pintar(pintor, QPointF(CENTRO), fondo, tinta)

    def _pintar_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        pintor.save()
        pintor.setOpacity(min(self._abierto * 8, 1))
        # El borde separa el contador del fondo sea cual sea el programa de debajo.
        pintor.setPen(QPen(QColor(tinta), 2))
        pintor.setBrush(QColor(fondo))
        marco = self._forma(self._abierto).adjusted(1, 1, -1, -1)
        pintor.drawRoundedRect(marco, marco.height() / 2, marco.height() / 2)
        pintor.restore()

    def _pintar_cifras(self, pintor: QPainter, tinta: str) -> None:
        pintor.save()
        marco = self._forma(self._abierto).adjusted(1, 1, -1, -1)
        contorno = QPainterPath()
        contorno.addRoundedRect(marco, marco.height() / 2, marco.height() / 2)
        pintor.setClipPath(contorno)
        pintor.setOpacity(self._abierto**2)
        pintor.setPen(QColor(tinta))
        x = 20 if self.a_la_izquierda else CENTRO.x() + PUNTO + 6
        ancho = CENTRO.x() - PUNTO - 26
        self._escribir(pintor, QRect(x, EXTREMO - 20, ancho, 12), self._rotulo, 9, 104)
        self._escribir(pintor, QRect(x - 1, EXTREMO - 9, ancho + 2, 28), self._tiempo, 28, 100)
        pintor.restore()

    @staticmethod
    def _escribir(pintor: QPainter, zona: QRect, letra: str, px: int, espaciado: int) -> None:
        """Encoge la letra si no cabe a lo ancho."""
        ancho = QFontMetricsF(titular(100, espaciado)).horizontalAdvance(letra)
        pintor.setFont(titular(min(px, int(100 * (zona.width() - 2) / max(ancho, 1))), espaciado))
        opciones = Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip
        pintor.drawText(zona, opciones, letra)
