"""Llamadas reales a Windows. Solo se ejecutan allí y con ventanas de verdad:

QT_QPA_PLATFORM=windows pytest tests/test_windows.py
"""

import ctypes
import json
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import timedelta
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("Solo en Windows", allow_module_level=True)

import winreg

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from concentracion.control import MINI
from concentracion.sistema import avisar_a_la_abierta, windows
from concentracion.sistema.windows import SistemaWindows, kernel32, user32
from concentracion.ui.estilo import TINTA
from concentracion.ui.mini import MARCO, MiniDibujo
from concentracion.ui.ventana import Ventana

TECLA_ARRIBA = 0x0002
RATON_BAJA, RATON_SUBE = 0x0002, 0x0004
SWP_SHOWWINDOW = 0x0040
WM_CLOSE = 0x0010
PRUEBA = "Programa de prueba"


@pytest.fixture
def sistema(qtbot):
    if QGuiApplication.platformName() != "windows":
        pytest.skip("El modo sin pantalla de Qt no crea ventanas de Windows")
    sistema = SistemaWindows()
    yield sistema
    sistema.mantener_despierto(False)


def enviar(sistema, mensaje, parametro):
    user32.SendMessageW(sistema._receptor.ventana, mensaje, parametro, 0)


def test_aviso_de_suspension(sistema, qtbot):
    with qtbot.waitSignal(sistema.se_suspende, timeout=1000):
        enviar(sistema, windows.WM_POWERBROADCAST, windows.PBT_APMSUSPEND)
    with qtbot.assertNotEmitted(sistema.se_suspende):
        enviar(sistema, windows.WM_POWERBROADCAST, 0x0012)  # al volver


def test_segunda_apertura(sistema, qtbot):
    with qtbot.waitSignal(sistema.abrir, timeout=1000):
        assert avisar_a_la_abierta()


def test_el_instalador_pide_que_se_cierre(sistema, qtbot):
    with qtbot.waitSignal(sistema.cerrar, timeout=1000):
        enviar(sistema, windows.WM_CERRAR, 0)


def test_tiempo_sin_tocar_el_pc(sistema):
    user32.keybd_event(0x10, 0, 0, 0)
    user32.keybd_event(0x10, 0, TECLA_ARRIBA, 0)
    time.sleep(0.3)
    antes = sistema.sin_entrada()
    assert timedelta(milliseconds=200) < antes < timedelta(seconds=5)


def test_mantener_despierto(sistema):
    def pedido():
        """El estado anterior que devuelve Windows al fijar uno nuevo."""
        actual = kernel32.SetThreadExecutionState(windows.ES_CONTINUOUS)
        kernel32.SetThreadExecutionState(actual | windows.ES_CONTINUOUS)
        return bool(actual & windows.ES_SYSTEM_REQUIRED)

    assert not pedido()
    sistema.mantener_despierto(True)
    assert pedido()
    sistema.mantener_despierto(False)
    assert not pedido()


def test_arranque_con_windows(sistema):
    assert not sistema.arranca_con_windows()
    sistema.poner_arranque(True)
    assert sistema.arranca_con_windows()
    sistema.poner_arranque(False)
    assert not sistema.arranca_con_windows()


def test_conectar_edge(sistema, tmp_path, monkeypatch):
    clave = r"Software\Microsoft\Edge\NativeMessagingHosts\prueba.concentracion"
    monkeypatch.setattr(windows, "CLAVE_PUENTE", clave)
    monkeypatch.setattr(windows, "carpeta_datos", lambda: tmp_path)
    assert not sistema.hay_edge  # fuera del ejecutable no hay programa que lanzar
    assert sistema.conectar_edge() == tmp_path / "extension"
    ruta = Path(winreg.QueryValue(winreg.HKEY_CURRENT_USER, clave))
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, clave)
    assert json.loads(ruta.read_text(encoding="utf-8"))["path"] == sys.executable


@pytest.fixture
def otro_programa(qtbot, tmp_path):
    """Pone otro programa delante en un sitio. La primera vez lo abre."""
    pythonw = Path(sys.base_prefix) / "pythonw.exe"
    programa = Path(__file__).with_name("programa_de_prueba.py")
    abiertos = []

    def poner(x, y, ancho, alto):
        if not abiertos:
            orden = [pythonw, programa, tmp_path / "registro.txt", "pregunta"]
            abiertos.append(subprocess.Popen(orden))
            qtbot.waitUntil(lambda: ventana_de(PRUEBA), timeout=20_000)
        user32.SetForegroundWindow(ventana_de(PRUEBA))
        user32.SetWindowPos(ventana_de(PRUEBA), None, x, y, ancho, alto, SWP_SHOWWINDOW)

    yield poner
    for proceso in abiertos:
        proceso.kill()
        proceso.wait()


def ventana_de(titulo):
    return user32.FindWindowW(None, titulo)


def poner(control, puesto):
    """Deja el mini contador con eso puesto y lo demás quitado."""
    for clave in MINI:
        if control.del_mini(clave) != (clave in puesto):
            control.alternar_del_mini(clave)


def test_el_mini_sale_detras_de_otro_programa(banco, sistema, qtbot, otro_programa):
    poner(banco.control, ("mini_reloj",))
    v = Ventana(banco.control, sistema=sistema, edge=banco.edge)
    qtbot.addWidget(v, before_close_func=lambda _: banco.soltar())
    banco.ventana.hide()
    v.move(40, 20)
    v.show()
    v.empezar("Física", "")  # aquí el temporizador de Qt sí funciona
    v.abrir()
    qtbot.waitUntil(v.isActiveWindow)
    qtbot.wait(600)
    assert not v.mini.isVisible()

    otro_programa(0, 0, 700, 740)
    qtbot.waitUntil(v.mini.isVisible)
    assert v.isVisible() and not v.isMinimized() and not v.isActiveWindow()
    # También con un cuadro abierto en el otro programa, que deja su ventana desactivada.
    user32.PostMessageW(ventana_de(PRUEBA), WM_CLOSE, 0, 0)
    qtbot.waitUntil(lambda: ventana_de("Sin guardar"))
    qtbot.wait(600)
    assert v.mini.isVisible()
    user32.PostMessageW(ventana_de("Sin guardar"), WM_CLOSE, 0, 0)
    qtbot.waitUntil(lambda: not ventana_de("Sin guardar"))

    otro_programa(560, 0, 400, 700)
    qtbot.waitUntil(lambda: not v.mini.isVisible())
    assert not v.isActiveWindow()

    # Con el mini encima del propio reloj no se tapa a sí mismo.
    otro_programa(0, 0, 700, 740)
    qtbot.waitUntil(v.mini.isVisible)
    v.mini.colocar(v.marcha.contador.mapToGlobal(v.marcha.contador.rect().center()))
    for _ in range(10):
        qtbot.wait(100)
        assert v.mini.isVisible()

    # Un clic de verdad en el mini trae la ventana delante de la otra.
    zona = wintypes.RECT()
    user32.GetWindowRect(int(v.mini.winId()), ctypes.byref(zona))
    cifras = zona.left * 3 + zona.right if v.mini.a_la_izquierda else zona.left + zona.right * 3
    user32.SetCursorPos(cifras // 4, (zona.top + zona.bottom) // 2)
    user32.mouse_event(RATON_BAJA, 0, 0, 0, 0)
    user32.mouse_event(RATON_SUBE, 0, 0, 0, 0)
    qtbot.waitUntil(v.isActiveWindow)
    qtbot.waitUntil(lambda: not v.mini.isVisible())
    assert user32.GetForegroundWindow() == int(v.winId())


def boton(qtbot, que):
    user32.mouse_event(que, 0, 0, 0, 0)
    qtbot.wait(60)


def clic(qtbot, x, y):
    user32.SetCursorPos(x, y)
    boton(qtbot, RATON_BAJA)
    boton(qtbot, RATON_SUBE)


def es_de(ventana, x, y):
    """Si un clic ahí le llega a esa ventana."""
    encima = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(x, y)), windows.GA_ROOT)
    return QWidget.find(encima) is ventana


def asentado(mini):
    """Si ha dejado de estirarse. La espiral no se estira."""
    return not (isinstance(mini, MiniDibujo) and mini._goma.isActive())


# Qué lleva puesto y, desde el centro de la figura, qué es del contador y qué de lo de debajo.
CON_RELOJ = MARCO // 2 + 12
FORMAS = [
    (("mini_dibujo", "mini_relleno"), [(0, 0), (-60, 0), (60, 60)], [(-69, -69), (0, CON_RELOJ)]),
    (("mini_dibujo", "mini_relleno", "mini_reloj"), [(0, 0), (0, CON_RELOJ)], [(-69, -69)]),
    (("mini_dibujo",), [(0, 0), (-60, 0), (-30, 50)], [(0, CON_RELOJ)]),
    (("mini_dibujo", "mini_reloj"), [(0, 0), (-60, 0), (0, CON_RELOJ)], [(75, 0)]),
    ((), [(0, 0), (12, 0)], [(-60, 0), (60, 0)]),
    (("mini_reloj",), [(0, 0), (12, 0), (-60, 0)], [(60, 0)]),
]


@pytest.mark.parametrize(("puesto", "suyo", "de_debajo"), FORMAS)
def test_el_mini_con_el_raton_de_verdad(
    banco, sistema, qtbot, otro_programa, puesto, suyo, de_debajo
):
    poner(banco.control, puesto)
    v = Ventana(banco.control, sistema=sistema, edge=banco.edge)
    qtbot.addWidget(v, before_close_func=lambda _: banco.soltar())
    banco.ventana.hide()
    v.show()
    v.empezar("Física", "")
    otro_programa(0, 0, 700, 700)
    v.hide()
    qtbot.waitUntil(v.mini.isVisible)
    mini = v.mini

    def centro():
        zona = wintypes.RECT()
        user32.GetWindowRect(int(mini.winId()), ctypes.byref(zona))
        return zona.left + mini.CENTRO.x(), zona.top + mini.CENTRO.y()

    # Visible para Qt todavía no es pintado: hasta entonces el clic lo atraviesa.
    qtbot.waitUntil(lambda: es_de(mini, *centro()))
    x, y = centro()
    user32.SetCursorPos(x, y)
    boton(qtbot, RATON_BAJA)
    for paso in range(1, 11):
        user32.SetCursorPos(x + (400 - x) * paso // 10, y + (300 - y) * paso // 10)
        qtbot.wait(20)
    boton(qtbot, RATON_SUBE)
    qtbot.waitUntil(lambda: asentado(mini))
    x, y = centro()
    assert abs(x - 400) < 5 and abs(y - 300) < 5
    assert not v.isVisible()  # moverlo no es pulsarlo
    assert [es_de(mini, x + a, y + b) for a, b in suyo] == [True] * len(suyo)
    assert [es_de(mini, x + a, y + b) for a, b in de_debajo] == [False] * len(de_debajo)
    a, b = suyo[-1]
    clic(qtbot, x + a, y + b)
    qtbot.waitUntil(lambda: v.isVisible() and not mini.isVisible())


def test_se_engancha_a_la_esquina_con_el_raton_de_verdad(banco, sistema, qtbot, otro_programa):
    v = Ventana(banco.control, sistema=sistema, edge=banco.edge)
    qtbot.addWidget(v, before_close_func=lambda _: banco.soltar())
    banco.ventana.hide()
    v.show()
    v.empezar("Física", "")
    otro_programa(0, 0, 500, 500)
    v.hide()
    qtbot.waitUntil(v.mini.isVisible)
    mini = v.mini
    qtbot.waitUntil(lambda: es_de(mini, *mini.centro.toTuple()))
    pantalla = QGuiApplication.primaryScreen()
    zona = pantalla.availableGeometry()
    derecha, abajo = zona.x() + zona.width(), zona.y() + zona.height()

    def llevar(x, y):
        """Coge el dibujo por el centro y lo suelta con el centro en ese punto."""
        a, b = mini.centro.toTuple()
        user32.SetCursorPos(a, b)
        boton(qtbot, RATON_BAJA)
        for paso in range(1, 13):
            user32.SetCursorPos(a + (x - a) * paso // 12, b + (y - b) * paso // 12)
            qtbot.wait(15)
        boton(qtbot, RATON_SUBE)
        qtbot.waitUntil(lambda: asentado(mini))
        qtbot.wait(100)

    def color(x, y):
        return pantalla.grabWindow(0, x, y, 1, 1).toImage().pixelColor(0, 0).name()

    media = MARCO // 2
    for (x, y), (dx, dy) in (
        ((zona.x(), zona.y()), (1, 1)),
        ((derecha - 1, abajo - 1), (-1, -1)),
    ):
        llevar(x + dx * (media + 22), y + dy * (media + 22))
        assert not v.isVisible()
        # Hasta el último píxel, y se abre un poco por los dos bordes.
        for a, b in ((0, 0), (MARCO // 2, 0), (0, MARCO // 2), (MARCO + 4, 0), (0, MARCO + 4)):
            assert color(x + dx * a, y + dy * b) == TINTA.lower()
        # Lo transparente de alrededor no estorba.
        assert not es_de(mini, x + dx * (MARCO + 30), y + dy * 30)
        assert not es_de(mini, x + dx * 30, y + dy * (MARCO + 30))
    llevar(400, 300)
    assert abs(mini.centro.x() - 400) < 5 and abs(mini.centro.y() - 300) < 5
    clic(qtbot, *mini.centro.toTuple())
    qtbot.waitUntil(lambda: v.isVisible() and not mini.isVisible())
