"""El dibujo aleatorio del mini contador: el mazo, cómo se forma y cómo se usa."""

from datetime import timedelta

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QLabel

from ayudas import m
from banco import SistemaFalso
from concentracion.dominio.motor import Estado
from concentracion.ui.dibujo import CONTORNO, HOJA, LAPIZ, Dibujo
from concentracion.ui.dibujos import DIBUJOS, sacar, trazar
from concentracion.ui.mini import AIRE, LADO, MARCO, MiniDibujo, MiniEspiral
from concentracion.ui.ventana import Ventana

FONDO, TINTA = "#000000", "#ffffff"
IZQUIERDO = Qt.MouseButton.LeftButton
MEDIA = 60  # media imagen


def pintada(dibujo):
    imagen = QImage(2 * MEDIA, 2 * MEDIA, QImage.Format.Format_ARGB32_Premultiplied)
    imagen.fill(0)
    pintor = QPainter(imagen)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    dibujo.pintar(pintor, QPointF(MEDIA, MEDIA), 1.0, FONDO, TINTA)
    pintor.end()
    return imagen


def visto(imagen):
    """Los píxeles en los que hay algo."""
    lado = range(2 * MEDIA)
    return {(x, y) for x in lado for y in lado if imagen.pixelColor(x, y).alpha() > 60}


def nuevo(cual=0, parte=0.0, sin_fin=False):
    dibujo = Dibujo(lambda: cual)
    dibujo.poner(parte, sin_fin, 1)
    return dibujo


# Los dibujos


@pytest.mark.parametrize("cual", range(len(DIBUJOS)))
def test_cada_dibujo_llena_la_hoja_sin_salirse(cual):
    caja = trazar(DIBUJOS[cual]).controlPointRect() & trazar(DIBUJOS[cual]).boundingRect()
    assert caja.left() >= 3 and caja.top() >= 3
    assert caja.right() <= HOJA - 1 and caja.bottom() <= HOJA - 2
    assert max(caja.width(), caja.height()) >= 70


def test_no_se_repite_ninguno_hasta_que_han_salido_todos():
    assert len(set(DIBUJOS)) == len(DIBUJOS)
    mazo, salidos = "", []
    for _ in range(3 * len(DIBUJOS)):
        cual, mazo = sacar(mazo)  # lo único que se guarda entre un día y otro
        salidos.append(cual)
    for i in range(0, len(salidos), len(DIBUJOS)):
        assert sorted(salidos[i : i + len(DIBUJOS)]) == list(range(len(DIBUJOS)))
    assert all(a != b for a, b in zip(salidos, salidos[1:], strict=False))


def test_un_mazo_de_una_version_con_mas_dibujos_no_falla():
    assert sacar(f"3,{len(DIBUJOS)},5")[0] == 5


# Cómo se forma


def test_empieza_en_un_punto_y_no_adelanta_nada(qapp):
    for cual in range(0, len(DIBUJOS), 6):
        xs, ys = zip(*visto(pintada(nuevo(cual))), strict=True)
        assert max(max(xs) - min(xs), max(ys) - min(ys)) < 2 * (LAPIZ + CONTORNO + 1)
        antes = set()
        for parte in (0, 0.2, 0.4, 0.6, 0.8, 1):
            dibujo = nuevo(cual, parte)
            ahora = visto(pintada(dibujo))
            # Lo ya dibujado sigue ahí, salvo el lápiz, que es más gordo que el trazo.
            assert len(antes - ahora) < 60
            assert len(ahora) > len(antes)
            antes = ahora


def test_en_el_tiempo_extra_el_lapiz_lo_repasa_sin_parar(qapp):
    dibujo = nuevo(parte=1.0, sin_fin=True)
    entero = visto(pintada(nuevo(parte=1.0)))
    vistas = []
    for _ in range(40):
        for _ in range(25):
            dibujo.avanzar(0.04)
        vistas.append(pintada(dibujo))
        assert visto(vistas[-1]) == entero
    assert all(a != b for a, b in zip(vistas, vistas[1:], strict=False))
    dibujo.sin_fin = False
    for _ in range(100):
        dibujo.avanzar(0.04)
    assert not dibujo.en_marcha
    assert pintada(dibujo) == pintada(nuevo(parte=1.0))


# En la aplicación


@pytest.fixture
def con_dibujo(banco):
    banco.ventana.hay_bandeja = True
    return banco


def figura(mini):
    """Un punto de la hoja del dibujo."""
    return mini.CENTRO


def tiempo(mini):
    return QPoint(mini.CENTRO.x(), AIRE + LADO + 14)


def test_en_ajustes_solo_se_elige_entre_espiral_y_dibujo(banco, qtbot):
    v = banco.ventana
    v.abrir_ajustes()
    v.ajustes.mas.click()
    dichos = []
    for clase in (MiniDibujo, MiniEspiral, MiniDibujo, MiniEspiral):  # de fábrica, el dibujo
        assert isinstance(v.mini, clase)
        dichos.append(v.ajustes.valores["mini"].text())
        assert v.ajustes.otra_figura.isVisible() and v.ajustes.otra_figura.text() == "Cambiar"
        v.ajustes.otra_figura.click()
    assert dichos == ["Dibujo aleatorio", "Espiral"] * 2
    v.ajustes.otra_figura.click()
    banco.soltar()
    otra = Ventana(banco.control, sistema=SistemaFalso())
    qtbot.addWidget(otra)
    assert isinstance(otra.mini, MiniEspiral)  # lo elegido se conserva


def test_se_forma_con_el_bloque_y_en_el_siguiente_sale_otro(con_dibujo):
    banco, v = con_dibujo, con_dibujo.ventana
    dibujo = v.mini.figura
    banco.empezar()
    v.close()
    assert dibujo.parte == 0
    primero = dibujo._lineas
    banco.pasar(m(5))
    assert dibujo.parte == pytest.approx(0.2) and not dibujo.sin_fin
    banco.pasar(m(20))
    assert dibujo.parte == 1 and dibujo.sin_fin
    v.marcha.hacer_principal()
    banco.pasar(m(2.5))
    assert dibujo.parte == pytest.approx(0.5) and dibujo._lineas is primero
    banco.pasar(m(2.5))
    assert banco.control.motor.estado is Estado.ENTRE_BLOQUES and dibujo._lineas is primero
    v.marcha.hacer_principal()
    assert dibujo.parte == 0 and dibujo._lineas != primero
    segundo = dibujo._lineas
    banco.terminar_y_guardar()
    banco.empezar()
    assert dibujo._lineas not in (primero, segundo)


def test_descansar_a_mitad_de_bloque_no_destapa_el_dibujo(con_dibujo):
    banco, dibujo = con_dibujo, con_dibujo.ventana.mini.figura
    banco.empezar()
    banco.pasar(m(25))
    banco.ventana.marcha.hacer_principal()
    banco.ventana.marcha.hacer_principal()  # vuelve ya: guarda el descanso entero
    banco.pasar(m(10))
    a_medias = dibujo._lineas
    assert dibujo.parte == pytest.approx(0.4)
    banco.control.accion("descansar")
    vistas = []
    while banco.control.motor.estado is Estado.DESCANSO:
        banco.pasar(timedelta(seconds=20))
        vistas.append(dibujo.parte)
    assert max(vistas) < 0.4 and vistas == sorted(vistas, reverse=True)
    banco.ventana.marcha.hacer_principal()
    assert dibujo.parte == pytest.approx(0.4) and dibujo._lineas is a_medias


@pytest.mark.parametrize("sitio", [(0, 0), (800, 0), (400, 400), (0, 800), (800, 800)])
def test_al_pulsarlo_cambia_entre_solo_el_dibujo_y_con_tiempo(con_dibujo, qtbot, sitio):
    banco, v = con_dibujo, con_dibujo.ventana
    pantalla = QApplication.primaryScreen().geometry()
    banco.empezar()
    v.close()
    qtbot.mousePress(v.mini, IZQUIERDO, pos=figura(v.mini))
    qtbot.mouseMove(v.mini, figura(v.mini) + QPoint(*sitio) - v.mini.centro)
    qtbot.mouseRelease(v.mini, IZQUIERDO, pos=figura(v.mini))
    banco.pasar(m(20))
    centro = v.mini.centro
    solos = []
    for plegado in (True, False, True, False):
        punto = v.mini.figura._hecho()[2] if v.mini.plegado else QPointF()
        dentro = v.mini.CENTRO + (punto * (LADO / HOJA)).toPoint()
        qtbot.mouseClick(v.mini, IZQUIERDO, pos=dentro)
        assert v.mini.plegado is plegado and not v.isVisible()
        qtbot.waitUntil(lambda a=float(not plegado): v.mini._abierto == a)
        assert v.mini.centro == centro
        assert pantalla.contains(v.mini.geometry())
        solos.append(v.mini.grab().toImage().pixelColor(3, v.mini.height() // 2).alpha() == 0)
    assert solos == [True, False, True, False]
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=tiempo(v.mini))
    assert v.isVisible() and not v.mini.isVisible()


def test_sin_fondo_se_ve_desde_el_principio_lo_que_va_a_ocupar(con_dibujo, qtbot):
    banco, v = con_dibujo, con_dibujo.ventana
    banco.empezar()
    v.close()
    v.mini.plegar(True)
    qtbot.waitUntil(lambda: v.mini._abierto == 0)
    marcos = []
    for _ in range(3):
        imagen = v.mini.grab().toImage()
        ancho, alto = range(imagen.width()), range(imagen.height())
        claros = [(x, y) for x in ancho for y in alto if imagen.pixelColor(x, y).alpha() > 60]
        xs, ys = zip(*claros, strict=True)
        marcos.append((min(xs), min(ys), max(xs), max(ys)))
        assert imagen.pixelColor(3, MARCO // 2).alpha() < 5  # solo las esquinas, no una línea
        banco.pasar(m(12))
    assert marcos == [(0, 0, MARCO - 1, MARCO - 1)] * 3
    # Dentro del marco se puede coger por cualquier sitio, aunque no haya nada dibujado.
    centro = v.mini.centro
    qtbot.mousePress(v.mini, IZQUIERDO, pos=QPoint(8, MARCO - 8))
    qtbot.mouseMove(v.mini, QPoint(8 - 100, MARCO - 8 - 90))
    qtbot.mouseRelease(v.mini, IZQUIERDO, pos=QPoint(8, MARCO - 8))
    assert v.mini.centro == centro - QPoint(100, 90) and v.mini.plegado


def test_cada_figura_recuerda_su_sitio(con_dibujo):
    v = con_dibujo.ventana
    v.mini.colocar(QPoint(300, 200))
    v.mini.cambiado.emit()
    v.ajustes.otra_figura.click()
    v.mini.colocar(QPoint(500, 600))
    v.mini.cambiado.emit()
    for centro in (QPoint(300, 200), QPoint(500, 600)):
        v.ajustes.otra_figura.click()
        assert v.mini.centro == centro


def test_no_se_dice_en_ningun_sitio_que_dibujo_es(con_dibujo):
    banco, v = con_dibujo, con_dibujo.ventana
    banco.empezar()
    v.close()
    banco.pasar(m(25))
    v.mini.plegar(True)
    assert v.mini.toolTip() == v.mini.accessibleName() == "Tiempo extra, 00:00"
    textos = {e.text() for e in v.ajustes.findChildren(QLabel)}
    assert "Dibujo aleatorio" in textos
