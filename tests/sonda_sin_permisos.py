"""Intenta cerrar un programa con los permisos de un doble clic y escribe qué ha pasado.

GitHub Actions ejecuta todo como administrador. Este proceso crea los permisos que da Windows a lo
que se abre con normalidad (sin el grupo de administradores y con integridad media) y lanza con
ellos otro igual, que es el que lo intenta.
"""

import ctypes
import json
import msvcrt
import subprocess
import sys
from ctypes import wintypes

TOKEN_TODO = 0xF01FF
LUA_TOKEN = 0x4
TOKEN_INTEGRITY_LEVEL = 25
SE_GROUP_INTEGRITY = 0x20
MEDIO = "S-1-16-8192"
STARTF_USESTDHANDLES = 0x100
CREATE_NO_WINDOW = 0x08000000
ESPERA_MS = 12_000


class ETIQUETA(ctypes.Structure):
    _fields_ = [("sid", ctypes.c_void_p), ("atributos", wintypes.DWORD)]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("reservado", wintypes.LPWSTR),
        ("escritorio", wintypes.LPWSTR),
        ("titulo", wintypes.LPWSTR),
        ("medidas", wintypes.DWORD * 7),
        ("flags", wintypes.DWORD),
        ("mostrar", wintypes.WORD),
        ("cb_reservado", wintypes.WORD),
        ("p_reservado", ctypes.c_void_p),
        ("entrada", wintypes.HANDLE),
        ("salida", wintypes.HANDLE),
        ("error", wintypes.HANDLE),
    ]


class PROCESO(ctypes.Structure):
    _fields_ = [
        ("proceso", wintypes.HANDLE),
        ("hilo", wintypes.HANDLE),
        ("pid", wintypes.DWORD),
        ("tid", wintypes.DWORD),
    ]


def lanzar_sin_permisos(orden):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    asa, puntero, dword, texto = wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, wintypes.LPCWSTR
    kernel32.GetCurrentProcess.restype = asa
    kernel32.WaitForSingleObject.argtypes = (asa, dword)
    kernel32.GetExitCodeProcess.argtypes = (asa, puntero)
    advapi32.OpenProcessToken.argtypes = (asa, dword, puntero)
    advapi32.CreateRestrictedToken.argtypes = (asa, dword) + (dword, puntero) * 3 + (puntero,)
    advapi32.ConvertStringSidToSidW.argtypes = (texto, puntero)
    advapi32.SetTokenInformation.argtypes = (asa, ctypes.c_int, puntero, dword)
    advapi32.CreateProcessAsUserW.argtypes = (
        asa,
        texto,
        wintypes.LPWSTR,
        puntero,
        puntero,
        wintypes.BOOL,
        dword,
    ) + (puntero, texto, puntero, puntero)

    def exigir(ha_ido_bien):
        if not ha_ido_bien:
            raise ctypes.WinError(ctypes.get_last_error())

    propio, permisos, sid = asa(), asa(), puntero()
    yo = kernel32.GetCurrentProcess()
    exigir(advapi32.OpenProcessToken(yo, TOKEN_TODO, ctypes.byref(propio)))
    nada = (0, None)
    exigir(
        advapi32.CreateRestrictedToken(
            propio, LUA_TOKEN, *nada, *nada, *nada, ctypes.byref(permisos)
        )
    )
    exigir(advapi32.ConvertStringSidToSidW(MEDIO, ctypes.byref(sid)))
    etiqueta = ETIQUETA(sid.value, SE_GROUP_INTEGRITY)
    exigir(
        advapi32.SetTokenInformation(
            permisos, TOKEN_INTEGRITY_LEVEL, ctypes.byref(etiqueta), ctypes.sizeof(etiqueta)
        )
    )
    inicio, nuevo = STARTUPINFO(), PROCESO()
    inicio.cb, inicio.flags = ctypes.sizeof(inicio), STARTF_USESTDHANDLES
    for nombre, flujo in (("salida", sys.stdout), ("error", sys.stderr)):
        abierto = msvcrt.get_osfhandle(flujo.fileno())
        exigir(kernel32.SetHandleInformation(asa(abierto), 1, 1))  # que lo herede
        setattr(inicio, nombre, abierto)
    linea = ctypes.create_unicode_buffer(subprocess.list2cmdline(orden))
    exigir(
        advapi32.CreateProcessAsUserW(
            permisos, None, linea, None, None, True, CREATE_NO_WINDOW, None, None,
            ctypes.byref(inicio), ctypes.byref(nuevo),
        )
    )  # fmt: skip
    codigo = dword()
    if kernel32.WaitForSingleObject(nuevo.proceso, ESPERA_MS):
        raise TimeoutError("El proceso sin permisos no ha terminado")
    exigir(kernel32.GetExitCodeProcess(nuevo.proceso, ctypes.byref(codigo)))
    return codigo.value


def intentar(exe):
    from concentracion.sistema import programas

    es_administrador = bool(ctypes.windll.shell32.IsUserAnAdmin())
    visto = exe in {p.exe for p in programas.abiertos()}
    pedir, forzar = programas.pedir_cierre(exe), programas.forzar_cierre(exe)
    print(json.dumps([es_administrador, visto, pedir, forzar]))


if sys.argv[-1] == "ya":
    intentar(sys.argv[1])
else:
    sys.exit(lanzar_sin_permisos([sys.executable, __file__, sys.argv[1], "ya"]))
