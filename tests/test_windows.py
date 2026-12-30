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

from concentracion.sistema import avisar_a_la_abierta, windows
from concentracion.sistema.windows import SistemaWindows, kernel32, user32
from concentracion.ui.dibujo import HOJA
from concentracion.ui.mini import AIRE, LADO, MARCO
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


def test_el_mini_sale_detras_de_otro_programa(banco, sistema, qtbot, otro_programa):
    banco.control.mini_dibujo = False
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


def test_el_punto_se_queda_quieto_con_el_raton_de_verdad(banco, sistema, qtbot, otro_programa):
    banco.control.mini_dibujo = False
    v = Ventana(banco.control, sistema=sistema, edge=banco.edge)
    qtbot.addWidget(v, before_close_func=lambda _: banco.soltar())
    banco.ventana.hide()
    v.show()
    v.empezar("Física", "")
    otro_programa(0, 0, 700, 700)
    v.hide()
    qtbot.waitUntil(v.mini.isVisible)
    mini = v.mini

    def punto():
        zona = wintypes.RECT()
        user32.GetWindowRect(int(mini.winId()), ctypes.byref(zona))
        return (zona.left + zona.right) // 2, (zona.top + zona.bottom) // 2

    # Visible para Qt todavía no es pintado: hasta entonces el clic lo atraviesa.
    qtbot.waitUntil(lambda: es_de(mini, *punto()))
    clic(qtbot, *punto())
    qtbot.waitUntil(lambda: mini.plegado and mini._abierto == 0)
    # Hasta el borde izquierdo, donde solo cabe hacia la derecha.
    x, y = punto()
    user32.SetCursorPos(x, y)
    boton(qtbot, RATON_BAJA)
    for paso in range(1, 11):
        user32.SetCursorPos(x - x * paso // 10, y + (300 - y) * paso // 10)
        qtbot.wait(20)
    boton(qtbot, RATON_SUBE)
    x, y = sitio = punto()
    assert x < 60 and abs(y - 300) < 5 and mini.plegado

    for plegado in (False, True, False, True):
        clic(qtbot, x, y)
        qtbot.waitUntil(lambda a=float(not plegado): mini._abierto == a)
        assert mini.plegado is plegado and punto() == sitio
        # Al empezar la espiral no llega ahí, pero se tiene que poder pulsar.
        assert es_de(mini, x, y) and es_de(mini, x + 12, y)
        # Plegado, lo de alrededor es del programa de debajo.
        assert es_de(mini, x + 60, y) is not plegado
    clic(qtbot, x, y)
    qtbot.waitUntil(lambda: mini._abierto == 1)
    for destino, encima in ((x + 80, False), (x, True), (600, False), (x, True)):
        user32.SetCursorPos(destino, y)
        qtbot.wait(100)  # si vuelve antes de que Windows lo vea, no se ha movido
        qtbot.waitUntil(lambda e=encima: mini._encima is e)
    assert not v.isVisible()


def test_el_dibujo_se_pulsa_con_el_raton_de_verdad(banco, sistema, qtbot, otro_programa):
    v = Ventana(banco.control, sistema=sistema, edge=banco.edge)
    qtbot.addWidget(v, before_close_func=lambda _: banco.soltar())
    banco.ventana.hide()
    v.show()
    v.empezar("Física", "")
    otro_programa(0, 0, 700, 700)
    v.hide()
    qtbot.waitUntil(v.mini.isVisible)
    mini = v.mini

    def esquina():
        zona = wintypes.RECT()
        user32.GetWindowRect(int(mini.winId()), ctypes.byref(zona))
        return zona.left, zona.top

    # Acaba de empezar: solo está la punta del lápiz.
    lapiz = mini.CENTRO + (mini.figura._hecho()[2] * (LADO / HOJA)).toPoint()
    izquierda, arriba = sitio = esquina()
    x, y = izquierda + lapiz.x(), arriba + lapiz.y()
    pie = izquierda + mini.CENTRO.x(), arriba + mini.height() - 8
    qtbot.waitUntil(lambda: es_de(mini, x, y))
    for plegado in (True, False, True, False):
        clic(qtbot, x, y)
        qtbot.waitUntil(lambda a=float(not plegado): mini._abierto == a)
        qtbot.wait(50)
        assert mini.plegado is plegado and esquina() == sitio
        # Dentro del marco se puede coger por cualquier sitio.
        assert es_de(mini, x, y) and es_de(mini, izquierda + 8, arriba + MARCO // 2)
        assert es_de(mini, *pie) is not plegado  # plegado, es del programa de debajo
    assert not v.isVisible()
    clic(qtbot, izquierda + mini.CENTRO.x(), arriba + AIRE + LADO + 14)  # en el tiempo
    qtbot.waitUntil(lambda: v.isVisible() and not mini.isVisible())
