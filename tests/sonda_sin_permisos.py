"""Intenta cerrar un programa con los permisos de un doble clic y escribe qué ha pasado.

GitHub Actions ejecuta todo como administrador. Este proceso renuncia a sus privilegios, baja su
nivel de integridad y lanza otro igual, que ya nace así y es el que lo intenta.
"""

import ctypes
import json
import subprocess
import sys
from ctypes import wintypes

MEDIO = "S-1-16-8192"
TOKEN_ADJUST_DEFAULT, TOKEN_ADJUST_PRIVILEGES, TOKEN_QUERY = 0x0080, 0x0020, 0x0008
TOKEN_INTEGRITY_LEVEL = 25
SE_GROUP_INTEGRITY = 0x20


class ETIQUETA(ctypes.Structure):
    _fields_ = [("sid", ctypes.c_void_p), ("atributos", wintypes.DWORD)]


def bajar_permisos():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    puntero, asa, dword = ctypes.c_void_p, wintypes.HANDLE, wintypes.DWORD
    advapi32.OpenProcessToken.argtypes = (asa, dword, puntero)
    advapi32.ConvertStringSidToSidW.argtypes = (wintypes.LPCWSTR, puntero)
    advapi32.SetTokenInformation.argtypes = (asa, ctypes.c_int, puntero, dword)
    advapi32.AdjustTokenPrivileges.argtypes = (
        asa,
        wintypes.BOOL,
        puntero,
        dword,
        puntero,
        puntero,
    )

    def exigir(ha_ido_bien):
        if not ha_ido_bien:
            raise ctypes.WinError(ctypes.get_last_error())

    acceso = TOKEN_ADJUST_DEFAULT | TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY
    permisos, sid = asa(), puntero()
    exigir(advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), acceso, ctypes.byref(permisos)))
    exigir(advapi32.AdjustTokenPrivileges(permisos, True, None, 0, None, None))
    exigir(advapi32.ConvertStringSidToSidW(MEDIO, ctypes.byref(sid)))
    etiqueta = ETIQUETA(sid.value, SE_GROUP_INTEGRITY)
    exigir(
        advapi32.SetTokenInformation(
            permisos, TOKEN_INTEGRITY_LEVEL, ctypes.byref(etiqueta), ctypes.sizeof(etiqueta)
        )
    )


def intentar(exe):
    from concentracion.sistema import programas

    visto = exe in {p.exe for p in programas.abiertos()}
    for pid in programas._procesos({exe}):  # DIAGNOSTICO
        asa = programas.kernel32.OpenProcess(0x1001, False, pid)
        error = ctypes.get_last_error()
        solo = programas.kernel32.OpenProcess(0x1, False, pid)
        print("pid", pid, "asa", asa, "error", error, "solo", solo, ctypes.get_last_error(), programas._ruta(pid), file=sys.stderr)
    print(subprocess.run(["whoami", "/groups", "/priv"], capture_output=True, text=True).stdout, file=sys.stderr)
    print(json.dumps([visto, programas.pedir_cierre(exe), programas.forzar_cierre(exe)]))


if sys.argv[-1] == "ya":
    intentar(sys.argv[1])
else:
    bajar_permisos()
    sys.exit(subprocess.call([sys.executable, __file__, sys.argv[1], "ya"]))
