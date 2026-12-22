"""Bibliotecas de Windows que usan los demás módulos de esta carpeta."""

import ctypes
from ctypes import wintypes


def declarar(funcion, resultado, *argumentos) -> None:
    funcion.restype, funcion.argtypes = resultado, argumentos


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

declarar(
    user32.PostMessageW,
    wintypes.BOOL,
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
)
