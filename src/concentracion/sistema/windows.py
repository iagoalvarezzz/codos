"""Llamadas a Windows con ctypes.

Los mensajes de Windows llegan a una ventana propia que nunca se muestra, para no pasar por
Python cada movimiento de ratón de las ventanas visibles.
"""

import ctypes
import sys
import winreg
from collections.abc import Collection, Iterable
from ctypes import wintypes
from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QWidget

from ..dominio.programas import Programa
from ..edge import PUENTE
from ..edge.instalar import copiar_extension, escribir_manifiesto
from . import programas
from .base import Sistema, carpeta_datos
from .dll import declarar, kernel32, user32

WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
WM_ABRIR = 0x8000 + 1  # WM_APP + 1
WM_CERRAR = 0x8000 + 2  # lo manda empaquetado/instalador.iss, que busca la ventana TITULO

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

ASFW_ANY = 0xFFFFFFFF
GA_ROOT = 2

TITULO = "Concentracion.Receptor"
CLAVE_ARRANQUE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOMBRE_ARRANQUE = "Concentracion"
CLAVE_PUENTE = rf"Software\Microsoft\Edge\NativeMessagingHosts\{PUENTE}"


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


declarar(user32.GetLastInputInfo, wintypes.BOOL, ctypes.POINTER(LASTINPUTINFO))
declarar(kernel32.GetTickCount, wintypes.DWORD)
declarar(kernel32.SetThreadExecutionState, wintypes.DWORD, wintypes.DWORD)
declarar(user32.GetForegroundWindow, wintypes.HWND)
declarar(user32.SetForegroundWindow, wintypes.BOOL, wintypes.HWND)
declarar(user32.WindowFromPoint, wintypes.HWND, wintypes.POINT)
declarar(user32.GetAncestor, wintypes.HWND, wintypes.HWND, wintypes.UINT)
declarar(user32.ClientToScreen, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.POINT))
declarar(user32.FindWindowW, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR)
declarar(user32.AllowSetForegroundWindow, wintypes.BOOL, wintypes.DWORD)


class _Receptor(QWidget):
    def __init__(self, sistema: "SistemaWindows") -> None:
        super().__init__()
        self._sistema = sistema
        self.setWindowTitle(TITULO)
        self.ventana = int(self.winId())  # crea la ventana de Windows sin mostrarla

    def nativeEvent(self, tipo, mensaje):
        if tipo == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(mensaje))
            if self._sistema.recibir(msg.message, msg.wParam):
                return True, 1
        return False, 0


class SistemaWindows(Sistema):
    hay_programas = True

    def __init__(self) -> None:
        super().__init__()
        # Windows y Edge necesitan un programa que lanzar: solo sirve el ejecutable.
        self.hay_arranque = self.hay_edge = bool(getattr(sys, "frozen", False))
        self._receptor = _Receptor(self)
        self._despierto = False
        if self.hay_arranque and self.arranca_con_windows():
            self.poner_arranque(True)  # por si se ha movido la carpeta

    def recibir(self, mensaje: int, parametro: int) -> bool:
        if mensaje == WM_POWERBROADCAST and parametro == PBT_APMSUSPEND:
            self.se_suspende.emit()
        elif mensaje == WM_ABRIR:
            self.abrir.emit()
        elif mensaje == WM_CERRAR:
            self.cerrar.emit()
        else:
            return False
        return True

    # Energía y actividad

    def sin_entrada(self) -> timedelta | None:
        info = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO))
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        # Los dos contadores son de 32 bits y vuelven a cero cada 49,7 días.
        milisegundos = (kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
        return timedelta(milliseconds=milisegundos)

    def mantener_despierto(self, activo: bool) -> None:
        if activo != self._despierto:
            self._despierto = activo
            kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if activo else 0))

    # Ventanas

    def ventana_activa(self) -> int:
        return user32.GetForegroundWindow() or 0

    def activar_ventana(self, ventana: int) -> None:
        if ventana:
            user32.SetForegroundWindow(ventana)

    def tapada(self, ventana: int, puntos: Iterable[QPoint]) -> bool:
        for punto in puntos:
            sitio = wintypes.POINT(punto.x(), punto.y())
            user32.ClientToScreen(ventana, ctypes.byref(sitio))
            encima = user32.GetAncestor(user32.WindowFromPoint(sitio), GA_ROOT)
            # Las nuestras no cuentan: el mini contador se taparía a sí mismo y parpadearía.
            if not encima or QWidget.find(encima) is None:
                return True
        return False

    # Programas

    def programas_abiertos(self, sin_ventana: Collection[str] = ()) -> list[Programa]:
        return programas.abiertos(sin_ventana)

    def pedir_cierre(self, exe: str) -> bool:
        return programas.pedir_cierre(exe)

    def forzar_cierre(self, exe: str) -> bool:
        return programas.forzar_cierre(exe)

    def navegadores(self) -> list[Programa]:
        return programas.navegadores()

    # Arranque

    def arranca_con_windows(self) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE_ARRANQUE) as clave:
                winreg.QueryValueEx(clave, NOMBRE_ARRANQUE)
        except FileNotFoundError:
            return False
        return True

    def poner_arranque(self, activo: bool) -> None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE_ARRANQUE) as clave:
            if activo:
                orden = f'"{sys.executable}" --oculta'
                winreg.SetValueEx(clave, NOMBRE_ARRANQUE, 0, winreg.REG_SZ, orden)
            elif self.arranca_con_windows():
                winreg.DeleteValue(clave, NOMBRE_ARRANQUE)

    # Edge

    def conectar_edge(self) -> Path:
        carpeta = carpeta_datos()
        extension = copiar_extension(carpeta)
        manifiesto = escribir_manifiesto(carpeta, Path(sys.executable))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE_PUENTE) as clave:
            winreg.SetValueEx(clave, "", 0, winreg.REG_SZ, str(manifiesto))
        return extension


def avisar_a_la_abierta() -> bool:
    ventana = user32.FindWindowW(None, TITULO)
    if not ventana:
        return False
    # La recién abierta tiene permiso para ponerse delante y se lo cede a la otra.
    user32.AllowSetForegroundWindow(ASFW_ANY)
    return bool(user32.PostMessageW(ventana, WM_ABRIR, 0, 0))
