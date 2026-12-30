"""El dibujo del mini contador: se va formando con el bloque, sin que se sepa antes qué será."""

from bisect import bisect_left, bisect_right
from collections.abc import Callable
from itertools import accumulate, pairwise
from math import dist, pi, sin, tau

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPainterPathStroker, QPolygonF, QTransform

from .dibujos import DIBUJOS, trazar

HOJA = 100.0  # lo que miden los dibujos por dentro
GRUESO = 4.6
CONTORNO = 2.6  # lo separa de lo que haya debajo
LAPIZ = 4.0  # radio de la punta mientras dibuja
LATIDO_S = 2.4

# En el tiempo extra el lápiz repasa el dibujo sin parar y deja detrás una estela que se apaga.
REPASO_S = 14
ESTELA = 0.55  # del dibujo entero
TRAMOS = 12
APAGADO = 0.58

Linea = list[tuple[float, float]]


class Dibujo:
    """`parte` es cuánto se ve, de 0 a 1. Solo se elige al empezar cada bloque."""

    def __init__(self, sacar: Callable[[], int]) -> None:
        self.parte = 0.0
        self.sin_fin = False
        self._sacar = sacar
        self._bloque = 0
        self._reloj = self._repaso = self._lapiz = 0.0
        self._lineas: list[tuple[Linea, list[float]]] = []
        self._total = 0.0
        # Lo último que se ha visto: `parte`, su contorno, su trazo y la punta. Solo cambia una vez
        # por segundo, y rellenar una forma ya calculada cuesta mucho menos que trazarla.
        self._visto: tuple[float, QPainterPath, QPainterPath, QPointF] | None = None

    def poner(self, parte: float, sin_fin: bool, bloque: int) -> None:
        self.parte, self.sin_fin = parte, sin_fin
        if bloque != self._bloque:
            self._bloque = bloque
            if bloque:
                self._elegir(DIBUJOS[self._sacar()])

    def _elegir(self, dibujo: str) -> None:
        self._lineas, self._total = [], 0.0
        self._visto = None
        # Qt convierte las curvas en rectas de un píxel: a cuatro veces su tamaño no se nota.
        for poligono in trazar(dibujo).toSubpathPolygons(QTransform.fromScale(4, 4)):
            linea = [(p.x() / 4 - HOJA / 2, p.y() / 4 - HOJA / 2) for p in poligono]
            pasos = (dist(a, b) for a, b in pairwise(linea))
            largos = list(accumulate(pasos, initial=self._total))
            self._lineas.append((linea, largos))
            self._total = largos[-1]

    @property
    def en_marcha(self) -> bool:
        """Si se mueve lo bastante como para pintarlo más a menudo."""
        return self.sin_fin or self._repaso > 0

    def avanzar(self, segundos: float) -> None:
        self._reloj = (self._reloj + segundos) % LATIDO_S
        if self.sin_fin:
            self._repaso += (1 - self._repaso) * min(segundos * 1.2, 1)
            self._lapiz = (self._lapiz + segundos / REPASO_S) % 1
        elif self._repaso:
            self._repaso *= 1 - min(segundos * 6, 1)
            if self._repaso < 0.01:
                self._repaso = self._lapiz = 0.0

    def _trozo(self, desde: float, hasta: float) -> QPainterPath:
        """Lo que se dibuja entre esos dos largos, medidos desde el principio del dibujo."""
        trozo = QPainterPath()
        for linea, largos in self._lineas:
            if largos[0] < hasta and largos[-1] > desde:
                i, j = bisect_right(largos, desde), bisect_left(largos, hasta)
                principio = [] if i == 0 else [self._en(linea, largos, desde)]
                final = [] if j == len(largos) else [self._en(linea, largos, hasta)]
                puntos = principio + linea[i:j] + final
                trozo.addPolygon(QPolygonF([QPointF(x, y) for x, y in puntos]))
        return trozo

    @staticmethod
    def _en(linea: Linea, largos: list[float], largo: float) -> tuple[float, float]:
        i = min(max(bisect_right(largos, largo), 1), len(largos) - 1)
        (ax, ay), (bx, by) = linea[i - 1], linea[i]
        k = (largo - largos[i - 1]) / ((largos[i] - largos[i - 1]) or 1)
        return ax + (bx - ax) * k, ay + (by - ay) * k

    def _hecho(self) -> tuple[QPainterPath, QPainterPath, QPointF]:
        """El contorno y el trazo de lo que se ve, y dónde está la punta."""
        if self._visto is None or self._visto[0] != self.parte:
            trozo = self._trozo(0.0, self._total * self.parte)
            vacio = trozo.isEmpty()
            punta = QPointF(*self._lineas[0][0][0]) if vacio else trozo.currentPosition()
            contorno = _trazo(trozo, GRUESO + 2 * CONTORNO)
            self._visto = self.parte, contorno, _trazo(trozo, GRUESO), punta
        return self._visto[1:]

    def alcance(self, escala: float) -> QRectF:
        """El recuadro de lo que ya está dibujado, medido desde el centro de la hoja."""
        if not self._lineas:
            return QRectF()
        contorno, _, punta = self._hecho()
        borde = QPointF(LAPIZ + CONTORNO + 1, LAPIZ + CONTORNO + 1)
        caja = contorno.boundingRect() | QRectF(punta - borde, punta + borde)
        return QTransform.fromScale(escala, escala).mapRect(caja)

    def pintar(
        self, pintor: QPainter, centro: QPointF, escala: float, fondo: str, tinta: str
    ) -> None:
        if not self._lineas:
            return
        pintor.save()
        pintor.translate(centro)
        pintor.scale(escala, escala)
        pintor.setPen(Qt.PenStyle.NoPen)
        contorno, trazo, punta = self._hecho()
        radio = LAPIZ + 0.6 * sin(self._reloj / LATIDO_S * tau - pi / 2)
        apagado = 1 - self._repaso * (1 - APAGADO)
        for forma, margen, color in (
            (contorno, CONTORNO, QColor(fondo)),
            (trazo, 0.0, _mezcla(fondo, tinta, apagado)),
        ):
            pintor.fillPath(forma, color)
            if self.parte < 1:
                pintor.setBrush(color)
                pintor.drawEllipse(punta, radio + margen, radio + margen)
        if self._repaso:
            self._pintar_estela(pintor, fondo, tinta, apagado)
        pintor.restore()

    def _pintar_estela(self, pintor: QPainter, fondo: str, tinta: str, apagado: float) -> None:
        for i in range(TRAMOS):  # de lo más apagado a la punta, que queda encima
            desde = self._lapiz - ESTELA * (1 - i / TRAMOS)
            hasta = desde + ESTELA / TRAMOS
            color = _mezcla(fondo, tinta, apagado + (1 - apagado) * (i + 1) / TRAMOS)
            for vuelta in (0, 1):  # lo que queda antes del principio está al final
                trozo = self._trozo((desde + vuelta) * self._total, (hasta + vuelta) * self._total)
                pintor.fillPath(_trazo(trozo, GRUESO), color)


def _trazo(camino: QPainterPath, ancho: float) -> QPainterPath:
    trazador = QPainterPathStroker()
    trazador.setWidth(ancho)
    trazador.setCapStyle(Qt.PenCapStyle.RoundCap)
    trazador.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    trazo = trazador.createStroke(camino)
    trazo.setFillRule(Qt.FillRule.WindingFill)  # donde se cruza consigo mismo no queda hueco
    return trazo


def _mezcla(fondo: str, tinta: str, cuanto: float) -> QColor:
    de, a = QColor(fondo), QColor(tinta)
    pares = ((de.red(), a.red()), (de.green(), a.green()), (de.blue(), a.blue()))
    return QColor(*(round(x + (y - x) * cuanto) for x, y in pares))
