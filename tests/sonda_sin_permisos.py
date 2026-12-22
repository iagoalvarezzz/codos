"""Intenta cerrar un programa y apunta qué ha pasado. Se lanza sin permisos de administrador."""

import ctypes
import json
import sys
from pathlib import Path

from concentracion.sistema import programas

exe, salida = sys.argv[1], Path(sys.argv[2])
resultado = {
    "administrador": bool(ctypes.windll.shell32.IsUserAnAdmin()),
    "visto": exe in {p.exe for p in programas.abiertos()},
    "pedir": programas.pedir_cierre(exe),
    "forzar": programas.forzar_cierre(exe),
}
salida.with_suffix(".parte").write_text(json.dumps(resultado), encoding="utf-8")
salida.with_suffix(".parte").rename(salida)
