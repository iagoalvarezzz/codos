"""Mini contador: lo que se lleva de bloque a la vista cuando la ventana no lo está."""

from collections.abc import Callable
from itertools import groupby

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
from .enganche import CURVA, HOLGURA, Enganche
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

    @staticmethod
    def _zona(punto: QPoint) -> QRect:
        pantalla = QGuiApplication.screenAt(punto) or QGuiApplication.primaryScreen()
        return pantalla.availableGeometry()

    def _mover(self, centro: QPoint, raton: QPoint | None = None, margen: int = 0) -> None:
        """Sin salirse de la pantalla. `raton`, si lo lleva él."""
        raise NotImplementedError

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
            self._pintar_fondo(pintor, fondo, tinta)
        else:
            # Esto no se ve, pero Windows ya no deja pasar los clics a lo de debajo.
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(QColor(0, 0, 0, 1))
            self._pintar_sin_fondo(pintor, fondo, tinta)
        self._encajar(pintor)
        if self.reloj and not self.ZONA.contains(evento.rect()):
            self._pintar_cifras(pintor, fondo, tinta)
        self._pintar_figura(pintor, fondo, tinta)

    def _pintar_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        """Con un borde que lo separa de lo de debajo, sea cual sea."""
        raise NotImplementedError

    def _encajar(self, pintor: QPainter) -> None:
        """Lo que va dentro acompaña a la forma, si no es siempre la misma."""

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
        """Lo que tiene que caber en la pantalla alrededor del centro."""
        hueco = QMargins(EXTREMO, EXTREMO, EXTREMO, EXTREMO)
        if self.reloj:
            largo = ANCHO - 2 * EXTREMO
            hueco += QMargins(largo, 0, 0, 0) if self.a_la_izquierda else QMargins(0, 0, largo, 0)
        return hueco

    def _mover(self, centro: QPoint, raton: QPoint | None = None, margen: int = 0) -> None:
        zona = self._zona(raton or centro).marginsRemoved(self._hueco() + margen)
        x = min(max(centro.x(), zona.left()), zona.right())
        y = min(max(centro.y(), zona.top()), zona.bottom())
        self.move(QPoint(x, y) - CENTRO)

    def _forma(self) -> QRectF:
        if not self.reloj:
            return QRectF(CENTRO.x() - PUNTO, CENTRO.y() - PUNTO, 2 * PUNTO, 2 * PUNTO)
        return QRectF(0 if self.a_la_izquierda else CENTRO.x() - EXTREMO, 0, ANCHO, 2 * EXTREMO)

    def _pintar_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        pintor.setPen(QPen(QColor(tinta), 2))
        pintor.setBrush(QColor(fondo))
        pintor.drawRoundedRect(self._forma().adjusted(1, 1, -1, -1), EXTREMO - 1, EXTREMO - 1)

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
REDONDEO = 22
GOMA_MS = 16
REDONDO = 0.5523  # de los tiradores de una curva para que parezca un cuarto de círculo

Esquina = tuple[QPointF, QPointF, QPointF]  # por dónde se llega, el vértice y por dónde se sale


class MiniDibujo(Mini):
    """Un dibujo que se va formando y, si se pide, el tiempo debajo.

    Se engancha a los bordes de la pantalla: ahí se vuelve recto y se funde con ellos. Sin el
    fondo, cuatro esquinas marcan desde el principio todo lo que va a ocupar. La ventana tiene
    alrededor sitio transparente para deformarse.
    """

    CENTRO = QPoint(HOLGURA + MARCO // 2, HOLGURA + MARCO // 2)
    ZONA = QRect(HOLGURA + AIRE - 4, HOLGURA + AIRE - 4, LADO + 8, LADO + 8)
    desde_lo_hecho = True

    def __init__(
        self,
        menu: QMenu,
        sacar: Callable[[], int],
        relleno: bool = True,
        reloj: bool = False,
    ) -> None:
        self._alto = MARCO + CIFRAS * reloj
        medida = QSize(MARCO + 2 * HOLGURA, self._alto + 2 * HOLGURA)
        super().__init__(menu, Dibujo(sacar), medida, relleno, reloj)
        # Sin fondo no hay nada que se pueda fundir con el borde: solo cambia la esquina.
        en_borde = -CURVA if relleno else REDONDEO
        self._enganche = Enganche(MARCO, self._alto, REDONDEO, en_borde)
        self._goma = QTimer(self)
        self._goma.setTimerType(Qt.TimerType.PreciseTimer)
        self._goma.setInterval(GOMA_MS)
        self._goma.timeout.connect(self._mover_goma)
        self._tirando = QElapsedTimer()

    # Enganche

    def _mover(self, centro: QPoint, raton: QPoint | None = None, margen: int = 0) -> None:
        esquina = centro - self.CENTRO + QPoint(HOLGURA, HOLGURA)
        bordes = self._bordes(raton or centro)
        antes = self._enganche.caja
        sitio = self._enganche.llevar(*esquina.toTuple(), bordes, de_golpe=raton is None)
        self.move(QPoint(*sitio) - QPoint(HOLGURA, HOLGURA))
        if raton is not None:
            self._estirar()
        if self._enganche.caja != antes:
            self.repaint()  # a la vez que se mueve la ventana, para que no dé un salto

    def _bordes(self, punto: QPoint) -> tuple[int, int, int, int]:
        zona = self._zona(punto)
        return zona.x(), zona.y(), zona.x() + zona.width(), zona.y() + zona.height()

    def _mover_figura(self) -> None:
        super()._mover_figura()
        # Otra resolución u otra barra de tareas: enganchado a donde ya no hay borde quedaría raro.
        sitio = None
        if self._agarre is None:
            sitio = self._enganche.recolocar(self._bordes(self.centro))
        if sitio:
            self.move(QPoint(*sitio) - QPoint(HOLGURA, HOLGURA))
        if sitio or self._enganche.estirado:
            self.update()  # estirado, lo de dentro no está en su zona de siempre

    def _estirar(self) -> None:
        if not self._goma.isActive():
            self._tirando.start()
            self._goma.start()

    def _mover_goma(self) -> None:
        if not self._enganche.avanzar(min(self._tirando.restart() / 1000, 0.05)):
            self._goma.stop()
        self.update()

    def mouseReleaseEvent(self, evento) -> None:
        super().mouseReleaseEvent(evento)
        if self._agarre is None and self.isVisible():
            self._enganche.soltar()
            self._estirar()

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._goma.stop()

    # Dibujo

    def _forma(self) -> QRectF:
        izquierda, arriba, derecha, abajo = self._enganche.caja
        caja = QRectF(izquierda, arriba, derecha - izquierda, abajo - arriba)
        return caja.translated(HOLGURA, HOLGURA)

    def _encajar(self, pintor: QPainter) -> None:
        forma = self._forma()
        pintor.translate(forma.center())
        pintor.scale(
            1 + (forma.width() / MARCO - 1) * 0.6, 1 + (forma.height() / self._alto - 1) * 0.6
        )
        pintor.translate(-MARCO / 2, -self._alto / 2)

    @staticmethod
    def _esquinas(caja: QRectF, radios: list[float], en_x: list[float], en_y: list[float]):
        """Las cuatro, en el sentido del reloj desde arriba a la izquierda."""
        esquinas: list[Esquina] = []
        limite = min(caja.width(), caja.height()) / 2
        for i, radio in enumerate(radios):
            derecha, abajo = i in (1, 2), i in (2, 3)
            vertice = QPointF(
                caja.right() if derecha else caja.left(), caja.bottom() if abajo else caja.top()
            )
            largo = min(abs(radio), limite)
            dx, dy = (-largo if derecha else largo), (-largo if abajo else largo)
            if radio < 0:  # se abre hacia fuera por el borde que toca
                if en_x[derecha] > en_y[abajo]:
                    dy = -dy
                else:
                    dx = -dx
            por_x, por_y = vertice + QPointF(dx, 0), vertice + QPointF(0, dy)
            esquinas.append((por_x, vertice, por_y) if i % 2 else (por_y, vertice, por_x))
        return esquinas

    @staticmethod
    def _doblar(camino: QPainterPath, esquina: Esquina) -> None:
        llega, vertice, sale = esquina
        camino.cubicTo(llega + (vertice - llega) * REDONDO, sale + (vertice - sale) * REDONDO, sale)

    def _pintar_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        en_x, en_y = self._enganche.x.pegado, self._enganche.y.pegado
        # Con la pantalla al 125 o al 150 % los bordes no caen en un píxel justo.
        sobra = 0 if self.devicePixelRatioF().is_integer() else 1
        izquierda, derecha = (1 - pegado * (1 + sobra) for pegado in en_x)
        arriba, abajo = (1 - pegado * (1 + sobra) for pegado in en_y)
        caja = self._forma().adjusted(izquierda, arriba, -derecha, -abajo)
        esquinas = self._esquinas(caja, self._enganche.radios, en_x, en_y)
        entero = QPainterPath(esquinas[0][0])
        for esquina in esquinas:
            entero.lineTo(esquina[0])
            self._doblar(entero, esquina)
        entero.closeSubpath()
        pintor.fillPath(entero, QColor(fondo))
        lapiz = QPen(QColor(tinta), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        if not any((*en_x, *en_y)):
            pintor.strokePath(entero, lapiz)
            return
        # Lo que toca el borde pierde la línea. El resto, seguido, para que no se noten las uniones.
        lados = en_y[0], en_x[1], en_y[1], en_x[0]
        trozos = []
        for i, lado in enumerate(lados):
            trozos += [(1 - min(lados[i - 1], lado), i, True), (1 - lado, i, False)]
        primero = min(range(8), key=lambda i: trozos[i][0])
        for visible, seguidos in groupby(trozos[primero:] + trozos[:primero], key=lambda t: t[0]):
            linea = None
            for _, i, es_esquina in seguidos:
                llega, _, sale = esquinas[i]
                linea = linea or QPainterPath(llega if es_esquina else sale)
                if es_esquina:
                    self._doblar(linea, esquinas[i])
                else:
                    linea.lineTo(esquinas[(i + 1) % 4][0])
            pintor.setOpacity(visible)
            pintor.strokePath(linea, lapiz)
        pintor.setOpacity(1)

    def _pintar_sin_fondo(self, pintor: QPainter, fondo: str, tinta: str) -> None:
        forma = self._forma()
        pintor.drawRect(forma)
        caja = forma.adjusted(3.5, 3.5, -3.5, -3.5)
        for i, radio in enumerate(self._enganche.radios):
            curva = max(radio - 5.5, 0)
            pintor.save()
            pintor.translate(
                caja.right() if i in (1, 2) else caja.left(),
                caja.bottom() if i in (2, 3) else caja.top(),
            )
            pintor.scale(-1 if i in (1, 2) else 1, -1 if i in (2, 3) else 1)
            esquina = QPainterPath(QPointF(0, 24.5))
            esquina.lineTo(0, curva)
            esquina.quadTo(0, 0, curva, 0)
            esquina.lineTo(24.5, 0)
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
        self.figura.pintar(pintor, QPointF(MARCO / 2, MARCO / 2), LADO / HOJA, fondo, tinta)
