"""Que ninguna letra salga cortada."""

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath

from concentracion.ui.estilo import AMARILLO, cargar_fuentes, hoja, texto, titular
from concentracion.ui.mini import CENTRO, PUNTO, MiniEspiral
from concentracion.ui.piezas import Cifra, CifraEscrita

TIEMPOS = ("Libre", "5 min", "47 min", "3 h", "4 h", "4 h 47 min", "00:38", "59:59", "1:04:00")


@pytest.fixture(autouse=True)
def fuentes(qapp):
    cargar_fuentes()


def tinta(imagen, alto) -> QRect:
    """El rectángulo que ocupa lo dibujado."""
    fondo = imagen.pixelColor(imagen.width() - 1, 0)
    puntos = [
        (x, y)
        for x in range(imagen.width())
        for y in range(alto)
        if imagen.pixelColor(x, y) != fondo
    ]
    xs, ys = [x for x, _ in puntos], [y for _, y in puntos]
    return QRect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


@pytest.mark.parametrize("fuente", [titular(14), texto()])
def test_windows_no_encaja_las_letras_en_pixeles_enteros(fuente):
    assert fuente.hintingPreference() is QFont.HintingPreference.PreferNoHinting


@pytest.mark.parametrize("contenido", TIEMPOS)
@pytest.mark.parametrize(("clase", "maximo"), [(Cifra, 68), (Cifra, 120), (CifraEscrita, 108)])
def test_las_cifras_grandes_salen_enteras(qtbot, clase, maximo, contenido):
    cifra = clase(maximo=maximo)
    qtbot.addWidget(cifra)
    cifra.setStyleSheet(hoja())
    cifra.setText(contenido)
    cifra.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # sin cursor, que taparía un corte
    cifra.resize(392, cifra.height())
    cifra.show()
    escrita = clase is CifraEscrita
    dibujado = tinta(cifra.grab().toImage(), cifra.height() - 2 * escrita)  # sin el subrayado
    ancho = QFontMetricsF(titular(100, 100)).horizontalAdvance(contenido)
    px = cifra.font().pixelSize() if escrita else min(maximo, int(100 * 392 / ancho))
    trazado = QPainterPath()
    trazado.addText(0, 0, titular(px, 100), contenido)
    entero = trazado.boundingRect()
    # Un píxel contado puede estar cubierto solo en parte: nunca salen de menos.
    assert dibujado.width() >= entero.width() - 0.1
    assert dibujado.height() >= entero.height() - 0.1


@pytest.mark.parametrize("a_la_izquierda", [True, False])
@pytest.mark.parametrize("tiempo", ["18:20", "1:04:30"])
@pytest.mark.parametrize("rotulo", ["Siguiente bloque", "Tiempo extra", "Bloque 12"])
def test_el_texto_del_mini_no_toca_el_punto_ni_se_sale(qtbot, rotulo, tiempo, a_la_izquierda):
    mini = MiniEspiral(None, reloj=True)
    qtbot.addWidget(mini)
    mini.poner(rotulo, tiempo, negro=True, parte=1.0)
    mini.a_la_izquierda = a_la_izquierda
    imagen = mini.grab().toImage()
    # Entre el punto y el extremo redondo, que a esa altura entra hasta 12 píxeles.
    fin = mini.width() - 12
    entre = range(12, CENTRO.x() - PUNTO) if a_la_izquierda else range(CENTRO.x() + PUNTO, fin)
    alto = range(CENTRO.y() - 20, CENTRO.y() + 20)
    amarillo = [
        x for x in entre if any(imagen.pixelColor(x, y).name().upper() == AMARILLO for y in alto)
    ]
    assert amarillo
    assert min(amarillo) - entre.start >= 6 and entre.stop - 1 - max(amarillo) >= 6
