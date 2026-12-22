"""Mini contador: el tiempo a la vista cuando la ventana está minimizada u oculta."""

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .estilo import AMARILLO, TINTA, titular

MARGEN = 20


class Mini(QWidget):
    abrir = Signal()
    movido = Signal(QPoint)

    def __init__(self, menu: QMenu) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Mini contador")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(148, 66)
        self._menu = menu
        self._rotulo = self._tiempo = ""
        self._negro = True
        self._agarre: QPoint | None = None
        self._arrastrando = False

    def poner(self, rotulo: str, tiempo: str, negro: bool) -> None:
        nuevo = (rotulo.upper(), tiempo, negro)
        if nuevo != (self._rotulo, self._tiempo, self._negro):
            self._rotulo, self._tiempo, self._negro = nuevo
            self.setAccessibleName(f"{rotulo}, {tiempo}")
            self.update()

    def colocar(self, punto: QPoint | None) -> None:
        """En su último sitio o, si ya no hay pantalla ahí, abajo a la derecha."""
        zona = QGuiApplication.primaryScreen().availableGeometry()
        if punto is not None:
            centro = QRect(punto, self.size()).center()
            if pantalla := QGuiApplication.screenAt(centro):
                zona = pantalla.availableGeometry()
            else:
                punto = None
        if punto is None:
            punto = zona.bottomRight() - QPoint(MARGEN, MARGEN)
        x = min(max(punto.x(), zona.left()), zona.right() - self.width() + 1)
        y = min(max(punto.y(), zona.top()), zona.bottom() - self.height() + 1)
        self.move(x, y)

    def mousePressEvent(self, evento) -> None:
        if evento.button() == Qt.MouseButton.LeftButton:
            self._agarre = evento.globalPosition().toPoint() - self.pos()
            self._arrastrando = False

    def mouseMoveEvent(self, evento) -> None:
        if self._agarre is None:
            return
        destino = evento.globalPosition().toPoint() - self._agarre
        lejos = (destino - self.pos()).manhattanLength() >= QApplication.startDragDistance()
        if self._arrastrando or lejos:
            self._arrastrando = True
            self.move(destino)

    def mouseReleaseEvent(self, evento) -> None:
        if evento.button() != Qt.MouseButton.LeftButton or self._agarre is None:
            return
        self._agarre = None
        if self._arrastrando:
            self.movido.emit(self.pos())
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
        pintor.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)
        pintor.setFont(titular(9, 104))
        pintor.drawText(QRect(14, 9, 120, 14), Qt.AlignmentFlag.AlignVCenter, self._rotulo)
        ancho = QFontMetricsF(titular(100, 100)).horizontalAdvance(self._tiempo)
        pintor.setFont(titular(min(32, int(100 * 120 / max(ancho, 1))), 100))
        pintor.drawText(QRect(13, 22, 122, 36), Qt.AlignmentFlag.AlignVCenter, self._tiempo)
