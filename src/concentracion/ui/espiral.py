"""La espiral del mini contador: crece con el bloque y no se acaba nunca."""

from math import cos, exp, hypot, log, pi, sin, sqrt, tau

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient

# Cada vuelta mide VUELTA veces la anterior, así que girarla es lo mismo que alejarse de ella:
# por mucho que gire, siempre queda sitio para otra.
VUELTA = 1.85
CONTORNO = 2.6  # la separa de lo que haya debajo
FUERA = 17.0  # radio de la punta con el bloque cumplido
DENTRO = 7.0  # y al empezar
NUCLEO = 2.3
CRECE = log(VUELTA) / tau
GRUESO = 1 - 1 / sqrt(VUELTA)

VELOCIDAD = tau / 12  # una vuelta cada 12 segundos
LATIDO_S = 2.4


class Espiral:
    """Lo que se mueve: el latido de la punta y, en el tiempo extra, el avance sin fin."""

    def __init__(self) -> None:
        self.parte = 0.0
        self.sin_fin = False
        self._giro = self._velocidad = self._hondo = self._reloj = 0.0

    @property
    def en_marcha(self) -> bool:
        """Si se mueve lo bastante como para pintarla más a menudo."""
        return self.sin_fin or self._giro > 0 or self._hondo > 0

    def avanzar(self, segundos: float) -> None:
        self._reloj = (self._reloj + segundos) % LATIDO_S
        if self.sin_fin:
            self._velocidad += (VELOCIDAD - self._velocidad) * min(segundos * 1.2, 1)
            self._giro = (self._giro + self._velocidad * segundos) % tau
            self._hondo += (1 - self._hondo) * min(segundos * 0.9, 1)
            return
        # Al salir del tiempo extra termina la vuelta y se queda quieta.
        self._velocidad = 0.0
        if self._giro:
            self._giro += (tau - self._giro) * min(segundos * 4, 1)
            if tau - self._giro < 0.01:
                self._giro = 0.0
        self._hondo = self._hondo * (1 - min(segundos * 6, 1)) if self._hondo > 0.01 else 0.0

    def pintar(self, pintor: QPainter, centro: QPointF, fondo: str, tinta: str) -> None:
        pintor.save()
        pintor.translate(centro)
        piezas = self._piezas()
        pintor.setPen(QPen(QColor(fondo), 2 * CONTORNO, j=Qt.PenJoinStyle.RoundJoin))
        pintor.setBrush(QColor(fondo))
        for pieza in piezas:
            pintor.drawPath(pieza)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor(tinta))
        for pieza in piezas:
            pintor.drawPath(pieza)
        if self._hondo:
            # Las vueltas se apagan al hundirse: manda la punta, y el centro no tiene fondo.
            radio = FUERA * 0.68
            hondura = QRadialGradient(QPointF(), radio)
            nada = QColor(fondo)
            nada.setAlpha(0)
            hondura.setColorAt(0.12, QColor(fondo))
            hondura.setColorAt(1, nada)
            pintor.setOpacity(pintor.opacity() * self._hondo)
            pintor.setBrush(hondura)
            pintor.drawEllipse(QPointF(), radio, radio)
        pintor.restore()

    def _piezas(self) -> list[QPainterPath]:
        """El brazo, su punta redonda y el centro."""

        def borde(vuelta: float) -> tuple[QPointF, QPointF]:
            radio = FUERA * exp(CRECE * vuelta)
            angulo = self._giro - pi / 2 + vuelta
            lado = QPointF(cos(angulo), sin(angulo))
            return lado * radio, lado * (radio * (1 - GRUESO))

        hasta = DENTRO + (FUERA - DENTRO) * self.parte
        inicio, fin = log(1 / FUERA) / CRECE, log(hasta / FUERA) / CRECE
        pasos = int((fin - inicio) * 8) + 1
        bordes = [borde(inicio + (fin - inicio) * i / pasos) for i in range(pasos + 1)]
        brazo = QPainterPath()
        brazo.addPolygon([fuera for fuera, _ in bordes] + [dentro for _, dentro in bordes[::-1]])
        brazo.closeSubpath()

        lejos, cerca = bordes[-1]
        ancho = hypot(lejos.x() - cerca.x(), lejos.y() - cerca.y()) / 2
        if not self.sin_fin:
            ancho *= 1.12 + 0.16 * sin(self._reloj / LATIDO_S * tau)
        punta, nucleo = QPainterPath(), QPainterPath()
        punta.addEllipse((lejos + cerca) / 2, ancho, ancho)
        nucleo.addEllipse(QPointF(), NUCLEO, NUCLEO)
        return [brazo, punta, nucleo]
