"""La espiral del mini contador, medida sobre lo que se pinta."""

from math import pi

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter

from concentracion.ui.espiral import CONTORNO, DENTRO, FUERA, Espiral
from concentracion.ui.mini import PUNTO

FONDO, TINTA = "#000000", "#ffffff"
LADO = 80


def pintada(espiral):
    imagen = QImage(LADO, LADO, QImage.Format.Format_ARGB32_Premultiplied)
    imagen.fill(0)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    espiral.pintar(pintor, QPointF(LADO / 2, LADO / 2), FONDO, TINTA)
    pintor.end()
    return imagen


def alcance(imagen):
    """Hasta dónde llega desde el centro lo que se ve."""
    return max(
        abs(x + 0.5 - LADO / 2 + (y + 0.5 - LADO / 2) * 1j)
        for x in range(LADO)
        for y in range(LADO)
        if imagen.pixelColor(x, y).alpha() > 60
    )


def luz(imagen):
    colores = [imagen.pixelColor(x, y) for x in range(LADO) for y in range(LADO)]
    return sum(QColor.lightness(c) * c.alpha() / 255 for c in colores)


def espiral(parte, sin_fin=False, segundos=0):
    e = Espiral()
    e.parte, e.sin_fin = parte, sin_fin
    for _ in range(int(segundos * 25)):
        e.avanzar(0.04)
    return e


def test_crece_a_la_par_que_el_tiempo_y_no_deja_un_hueco_alrededor(qapp):
    partes = [0, 0.25, 0.5, 0.75, 1]
    alcances = [alcance(pintada(espiral(p))) for p in partes]
    for parte, llega in zip(partes, alcances, strict=True):
        assert llega == pytest.approx(DENTRO + (FUERA - DENTRO) * parte + CONTORNO, abs=1)
    assert luz(pintada(espiral(0))) > 0  # nunca empieza vacía


def test_en_el_tiempo_extra_sigue_sin_crecer_ni_parar(qapp):
    e = espiral(1, sin_fin=True, segundos=10)
    vistas = []
    for _ in range(60):
        for _ in range(25):
            e.avanzar(0.04)
        imagen = pintada(e)
        assert alcance(imagen) <= PUNTO + 0.5
        vistas.append(imagen)
    assert all(a != b for a, b in zip(vistas, vistas[1:], strict=False))
    # Una vuelta cada 12 segundos, y cada una igual que la anterior.
    assert abs(luz(vistas[0]) - luz(vistas[12])) < 0.01 * luz(vistas[0])


def test_la_punta_avanza_hacia_donde_crece(qapp):
    """Al revés parecería girar sin más, en vez de seguir formándose."""

    def punta(e):
        """Dónde queda la punta ya girada: el punto con luz más alejado del centro."""
        imagen = pintada(e)
        claros = [
            (x - LADO / 2, y - LADO / 2)
            for x in range(LADO)
            for y in range(LADO)
            if imagen.pixelColor(x, y).lightness() > 200
        ]
        return max(claros, key=lambda p: p[0] ** 2 + p[1] ** 2)

    creciendo = [punta(espiral(p)) for p in (0.9, 1)]
    e = espiral(1, sin_fin=True, segundos=5)
    girando = [punta(e)]
    for _ in range(25):
        e.avanzar(0.04)
    girando.append(punta(e))

    def sentido(antes, despues):
        return antes[0] * despues[1] - antes[1] * despues[0]

    assert sentido(*creciendo) > 0 and sentido(*girando) > 0


def test_al_acabar_el_tiempo_extra_termina_la_vuelta_y_para(qapp):
    e = espiral(1, sin_fin=True, segundos=7)
    assert e.en_marcha and 0.5 < e._giro < 2 * pi - 0.5
    e.sin_fin = False
    for _ in range(100):
        antes = e._giro
        e.avanzar(0.04)
        assert e._giro >= antes or e._giro == 0  # sin volver atrás
    assert not e.en_marcha
    assert e._giro == e._hondo == 0
