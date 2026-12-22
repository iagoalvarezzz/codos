"""Llamadas reales a Windows. Solo se ejecutan allí y con ventanas de verdad:

QT_QPA_PLATFORM=windows pytest tests/test_windows.py
"""

import json
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("Solo en Windows", allow_module_level=True)

import winreg
from ctypes import wintypes

from PySide6.QtGui import QGuiApplication

from concentracion.sistema import avisar_a_la_abierta, windows
from concentracion.sistema.windows import SistemaWindows, kernel32, separar, user32

TECLA_ARRIBA = 0x0002


@pytest.fixture
def sistema(qtbot):
    if QGuiApplication.platformName() != "windows":
        pytest.skip("El modo sin pantalla de Qt no crea ventanas de Windows")
    sistema = SistemaWindows()
    yield sistema
    sistema.poner_atajos({})
    sistema.mantener_despierto(False)


def enviar(sistema, mensaje, parametro):
    user32.SendMessageW(sistema._receptor.ventana, mensaje, parametro, 0)


def test_separar():
    assert separar("Ctrl+Alt+P") == (3, 0x50)
    assert separar("Ctrl+Mayús+7") == (6, 0x37)
    assert separar("F12") == (0, 0x7B)


def test_aviso_de_suspension(sistema, qtbot):
    with qtbot.waitSignal(sistema.se_suspende, timeout=1000):
        enviar(sistema, windows.WM_POWERBROADCAST, windows.PBT_APMSUSPEND)
    with qtbot.assertNotEmitted(sistema.se_suspende):
        enviar(sistema, windows.WM_POWERBROADCAST, 0x0012)  # al volver


def test_segunda_apertura(sistema, qtbot):
    with qtbot.waitSignal(sistema.abrir, timeout=1000):
        assert avisar_a_la_abierta()


def test_atajo_pulsado_en_el_teclado(sistema, qtbot):
    assert sistema.poner_atajos({"pausar": "Ctrl+Alt+P", "nota": "Ctrl+Alt+N"}) == set()
    teclas = (0x11, 0x12, 0x4E)  # Ctrl, Alt y N
    with qtbot.waitSignal(sistema.atajo, timeout=3000) as senal:
        for tecla in teclas:
            user32.keybd_event(tecla, 0, 0, 0)
        for tecla in reversed(teclas):
            user32.keybd_event(tecla, 0, TECLA_ARRIBA, 0)
    assert senal.args == ["nota"]


def test_atajo_ocupado(sistema, qtbot):
    otro = SistemaWindows()
    assert otro.poner_atajos({"nota": "Ctrl+Alt+N"}) == set()
    assert sistema.poner_atajos({"pausar": "Ctrl+Alt+P", "nota": "Ctrl+Alt+N"}) == {"nota"}
    otro.poner_atajos({})
    assert sistema.poner_atajos({"nota": "Ctrl+Alt+N"}) == set()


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


user32.LoadKeyboardLayoutW.restype = wintypes.HKL
user32.ActivateKeyboardLayout.argtypes = (wintypes.HKL, wintypes.UINT)


@pytest.fixture
def teclado():
    """Pone una distribución de teclado y deja la de antes al acabar."""
    anterior = user32.GetKeyboardLayout(0)

    def poner(nombre):
        user32.ActivateKeyboardLayout(user32.LoadKeyboardLayoutW(nombre, 0), 0)
        assert (user32.GetKeyboardLayout(0) or 0) & 0xFFFF == int(nombre, 16)

    yield poner
    user32.ActivateKeyboardLayout(anterior, 0)


def test_combinaciones_que_escriben_con_teclado_espanol(sistema, teclado):
    teclado("0000040A")
    teclas = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    escriben = [t for t in teclas if sistema.escribe_un_caracter(f"Ctrl+Alt+{t}")]
    assert escriben == list("E123456")  # € | @ # ~ € ¬
    assert not sistema.escribe_un_caracter("Ctrl+Mayús+E")
    assert not sistema.escribe_un_caracter("Alt+E")


def test_combinaciones_con_teclado_de_estados_unidos(sistema, teclado):
    teclado("00000409")
    assert not sistema.escribe_un_caracter("Ctrl+Alt+E")
