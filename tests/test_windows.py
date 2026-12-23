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

from concentracion.sistema import avisar_a_la_abierta, windows
from concentracion.sistema.windows import SistemaWindows, kernel32, user32
from concentracion.ui.ventana import Ventana

TECLA_ARRIBA = 0x0002
RATON_BAJA, RATON_SUBE = 0x0002, 0x0004
SWP_SHOWWINDOW = 0x0040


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
def otro_programa(tmp_path):
    """Otro proceso con su ventana. Devuelve cómo ponerla delante en un sitio."""
    pythonw = Path(sys.base_prefix) / "pythonw.exe"
    programa = Path(__file__).with_name("programa_de_prueba.py")
    proceso = subprocess.Popen([pythonw, programa, tmp_path / "registro.txt", "pregunta"])

    def poner(x, y, ancho, alto):
        ventana = user32.FindWindowW(None, "Programa de prueba")
        user32.SetForegroundWindow(ventana)
        user32.SetWindowPos(ventana, None, x, y, ancho, alto, SWP_SHOWWINDOW)

    yield poner
    proceso.kill()
    proceso.wait()


def test_el_mini_sale_detras_de_otro_programa(banco, sistema, qtbot, otro_programa):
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

    qtbot.waitUntil(lambda: user32.FindWindowW(None, "Programa de prueba"), timeout=20_000)
    otro_programa(0, 0, 700, 740)
    qtbot.waitUntil(v.mini.isVisible)
    assert v.isVisible() and not v.isMinimized() and not v.isActiveWindow()
    # También con un cuadro abierto en el otro programa, que deja su ventana desactivada.
    otra = user32.FindWindowW(None, "Programa de prueba")
    user32.PostMessageW(otra, 0x0010, 0, 0)
    qtbot.waitUntil(lambda: user32.FindWindowW(None, "Sin guardar"))
    qtbot.wait(600)
    assert v.mini.isVisible()
    user32.PostMessageW(user32.FindWindowW(None, "Sin guardar"), 0x0010, 0, 0)

    otro_programa(560, 0, 400, 700)
    qtbot.waitUntil(lambda: not v.mini.isVisible())
    assert not v.isActiveWindow()

    # Con el mini encima del propio reloj no se tapa a sí mismo.
    otro_programa(0, 0, 700, 740)
    qtbot.waitUntil(v.mini.isVisible)
    v.mini.move(v.mapToGlobal(v.marcha.contador.mapTo(v, v.marcha.contador.rect().topLeft())))
    for _ in range(10):
        qtbot.wait(100)
        assert v.mini.isVisible()

    # Un clic de verdad en el mini trae la ventana delante de la otra.
    zona = wintypes.RECT()
    user32.GetWindowRect(int(v.mini.winId()), ctypes.byref(zona))
    user32.SetCursorPos((zona.left * 3 + zona.right) // 4, (zona.top + zona.bottom) // 2)
    user32.mouse_event(RATON_BAJA, 0, 0, 0, 0)
    user32.mouse_event(RATON_SUBE, 0, 0, 0, 0)
    qtbot.waitUntil(v.isActiveWindow)
    qtbot.waitUntil(lambda: not v.mini.isVisible())
    assert user32.GetForegroundWindow() == int(v.winId())
