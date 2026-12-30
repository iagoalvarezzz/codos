"""El dibujo aleatorio del mini contador: el mazo, cómo se forma y cómo se usa."""

from datetime import timedelta

import pytest
from PySide6.QtCore import QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QLabel

from ayudas import m
from banco import SistemaFalso
from concentracion.dominio.motor import Estado
from concentracion.ui.dibujo import CONTORNO, HOJA, LAPIZ, Dibujo
from concentracion.ui.dibujos import DIBUJOS, sacar, trazar
from concentracion.ui.estilo import AMARILLO, cargar_fuentes
from concentracion.ui.mini import AIRE, CIFRAS, LADO, MARCO, MiniDibujo, MiniEspiral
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


def test_como_es_solo_se_elige_en_los_ajustes(banco, qtbot):
    v, ajustes = banco.ventana, banco.ventana.ajustes
    v.abrir_ajustes()
    ajustes.mas.click()

    def se_ofrece():
        return {
            clave: (ajustes.valores[clave].text(), pieza.text())
            for clave, pieza in ajustes.del_mini.items()
            if pieza.isVisible()
        }

    dibujo, fondo, reloj = ajustes.del_mini.values()
    de_fabrica = {
        "mini_dibujo": ("Dibujo aleatorio", "Cambiar"),
        "mini_relleno": ("Relleno", "Cambiar"),
        "mini_reloj": ("No", "Mostrar"),
    }
    assert se_ofrece() == de_fabrica
    assert isinstance(v.mini, MiniDibujo) and v.mini.relleno and not v.mini.reloj
    reloj.click()
    assert se_ofrece() == de_fabrica | {"mini_reloj": ("Sí", "Ocultar")}
    assert v.mini.relleno and v.mini.reloj
    fondo.click()
    assert se_ofrece()["mini_relleno"] == ("Cuatro esquinas", "Cambiar")
    assert not v.mini.relleno and v.mini.reloj
    # La espiral no lleva esquinas: solo se elige si va con el tiempo.
    dibujo.click()
    assert se_ofrece() == {
        "mini_dibujo": ("Espiral", "Cambiar"),
        "mini_reloj": ("Sí", "Ocultar"),
    }
    assert isinstance(v.mini, MiniEspiral) and v.mini.reloj
    # Lo elegido se conserva, también lo que no se ve con la espiral.
    dibujo.click()
    banco.soltar()
    otra = Ventana(banco.control, sistema=SistemaFalso())
    qtbot.addWidget(otra)
    assert isinstance(otra.mini, MiniDibujo) and not otra.mini.relleno and otra.mini.reloj


def poner(v, relleno, reloj):
    if v.mini.relleno != relleno:
        v.ajustes.del_mini["mini_relleno"].click()
    if v.mini.reloj != reloj:
        v.ajustes.del_mini["mini_reloj"].click()


def arrastrar(qtbot, mini, hasta, desde):
    """Lleva hasta ahí el centro del dibujo, cogiéndolo por `desde`."""
    qtbot.mousePress(mini, IZQUIERDO, pos=desde)
    qtbot.mouseMove(mini, desde + hasta - mini.centro)
    qtbot.mouseRelease(mini, IZQUIERDO, pos=desde)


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


@pytest.mark.parametrize("reloj", [False, True])
@pytest.mark.parametrize("relleno", [True, False])
def test_se_mueve_y_se_abre_desde_cualquier_parte(con_dibujo, qtbot, relleno, reloj):
    banco, v = con_dibujo, con_dibujo.ventana
    pantalla = QApplication.primaryScreen().geometry()
    poner(v, relleno, reloj)
    banco.empezar()
    v.close()
    mini = v.mini
    assert mini.size() == QSize(MARCO, MARCO + CIFRAS * reloj)
    alto = mini.height()
    for sitio in ((0, 0), (800, 0), (800, 800), (0, 800), (400, 400)):
        arrastrar(qtbot, mini, QPoint(*sitio), desde=QPoint(8, alto - 30))
        assert pantalla.contains(mini.geometry()) and not v.isVisible()
    assert mini.centro == QPoint(400, 400)
    for x, y in ((MARCO // 2, MARCO // 2), (8, 30), (MARCO - 8, alto - 30), (MARCO // 2, alto - 5)):
        qtbot.mouseClick(mini, IZQUIERDO, pos=QPoint(x, y))
        assert v.isVisible() and not mini.isVisible()
        v.close()
        assert mini.isVisible() and mini.centro == QPoint(400, 400)
    assert (mini.relleno, mini.reloj) == (relleno, reloj)  # pulsarlo no lo cambia


@pytest.mark.parametrize("reloj", [False, True])
def test_se_ve_desde_el_principio_lo_que_va_a_ocupar(con_dibujo, reloj):
    banco, v = con_dibujo, con_dibujo.ventana
    poner(v, True, reloj)
    banco.empezar()
    v.close()
    medida = (MARCO, MARCO + CIFRAS * reloj)
    for relleno in (True, False):
        poner(v, relleno, reloj)
        for _ in range(2):
            banco.pasar(m(3))
            imagen = v.mini.grab().toImage()
            ancho, alto = range(imagen.width()), range(imagen.height())
            claros = [(x, y) for x in ancho for y in alto if imagen.pixelColor(x, y).alpha() > 60]
            xs, ys = zip(*claros, strict=True)
            assert (min(xs), min(ys)) == (0, 0)
            assert (max(xs) + 1, max(ys) + 1) == medida
            # Sin fondo, solo las esquinas: no una línea entera.
            borde = imagen.pixelColor(3, medida[1] // 2).alpha()
            assert borde == 255 if relleno else borde < 5


@pytest.mark.parametrize("relleno", [True, False])
@pytest.mark.parametrize("tiempo", ["18:20", "1:04:30"])
def test_el_tiempo_cabe_y_no_toca_el_dibujo(qtbot, tiempo, relleno):
    cargar_fuentes()
    imagenes = []
    for texto in (tiempo, ""):
        mini = MiniDibujo(None, lambda: 0, relleno, reloj=True)
        qtbot.addWidget(mini)
        mini.poner("Bloque 1", texto, negro=True, parte=0.0, bloque=1)
        imagenes.append(mini.grab().toImage())
    con, sin = imagenes
    # Lo que ponen las cifras, sin la pastilla que llevan debajo si no hay fondo.
    cambia = [
        (x, y)
        for x in range(con.width())
        for y in range(con.height())
        if con.pixelColor(x, y) != sin.pixelColor(x, y)
        and con.pixelColor(x, y).name().upper() == AMARILLO
    ]
    xs, ys = zip(*cambia, strict=True)
    assert min(xs) >= AIRE - 1 and max(xs) <= MARCO - AIRE
    assert min(ys) >= AIRE + LADO + 2 and max(ys) <= con.height() - 8


def test_cada_figura_recuerda_su_sitio(con_dibujo):
    v = con_dibujo.ventana
    v.mini.colocar(QPoint(300, 200))
    v.mini.movido.emit()
    v.ajustes.del_mini["mini_dibujo"].click()
    v.mini.colocar(QPoint(500, 600))
    v.mini.movido.emit()
    for centro in (QPoint(300, 200), QPoint(500, 600)):
        v.ajustes.del_mini["mini_dibujo"].click()
        assert v.mini.centro == centro


def test_no_se_dice_en_ningun_sitio_que_dibujo_es(con_dibujo):
    banco, v = con_dibujo, con_dibujo.ventana
    banco.empezar()
    v.close()
    banco.pasar(m(25))
    assert v.mini.toolTip() == v.mini.accessibleName() == "Tiempo extra, 00:00"
    textos = {e.text() for e in v.ajustes.findChildren(QLabel)}
    assert "Dibujo aleatorio" in textos
