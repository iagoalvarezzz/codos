"""Las cuentas del enganche a los bordes, sin ventanas."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from concentracion.ui.enganche import CURVA, ENGANCHA, HOLGURA, SUELTA, Eje, Enganche

ANCHO, ALTO, REDONDEO = 140, 164, 22
PANTALLA = (0, 0, 1000, 700)
OTRA = (1000, -200, 2500, 900)


def nuevo(x=400, y=300):
    enganche = Enganche(ANCHO, ALTO, REDONDEO, -CURVA)
    enganche.llevar(x, y, PANTALLA, de_golpe=True)
    return enganche


def asentar(enganche):
    for pasos in range(400):
        if not enganche.avanzar(0.016):
            return pasos * 0.016
    pytest.fail("No para de moverse")


def test_se_engancha_cerca_y_se_suelta_mas_lejos():
    eje = Eje(100)
    assert eje.llevar(ENGANCHA, 0, 1000) == ENGANCHA and eje.pared == 0
    assert eje.llevar(ENGANCHA - 1, 0, 1000) == 0 and eje.pared == -1
    assert eje.llevar(SUELTA, 0, 1000) == 0  # todavía aguanta
    assert eje.llevar(SUELTA + 1, 0, 1000) == SUELTA + 1 and eje.pared == 0
    assert eje.llevar(900 - ENGANCHA + 1, 0, 1000) == 900 and eje.pared == 1
    assert eje.llevar(5000, 0, 1000) == 900
    assert eje.llevar(5, 0, 1000) == 0 and eje.pared == -1  # de un lado al otro de un salto


@pytest.mark.parametrize(
    ("x", "y", "radios"),
    [
        (400, 300, [22, 22, 22, 22]),
        (0, 300, [-20, 22, 22, -20]),
        (400, 690, [22, 22, -20, -20]),
        (0, 0, [0, -20, 22, -20]),
        (990, 0, [-20, 0, -20, 22]),
        (990, 690, [22, -20, 0, -20]),
        (0, 690, [-20, 22, -20, 0]),
    ],
)
def test_lo_que_toca_la_pantalla_se_vuelve_recto_y_se_abre_hacia_el_borde(x, y, radios):
    enganche = nuevo()
    enganche.llevar(x, y, PANTALLA)
    assert asentar(enganche) < 1.2
    assert enganche.radios == radios and enganche.caja == (0, 0, ANCHO, ALTO)
    assert nuevo(x, y).radios == radios  # al abrir la aplicación, sin animación


def test_al_engancharse_y_al_soltarse_no_da_ningun_salto():
    enganche = nuevo(ENGANCHA, 300)
    asentar(enganche)
    for x in (ENGANCHA - 1, SUELTA + 1):
        asentar(enganche)
        antes = [enganche.x._sitio + enganche.caja[i] for i in (0, 2)]
        sitio, _ = enganche.llevar(x, 300, PANTALLA)
        assert [sitio + enganche.caja[i] for i in (0, 2)] == pytest.approx(antes)


def test_en_otra_pantalla_aparece_de_golpe():
    enganche = nuevo(990, 300)
    assert enganche.llevar(1500, 300, OTRA) == (1500, 300)
    assert enganche.caja == (0, 0, ANCHO, ALTO) and enganche.radios == [REDONDEO] * 4
    assert enganche.llevar(1005, 300, OTRA)[0] == 1000


def test_si_cambia_la_pantalla_sigue_en_su_borde():
    enganche = nuevo(990, 300)
    assert enganche.recolocar(PANTALLA) is None
    assert enganche.recolocar((0, 0, 1500, 660)) == (1500 - ANCHO, 300)
    assert enganche.recolocar((0, 0, 1500, 460)) == (1500 - ANCHO, 460 - ALTO)
    assert enganche.radios == [22, -20, 0, -20]


@given(
    st.lists(
        st.tuples(st.integers(-300, 1300), st.integers(-300, 1000), st.integers(0, 12)),
        min_size=1,
        max_size=25,
    )
)
def test_se_mueva_como_se_mueva_no_se_sale_ni_se_corta(recorrido):
    enganche = nuevo()
    for x, y, pasos in recorrido:
        sitio = enganche.llevar(x, y, PANTALLA)
        for _ in range(pasos):
            enganche.avanzar(0.016)
            izquierda, arriba, derecha, abajo = enganche.caja
            assert sitio[0] + izquierda >= 0 and sitio[1] + arriba >= 0
            assert sitio[0] + derecha <= 1000 and sitio[1] + abajo <= 700
            assert min(izquierda, arriba) >= -HOLGURA
            assert derecha - ANCHO <= HOLGURA and abajo - ALTO <= HOLGURA
            assert derecha - izquierda > ANCHO / 2 and abajo - arriba > ALTO / 2
    enganche.soltar()
    asentar(enganche)
    assert enganche.caja == (0, 0, ANCHO, ALTO)
