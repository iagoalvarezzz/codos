"""Programas abiertos en Windows: cuáles hay, cómo pedirles que se cierren y cómo forzarlos.

Todo pasa por `_ventanas` y `_abrir_proceso`, que descartan lo que es del sistema: ninguna otra
función de este módulo llega a ver un proceso de Windows.
"""

import ctypes
import os
import winreg
from collections.abc import Collection, Iterator
from contextlib import suppress
from ctypes import wintypes
from functools import lru_cache
from pathlib import PureWindowsPath

from ..dominio.programas import Programa, es_del_sistema
from .dll import declarar, kernel32, user32

dwmapi = ctypes.WinDLL("dwmapi")
version = ctypes.WinDLL("version")

WM_CLOSE = 0x0010
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
DWMWA_CLOAKED = 14

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x00000002
ERROR_ACCESS_DENIED = 5
SIN_ASA = wintypes.HANDLE(-1).value

# Las aplicaciones de la Tienda más antiguas dibujan dentro de una ventana que es de Windows.
ANFITRION = "applicationframehost.exe"
DENTRO_DEL_ANFITRION = "Windows.UI.Core.CoreWindow"

CLAVE_NAVEGADORES = r"SOFTWARE\Clients\StartMenuInternet"
# Edge ya bloquea las webs con su extensión.
SIN_CONTAR = {"msedge.exe", "iexplore.exe"}


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * wintypes.MAX_PATH),
    ]


POR_VENTANA = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

declarar(user32.EnumWindows, wintypes.BOOL, POR_VENTANA, wintypes.LPARAM)
declarar(user32.IsWindowVisible, wintypes.BOOL, wintypes.HWND)
declarar(user32.IsWindowEnabled, wintypes.BOOL, wintypes.HWND)
declarar(user32.GetWindow, wintypes.HWND, wintypes.HWND, wintypes.UINT)
declarar(user32.GetWindowLongW, wintypes.LONG, wintypes.HWND, ctypes.c_int)
declarar(user32.GetWindowTextLengthW, ctypes.c_int, wintypes.HWND)
declarar(
    user32.FindWindowExW,
    wintypes.HWND,
    wintypes.HWND,
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
)
declarar(
    user32.GetWindowThreadProcessId,
    wintypes.DWORD,
    wintypes.HWND,
    ctypes.POINTER(wintypes.DWORD),
)
declarar(
    dwmapi.DwmGetWindowAttribute,
    ctypes.c_long,
    wintypes.HWND,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
)
declarar(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
declarar(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)
declarar(kernel32.TerminateProcess, wintypes.BOOL, wintypes.HANDLE, wintypes.UINT)
declarar(
    kernel32.QueryFullProcessImageNameW,
    wintypes.BOOL,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
declarar(kernel32.GetSystemWindowsDirectoryW, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT)
declarar(kernel32.CreateToolhelp32Snapshot, wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD)
declarar(kernel32.Process32FirstW, wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
declarar(kernel32.Process32NextW, wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
declarar(
    version.GetFileVersionInfoSizeW,
    wintypes.DWORD,
    wintypes.LPCWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
declarar(
    version.GetFileVersionInfoW,
    wintypes.BOOL,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
)
declarar(
    version.VerQueryValueW,
    wintypes.BOOL,
    ctypes.c_void_p,
    wintypes.LPCWSTR,
    ctypes.POINTER(ctypes.c_void_p),
    ctypes.POINTER(wintypes.UINT),
)


def _carpeta_windows() -> str:
    texto = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    kernel32.GetSystemWindowsDirectoryW(texto, len(texto))
    return texto.value


WINDOWS = _carpeta_windows()


def _exe(ruta: str) -> str:
    return PureWindowsPath(ruta).name.lower()


# Procesos


def _ruta_de(proceso: int) -> str:
    texto = ctypes.create_unicode_buffer(32768)
    largo = wintypes.DWORD(len(texto))
    leida = kernel32.QueryFullProcessImageNameW(proceso, 0, texto, ctypes.byref(largo))
    return texto.value if leida else ""


def _ruta(pid: int) -> str:
    proceso = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not proceso:
        return ""
    try:
        return _ruta_de(proceso)
    finally:
        kernel32.CloseHandle(proceso)


def _procesos(exes: Collection[str]) -> list[int]:
    """Los que se llaman así, tengan ventana o no. Todavía sin mirar de quién son."""
    foto = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if foto == SIN_ASA:
        return []
    dato = PROCESSENTRY32W(dwSize=ctypes.sizeof(PROCESSENTRY32W))
    encontrados = []
    hay = kernel32.Process32FirstW(foto, ctypes.byref(dato))
    while hay:
        if dato.szExeFile.lower() in exes and dato.th32ProcessID != os.getpid():
            encontrados.append(dato.th32ProcessID)
        hay = kernel32.Process32NextW(foto, ctypes.byref(dato))
    kernel32.CloseHandle(foto)
    return encontrados


# Ventanas


def _en_la_barra(ventana: int) -> bool:
    """Si tiene botón en la barra de tareas: es lo que se ve como un programa abierto."""
    estilo = user32.GetWindowLongW(ventana, GWL_EXSTYLE)
    if not user32.IsWindowVisible(ventana) or estilo & WS_EX_TOOLWINDOW:
        return False
    if user32.GetWindow(ventana, GW_OWNER) and not estilo & WS_EX_APPWINDOW:
        return False
    if not user32.GetWindowTextLengthW(ventana):
        return False
    # Las suspendidas y las de otro escritorio siguen «visibles», pero Windows las tapa.
    tapada = wintypes.DWORD()
    dwmapi.DwmGetWindowAttribute(
        ventana, DWMWA_CLOAKED, ctypes.byref(tapada), ctypes.sizeof(tapada)
    )
    return not tapada.value


def _pid(ventana: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(ventana, ctypes.byref(pid))
    return pid.value


def _ventanas() -> Iterator[tuple[int, str]]:
    """Cada ventana y la ruta de su programa, sin las del sistema ni las nuestras."""
    todas: list[int] = []

    @POR_VENTANA
    def apuntar(ventana, _):
        todas.append(ventana)
        return True

    user32.EnumWindows(apuntar, 0)
    for ventana in filter(_en_la_barra, todas):
        pid = _pid(ventana)
        ruta = _ruta(pid)
        if _exe(ruta) == ANFITRION:
            dentro = user32.FindWindowExW(ventana, None, DENTRO_DEL_ANFITRION, None)
            ruta = _ruta(_pid(dentro)) if dentro else ""
        if pid != os.getpid() and not es_del_sistema(ruta, WINDOWS):
            yield ventana, ruta


# Lo que usa el resto de la aplicación


def abiertos(sin_ventana: Collection[str] = ()) -> list[Programa]:
    """Los que se ven en la barra de tareas y, de `sin_ventana`, también los escondidos."""
    rutas = {ruta for _, ruta in _ventanas()}
    if sin_ventana:
        escondidos = {_ruta(pid) for pid in _procesos(sin_ventana)}
        rutas |= {ruta for ruta in escondidos if not es_del_sistema(ruta, WINDOWS)}
    unicos = {_exe(ruta): nombre(ruta) for ruta in sorted(rutas)}
    return [Programa(exe, n) for exe, n in sorted(unicos.items(), key=lambda p: p[1].casefold())]


def pedir_cierre(exe: str) -> bool:
    """Como pulsar la X de cada ventana. False si Windows no lo permite."""
    permitido = True
    for ventana, ruta in list(_ventanas()):
        if _exe(ruta) != exe:
            continue
        duena = user32.GetWindow(ventana, GW_OWNER)
        if not user32.IsWindowEnabled(ventana) or (duena and user32.IsWindowVisible(duena)):
            continue  # hay una pregunta en pantalla: la contesta quien está delante
        if not user32.PostMessageW(ventana, WM_CLOSE, 0, 0):
            permitido &= ctypes.get_last_error() != ERROR_ACCESS_DENIED
    return permitido


def forzar_cierre(exe: str) -> bool:
    """Termina el programa sin preguntar. False si Windows no lo permite."""
    permitido = True
    for pid in _procesos({exe}):
        proceso = kernel32.OpenProcess(
            PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid
        )
        if not proceso:
            permitido &= ctypes.get_last_error() != ERROR_ACCESS_DENIED
            continue
        # Se mira la ruta con la misma asa: el número de proceso podría ser ya de otro.
        if not es_del_sistema(_ruta_de(proceso), WINDOWS):
            kernel32.TerminateProcess(proceso, 1)
        kernel32.CloseHandle(proceso)
    return permitido


@lru_cache
def nombre(ruta: str) -> str:
    """El que da el propio programa, como «Google Chrome», o el del archivo."""
    return _descripcion(ruta) or PureWindowsPath(ruta).stem


def _descripcion(ruta: str) -> str:
    medida = version.GetFileVersionInfoSizeW(ruta, None)
    datos = ctypes.create_string_buffer(medida)
    if not medida or not version.GetFileVersionInfoW(ruta, 0, medida, datos):
        return ""

    def leer(clave: str) -> tuple[int, int]:
        valor, largo = ctypes.c_void_p(), wintypes.UINT()
        version.VerQueryValueW(datos, clave, ctypes.byref(valor), ctypes.byref(largo))
        return valor.value or 0, largo.value

    # Está una vez por idioma. Se usa el primero que tenga texto.
    idiomas, largo = leer(r"\VarFileInfo\Translation")
    for i in range(0, largo - 3, 4):
        idioma, codigos = (wintypes.WORD * 2).from_address(idiomas + i)
        texto, letras = leer(rf"\StringFileInfo\{idioma:04x}{codigos:04x}\FileDescription")
        if letras and (leido := ctypes.wstring_at(texto).strip()):
            return leido
    return ""


def navegadores() -> list[Programa]:
    """Los que se han registrado en Windows, menos Edge."""
    encontrados = {}
    for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        with suppress(OSError), winreg.OpenKey(raiz, CLAVE_NAVEGADORES) as clave:
            for i in range(winreg.QueryInfoKey(clave)[0]):
                with suppress(OSError):
                    propia = winreg.EnumKey(clave, i)
                    orden = winreg.QueryValue(clave, rf"{propia}\shell\open\command").strip()
                    ruta = orden.split('"')[1] if orden.startswith('"') else orden
                    if ruta and _exe(ruta) not in SIN_CONTAR:
                        encontrados[_exe(ruta)] = nombre(ruta)
    return [Programa(exe, n) for exe, n in sorted(encontrados.items(), key=lambda p: p[1])]
