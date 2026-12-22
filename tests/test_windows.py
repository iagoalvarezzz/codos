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

from PySide6.QtGui import QGuiApplication

from concentracion.sistema import avisar_a_la_abierta, windows
from concentracion.sistema.windows import SistemaWindows, kernel32, user32

TECLA_ARRIBA = 0x0002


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
