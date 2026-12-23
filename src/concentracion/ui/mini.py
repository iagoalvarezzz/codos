"""Mini contador: el tiempo a la vista cuando la ventana está minimizada u oculta."""

from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .estilo import AMARILLO, TINTA, titular

MARGEN = 20
ENTERO = QSize(148, 66)
PUNTO = QSize(30, 30)
# Se puede pulsar en toda la esquina, no solo sobre el signo.
ESQUINA = QRect(112, 0, 36, 28)


class Mini(QWidget):
    """Entero enseña el tiempo; minimizado es un punto del color del momento."""

    abrir = Signal()
    movido = Signal(QPoint)
    minimizado = Signal(bool)

    def __init__(self, menu: QMenu, punto: bool = False) -> None:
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
        self.setFixedSize(PUNTO if punto else ENTERO)
        self._menu = menu
        self._punto = punto
        self._rotulo = self._tiempo = ""
        self._negro = True
        self._agarre: QPoint | None = None
        self._arrastrando = False

    def poner(self, rotulo: str, tiempo: str, negro: bool) -> None:
        nuevo = (rotulo.upper(), tiempo, negro)
        if nuevo != (self._rotulo, self._tiempo, self._negro):
            self._rotulo, self._tiempo, self._negro = nuevo
            self.setAccessibleName(f"{rotulo}, {tiempo}")
            if self._punto:
                self.setToolTip(self.accessibleName())
            self.update()

    def _sitio(self) -> QPoint:
        """Dónde está, o estaría, el contador entero: los dos comparten la esquina derecha."""
        return self.pos() - QPoint(ENTERO.width() - self.width(), 0)

    def _minimizar(self, punto: bool) -> None:
        sitio = self._sitio()
        self._punto = punto
        self.setFixedSize(PUNTO if punto else ENTERO)
        self.colocar(sitio)
        self.setToolTip(self.accessibleName() if punto else "")
        self.update()
        self.minimizado.emit(punto)

    def colocar(self, punto: QPoint | None) -> None:
        """En su último sitio o, si ya no hay pantalla ahí, abajo a la derecha."""
        zona = QGuiApplication.primaryScreen().availableGeometry()
        hasta_la_esquina = QPoint(ENTERO.width() - self.width(), 0)
        if punto is not None:
            # Vale con que se vea la esquina del signo o el centro del contador.
            entero = QRect(punto, ENTERO)
            esquina = entero.topRight() + QPoint(-PUNTO.width() // 2, PUNTO.height() // 2)
            sondas = (QGuiApplication.screenAt(p) for p in (esquina, entero.center()))
            if pantalla := next(filter(None, sondas), None):
                zona = pantalla.availableGeometry()
            else:
                punto = None
        if punto is None:
            hueco = QPoint(ENTERO.width() + MARGEN, ENTERO.height() + MARGEN)
            punto = zona.bottomRight() - hueco
        punto = punto + hasta_la_esquina
        x = min(max(punto.x(), zona.left()), zona.right() - self.width() + 1)
        y = min(max(punto.y(), zona.top()), zona.bottom() - self.height() + 1)
        self.move(x, y)

    def mousePressEvent(self, evento) -> None:
        if evento.button() == Qt.MouseButton.LeftButton:
            self._agarre = evento.globalPosition().toPoint() - self.pos()
            self._arrastrando = False

    def mouseMoveEvent(self, evento) -> None:
        if self._agarre is None:
            if not self._punto:
                encima = ESQUINA.contains(evento.position().toPoint())
                self.setToolTip("Minimizar" if encima else "")
            return
        destino = evento.globalPosition().toPoint() - self._agarre
        lejos = (destino - self.pos()).manhattanLength() >= QApplication.startDragDistance()
        if self._arrastrando or lejos:
            self._arrastrando = True
            self.move(destino)

    def mouseReleaseEvent(self, evento) -> None:
        if evento.button() != Qt.MouseButton.LeftButton or self._agarre is None:
            return
        agarre, self._agarre = self._agarre, None
        if self._arrastrando:
            self.movido.emit(self._sitio())
        elif self._punto:
            self._minimizar(False)
        elif ESQUINA.contains(agarre):
            self._minimizar(True)
        else:
            self.abrir.emit()

    def contextMenuEvent(self, evento) -> None:
        self._menu.popup(evento.globalPos())

    def paintEvent(self, _evento) -> None:
        fondo, tinta = (TINTA, AMARILLO) if self._negro else (AMARILLO, TINTA)
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        # El borde separa el contador del fondo sea cual sea el programa de debajo.
        pintor.setPen(QPen(QColor(tinta), 2))
        pintor.setBrush(QColor(fondo))
        marco = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._punto:
            pintor.drawEllipse(marco)
            return
        pintor.drawRoundedRect(marco, 16, 16)
        pintor.fillRect(124, 15, 10, 2, QColor(tinta))
        self._escribir(pintor, QRect(14, 9, 106, 14), self._rotulo, 9, 104)
        self._escribir(pintor, QRect(13, 22, 122, 36), self._tiempo, 32, 100)

    @staticmethod
    def _escribir(pintor: QPainter, zona: QRect, letra: str, px: int, espaciado: int) -> None:
        """Encoge la letra si no cabe a lo ancho."""
        ancho = QFontMetricsF(titular(100, espaciado)).horizontalAdvance(letra)
        pintor.setFont(titular(min(px, int(100 * (zona.width() - 2) / max(ancho, 1))), espaciado))
        opciones = Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextDontClip
        pintor.drawText(zona, opciones, letra)
