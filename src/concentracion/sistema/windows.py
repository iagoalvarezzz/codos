"""Llamadas a Windows con ctypes.

Los mensajes de Windows llegan a una ventana propia que nunca se muestra, para no pasar por
Python cada movimiento de ratón de las ventanas visibles.
"""

import ctypes
import sys
import winreg
from collections.abc import Collection
from ctypes import wintypes
from datetime import timedelta
from pathlib import Path

from PySide6.QtWidgets import QWidget

from ..dominio.programas import Programa
from ..edge import PUENTE
from ..edge.instalar import copiar_extension, escribir_manifiesto
from . import programas
from .base import Sistema, carpeta_datos
from .dll import declarar, kernel32, user32

WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
WM_HOTKEY = 0x0312
WM_ABRIR = 0x8000 + 1  # WM_APP + 1

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

MODIFICADORES = {"Alt": 0x0001, "Ctrl": 0x0002, "Mayús": 0x0004}
MOD_NOREPEAT = 0x4000
TECLAS = {"Alt": 0x12, "Ctrl": 0x11, "Mayús": 0x10}
SIN_CAMBIAR_TECLADO = 0x4
ASFW_ANY = 0xFFFFFFFF

TITULO = "Concentracion.Receptor"
CLAVE_ARRANQUE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOMBRE_ARRANQUE = "Concentracion"
CLAVE_PUENTE = rf"Software\Microsoft\Edge\NativeMessagingHosts\{PUENTE}"


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


declarar(user32.GetLastInputInfo, wintypes.BOOL, ctypes.POINTER(LASTINPUTINFO))
declarar(kernel32.GetTickCount, wintypes.DWORD)
declarar(kernel32.SetThreadExecutionState, wintypes.DWORD, wintypes.DWORD)
declarar(
    user32.RegisterHotKey,
    wintypes.BOOL,
    wintypes.HWND,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
)
declarar(user32.UnregisterHotKey, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
declarar(user32.GetKeyboardLayout, wintypes.HKL, wintypes.DWORD)
declarar(
    user32.ToUnicodeEx,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_ubyte),
    wintypes.LPWSTR,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.HKL,
)
declarar(user32.GetForegroundWindow, wintypes.HWND)
declarar(user32.SetForegroundWindow, wintypes.BOOL, wintypes.HWND)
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


def separar(combinacion: str) -> tuple[int, int]:
    """Modificadores y tecla de «Ctrl+Alt+P». Admite letras, cifras y F1 a F12."""
    *modificadores, tecla = combinacion.split("+")
    codigo = 0x6F + int(tecla[1:]) if len(tecla) > 1 else ord(tecla)
    return sum(MODIFICADORES[m] for m in modificadores), codigo


class SistemaWindows(Sistema):
    hay_atajos = True
    hay_programas = True

    def __init__(self) -> None:
        super().__init__()
        # Windows y Edge necesitan un programa que lanzar: solo sirve el ejecutable.
        self.hay_arranque = self.hay_edge = bool(getattr(sys, "frozen", False))
        self._receptor = _Receptor(self)
        self._atajos: list[str] = []
        self._despierto = False
        if self.hay_arranque and self.arranca_con_windows():
            self.poner_arranque(True)  # por si se ha movido la carpeta

    def recibir(self, mensaje: int, parametro: int) -> bool:
        if mensaje == WM_POWERBROADCAST and parametro == PBT_APMSUSPEND:
            self.se_suspende.emit()
        elif mensaje == WM_HOTKEY and 0 < parametro <= len(self._atajos):
            self.atajo.emit(self._atajos[parametro - 1])
        elif mensaje == WM_ABRIR:
            self.abrir.emit()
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

    # Atajos

    def poner_atajos(self, atajos: dict[str, str]) -> set[str]:
        ventana = self._receptor.ventana
        for numero in range(1, len(self._atajos) + 1):
            user32.UnregisterHotKey(ventana, numero)
        self._atajos = list(atajos)
        fallidos = set()
        for numero, (nombre, combinacion) in enumerate(atajos.items(), start=1):
            modificadores, tecla = separar(combinacion)
            if not user32.RegisterHotKey(ventana, numero, modificadores | MOD_NOREPEAT, tecla):
                fallidos.add(nombre)
        return fallidos

    def escribe_un_caracter(self, combinacion: str) -> bool:
        modificadores = combinacion.split("+")[:-1]
        if not {"Ctrl", "Alt"} <= set(modificadores):  # juntas equivalen a AltGr
            return False
        # Se pregunta al teclado actual qué escribiría, sin pulsar nada.
        pulsadas = (ctypes.c_ubyte * 256)()
        for modificador in modificadores:
            pulsadas[TECLAS[modificador]] = 0x80
        _, tecla = separar(combinacion)
        salida = ctypes.create_unicode_buffer(8)
        teclado = user32.GetKeyboardLayout(0)
        escritos = user32.ToUnicodeEx(
            tecla, 0, pulsadas, salida, len(salida), SIN_CAMBIAR_TECLADO, teclado
        )
        # Negativo: una tecla muerta, como un acento, que también escribe.
        return escritos < 0 or (escritos > 0 and salida[0].isprintable())

    # Ventanas

    def ventana_activa(self) -> int:
        return user32.GetForegroundWindow() or 0

    def activar_ventana(self, ventana: int) -> None:
        if ventana:
            user32.SetForegroundWindow(ventana)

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
