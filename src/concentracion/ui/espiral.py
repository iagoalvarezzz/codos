"""La espiral del mini contador: crece con el bloque y no se acaba nunca."""

from functools import lru_cache
from math import cos, degrees, log, pi, sin, sqrt, tau

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QRadialGradient

# Cada vuelta mide VUELTA veces la anterior, así que girarla es lo mismo que alejarse de ella:
# por mucho que gire, siempre queda sitio para otra.
VUELTA = 1.85
CONTORNO = 2.6  # la separa de lo que haya debajo
FUERA = 26.0  # radio de la punta con el bloque cumplido
DENTRO = 16.0  # y al empezar
NUCLEO = 3.2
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

    def poner(self, parte: float, sin_fin: bool, _bloque: int) -> None:
        self.parte, self.sin_fin = parte, sin_fin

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
        pintor.rotate(degrees(self._giro))
        pintor.setPen(Qt.PenStyle.NoPen)
        for margen, color in ((CONTORNO, fondo), (0.0, tinta)):
            pintor.setBrush(QColor(color))
            for pieza in self._piezas(margen):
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

    def _piezas(self, margen: float) -> list[QPainterPath]:
        """El brazo, su punta redonda y el centro, más anchos por cada lado en `margen`."""
        hasta = DENTRO + (FUERA - DENTRO) * self.parte
        ancho = hasta * GRUESO / 2
        punta, nucleo = QPainterPath(), QPainterPath()
        donde = _lado(hasta) * (hasta - ancho)
        if not self.sin_fin:
            ancho *= 1.12 + 0.16 * sin(self._reloj / LATIDO_S * tau)
        punta.addEllipse(donde, ancho + margen, ancho + margen)
        nucleo.addEllipse(QPointF(), NUCLEO + margen, NUCLEO + margen)
        return [_brazo(hasta, margen), punta, nucleo]


def _lado(radio: float) -> QPointF:
    """Hacia dónde queda el brazo cuando va por ese radio. Completo, acaba arriba."""
    angulo = log(radio / FUERA) / CRECE - pi / 2
    return QPointF(cos(angulo), sin(angulo))


@lru_cache(maxsize=4)
def _brazo(hasta: float, margen: float) -> QPainterPath:
    pasos = int(log(hasta) / CRECE * 6) + 1
    radios = [hasta ** (i / pasos) for i in range(pasos + 1)]  # de 1 al último
    fuera = [_lado(r) * (r + margen) for r in radios]
    dentro = [_lado(r) * max(r * (1 - GRUESO) - margen, 0.0) for r in radios]
    brazo = QPainterPath()
    brazo.setFillRule(Qt.FillRule.WindingFill)  # con margen, unas vueltas pisan a otras
    brazo.addPolygon(fuera + dentro[::-1])
    brazo.closeSubpath()
    return brazo
