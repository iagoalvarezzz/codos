"""Instala, actualiza y desinstala Codos de verdad. Solo para la máquina de pruebas.

python empaquetado/comprobar_instalador.py dist/Codos-instalar.exe
"""

import json
import os
import subprocess
import sys
import threading
import time
import winreg
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from concentracion.edge import ORIGEN
from concentracion.edge.instalar import version
from concentracion.sistema.windows import CLAVE_ARRANQUE, CLAVE_PUENTE, NOMBRE_ARRANQUE, TITULO

instalador = Path(sys.argv[1]).resolve()
carpeta = Path(os.environ["LOCALAPPDATA"], "Programs", "Codos")
programa = carpeta / "Codos.exe"
acceso = Path(os.environ["APPDATA"], "Microsoft/Windows/Start Menu/Programs/Codos.lnk")
datos = Path(os.environ["LOCALAPPDATA"], "Concentracion", "concentracion.db")
FICHA = (
    r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    r"\{d350b393-5dbd-460f-9329-90896a3454fe}_is1"
)
CALLADO = ["/VERYSILENT", "/SUPPRESSMSGBOXES"]


def valor(clave: str, nombre: str = "") -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave) as abierta:
            return winreg.QueryValueEx(abierta, nombre)[0]
    except FileNotFoundError:
        return None


def esperar(condicion, que: str, segundos: float = 30) -> None:
    limite = time.monotonic() + segundos
    while not condicion():
        assert time.monotonic() < limite, f"No llega: {que}"
        time.sleep(0.2)


def abiertos() -> set[str]:
    """Los procesos de Codos en marcha."""
    orden = ["tasklist", "/FI", "IMAGENAME eq Codos.exe", "/FO", "CSV", "/NH"]
    salida = subprocess.run(orden, capture_output=True, text=True, check=True).stdout
    return {linea.split('","')[1] for linea in salida.splitlines() if linea.startswith('"Codos')}


def instalar() -> int:
    return subprocess.run([instalador, *CALLADO], timeout=120).returncode


def conectada() -> bool:
    manifiesto = valor(CLAVE_PUENTE)
    return bool(manifiesto) and json.loads(Path(manifiesto).read_bytes())["path"] == str(programa)


# La línea de PowerShell, con la descarga servida desde aquí.
servir = partial(SimpleHTTPRequestHandler, directory=instalador.parent)
servidor = ThreadingHTTPServer(("127.0.0.1", 0), servir)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
guion = Path("instalar.ps1").read_text("utf-8")
github = "https://github.com/iagoalvarezzz/codos/releases/latest/download"
assert guion.count(github) == 1
copia = Path(os.environ["TEMP"], "instalar_prueba.ps1")
copia.write_text(guion.replace(github, f"http://127.0.0.1:{servidor.server_port}"), "utf-8-sig")


def linea() -> str:
    """Lo último que dice al terminar."""
    utf8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8"
    orden = f"{utf8}; Get-Content -Raw -Encoding UTF8 '{copia}' | iex"
    salida = subprocess.run(
        ["powershell", "-NoProfile", "-Command", orden], stdout=subprocess.PIPE, timeout=120
    ).stdout
    return salida.decode("utf-8").splitlines()[-1]


# De cero. `comprobar.ps1` ha dejado la conexión con Edge activada.
assert datos.exists() and not carpeta.exists()
dice = linea()
assert f"Codos {version()} está instalado" in dice, dice
assert programa.exists() and acceso.exists() and valor(FICHA, "DisplayVersion") == version()
esperar(conectada, "Codos abierto y conectado con Edge desde su sitio")
print("Instala y arranca Codos")

# Actualizar con Codos abierto y con un puente de Edge en marcha.
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE_ARRANQUE) as clave:
    winreg.SetValueEx(clave, NOMBRE_ARRANQUE, 0, winreg.REG_SZ, "otra carpeta")
puente = subprocess.Popen([programa, ORIGEN], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
sobra = carpeta / "_internal" / "sobra.txt"
sobra.write_text("de la versión anterior")
antes = abiertos()
assert len(antes) == 2, antes
assert instalar() == 0
assert puente.wait(5) is not None and not sobra.exists()
esperar(conectada, "Codos abierto tras actualizar")
assert len(abiertos()) == 1 and not abiertos() & antes
assert str(programa) in valor(CLAVE_ARRANQUE, NOMBRE_ARRANQUE)
print("Actualiza con Codos abierto")

# La línea de PowerShell lo pone al día y dice qué ha hecho.
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, FICHA) as clave:
    winreg.SetValueEx(clave, "DisplayVersion", 0, winreg.REG_SZ, "0.0.1")
antes = abiertos()
dice = linea()
assert f"actualizado de la 0.0.1 a la {version()}" in dice, dice
esperar(conectada, "Codos abierto tras la línea de PowerShell")
assert not abiertos() & antes
dice = linea()
assert f"tienes la {version()}" in dice, dice
esperar(conectada, "Codos abierto tras repetir la línea")
print("La línea de PowerShell lo pone al día")

# Desinstalar: se va el programa y se quedan los datos.
desinstalador = carpeta / "unins000.exe"
subprocess.run([desinstalador, *CALLADO], timeout=60, check=True)
esperar(lambda: not carpeta.exists(), "carpeta borrada")
assert not abiertos() and not acceso.exists() and valor(FICHA, "DisplayVersion") is None
assert valor(CLAVE_ARRANQUE, NOMBRE_ARRANQUE) is None and valor(CLAVE_PUENTE) is None
assert datos.exists()
print("Desinstala y conserva los datos")

# Si Codos no se cierra porque hay una sesión en marcha, no se toca nada.
ocupada = (
    "import sys; from PySide6.QtWidgets import QApplication, QWidget; app = QApplication([]);"
    f"v = QWidget(); v.setWindowTitle({TITULO!r}); v.winId(); print('ya', flush=True); app.exec()"
)
ventana = subprocess.Popen([sys.executable, "-c", ocupada], stdout=subprocess.PIPE)
ventana.stdout.readline()
assert instalar() != 0
assert ventana.poll() is None and not carpeta.exists()
ventana.kill()
print("Con una sesión en marcha no cambia nada")
