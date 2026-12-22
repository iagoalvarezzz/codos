"""Intenta cerrar un programa con los permisos de un doble clic y escribe qué ha pasado.

GitHub Actions ejecuta todo como administrador. Aquí se baja el nivel de integridad del propio
proceso antes de cargar nada que use ventanas, que es cuando Windows lo mira.
"""

import ctypes
import json
import sys
from ctypes import wintypes

MEDIO = "S-1-16-8192"
TOKEN_ADJUST_DEFAULT, TOKEN_QUERY = 0x0080, 0x0008
TOKEN_INTEGRITY_LEVEL = 25
SE_GROUP_INTEGRITY = 0x20


class ETIQUETA(ctypes.Structure):
    _fields_ = [("sid", ctypes.c_void_p), ("atributos", wintypes.DWORD)]


def bajar_permisos():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    advapi32.OpenProcessToken.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    )
    advapi32.SetTokenInformation.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    )
    permisos, sid = wintypes.HANDLE(), ctypes.c_void_p()
    acceso = TOKEN_ADJUST_DEFAULT | TOKEN_QUERY
    etapas = (
        advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), acceso, ctypes.byref(permisos)),
        advapi32.ConvertStringSidToSidW(MEDIO, ctypes.byref(sid)),
    )
    etiqueta = ETIQUETA(sid.value, SE_GROUP_INTEGRITY)
    medida = ctypes.sizeof(etiqueta)
    if not all(etapas) or not advapi32.SetTokenInformation(
        permisos, TOKEN_INTEGRITY_LEVEL, ctypes.byref(etiqueta), medida
    ):
        raise ctypes.WinError(ctypes.get_last_error())


bajar_permisos()

from concentracion.sistema import programas  # noqa: E402

exe = sys.argv[1]
visto = exe in {p.exe for p in programas.abiertos()}
print(json.dumps([visto, programas.pedir_cierre(exe), programas.forzar_cierre(exe)]))
