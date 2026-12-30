"""Mini contador: el tiempo a la vista cuando la ventana no lo está."""

from PySide6.QtCore import QEasingCurve, QPoint, QRect, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .estilo import AMARILLO, TINTA, titular

MARGEN = 20
# Radio del punto y, desplegado, del extremo redondo que lo rodea.
PUNTO = 16
EXTREMO = 28
ANCHO = 176
DESPLEGAR_MS = 180
# La ventana no cambia de tamaño: tiene el punto en el centro y sitio para los dos lados. Así
# desplegar no lo mueve ni un píxel. Lo transparente deja pasar el ratón a lo de debajo.
CENTRO = QPoint(ANCHO - EXTREMO, EXTREMO)
VENTANA = QSize(2 * CENTRO.x(), 2 * CENTRO.y())


class Mini(QWidget):
    """Un punto que se llena con el tiempo y, desplegado, lo enseña también en cifras."""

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
        self._avance = 0.0
        self._agarre: QPoint | None = None
        self._arrastrando = False
        self._abierto = 0.0 if plegado else 1.0
        self._animacion = QVariantAnimation(self)
        self._animacion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animacion.valueChanged.connect(self._desplegar_hasta)

    def poner(self, rotulo: str, tiempo: str, negro: bool, avance: float) -> None:
        """`avance` va de 0 a 1: lleno, toca descansar o volver."""
        nuevo = (rotulo.upper(), tiempo, negro, avance)
        if nuevo != (self._rotulo, self._tiempo, self._negro, self._avance):
            self._rotulo, self._tiempo, self._negro, self._avance = nuevo
            self.setAccessibleName(f"{rotulo}, {tiempo}")
            if self.plegado:
                self.setToolTip(self.accessibleName())
            self.update()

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
            if not self.plegado:
                encima = self._en_el_punto(evento.position().toPoint())
                self.setToolTip("Minimizar" if encima else "")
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

    def contextMenuEvent(self, evento) -> None:
        self._menu.popup(evento.globalPos())

    # Dibujo

    def paintEvent(self, _evento) -> None:
        fondo, tinta = (TINTA, AMARILLO) if self._negro else (AMARILLO, TINTA)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        # El borde separa el contador del fondo sea cual sea el programa de debajo.
        pintor.setPen(QPen(QColor(tinta), 2))
        pintor.setBrush(QColor(fondo))
        marco = self._forma(self._abierto).adjusted(1, 1, -1, -1)
        pintor.drawRoundedRect(marco, marco.height() / 2, marco.height() / 2)
        self._pintar_punto(pintor, tinta)
        if self._abierto:
            contorno = QPainterPath()
            contorno.addRoundedRect(marco, marco.height() / 2, marco.height() / 2)
            pintor.setClipPath(contorno)
            pintor.setOpacity(self._abierto**2)
            pintor.fillRect(QRectF(CENTRO.x() - 5, CENTRO.y() - 1.25, 10, 2.5), QColor(tinta))
            pintor.setPen(QColor(tinta))
            x = 20 if self.a_la_izquierda else CENTRO.x() + PUNTO + 10
            ancho = CENTRO.x() - PUNTO - 30
            self._escribir(pintor, QRect(x, 9, ancho, 12), self._rotulo, 9, 104)
            self._escribir(pintor, QRect(x - 1, 20, ancho + 2, 28), self._tiempo, 27, 100)

    def _pintar_punto(self, pintor: QPainter, tinta: str) -> None:
        """Un anillo que se llena en el sentido de las agujas, desde arriba."""
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawEllipse(CENTRO, PUNTO - 1, PUNTO - 1)
        grueso = 5.5
        lado = 2 * PUNTO - grueso
        anillo = QRectF(CENTRO.x() - lado / 2, CENTRO.y() - lado / 2, lado, lado)
        pintor.setPen(QPen(QColor(tinta), grueso, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        pintor.drawArc(anillo, 90 * 16, round(-360 * 16 * self._avance))

    @staticmethod
    def _escribir(pintor: QPainter, zona: QRect, letra: str, px: int, espaciado: int) -> None:
        """Encoge la letra si no cabe a lo ancho."""
        ancho = QFontMetricsF(titular(100, espaciado)).horizontalAdvance(letra)
        pintor.setFont(titular(min(px, int(100 * (zona.width() - 2) / max(ancho, 1))), espaciado))
        opciones = Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip
        pintor.drawText(zona, opciones, letra)
