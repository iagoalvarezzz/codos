"""Cerrar programas de verdad. Solo en Windows, con ventanas y tiempo reales:

QT_QPA_PLATFORM=windows pytest tests/test_programas_windows.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

import pytest

if sys.platform != "win32":
    pytest.skip("Solo en Windows", allow_module_level=True)

from PySide6.QtGui import QGuiApplication

from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.programas import Programa, es_del_sistema
from concentracion.dominio.reloj import RelojSistema
from concentracion.sistema import programas
from concentracion.sistema.dll import user32
from concentracion.sistema.windows import SistemaWindows
from concentracion.ui.ventana import Ventana

AQUI = Path(__file__).parent
# Con otro nombre de archivo que el de quien ejecuta las pruebas.
PYTHONW = Path(sys.base_prefix) / "pythonw.exe"
EXE = "pythonw.exe"


@pytest.fixture(autouse=True)
def con_pantalla(qapp):
    if QGuiApplication.platformName() != "windows":
        pytest.skip("El modo sin pantalla de Qt no crea ventanas de Windows")


class Prueba:
    """El programa de prueba en marcha y lo que ha ido apuntando."""

    def __init__(self, registro, al_cerrar):
        self.registro = registro
        orden = [PYTHONW, AQUI / "programa_de_prueba.py", registro, al_cerrar]
        self.proceso = subprocess.Popen(orden)

    def apuntado(self, que):
        if not self.registro.exists():
            return []
        partes = [x.split() for x in self.registro.read_text(encoding="utf-8").splitlines()]
        return [float(cuando) for nombre, cuando in partes if nombre == que]


@pytest.fixture
def abrir(tmp_path):
    abiertos = []

    def abrir(al_cerrar="cierra"):
        prueba = Prueba(tmp_path / f"registro{len(abiertos)}.txt", al_cerrar)
        abiertos.append(prueba.proceso)
        esperar(lambda: visto() and prueba.apuntado("abierto"))
        return prueba

    yield abrir
    for proceso in abiertos:
        proceso.kill()
        proceso.wait()


def esperar(condicion, segundos=20):
    limite = time.monotonic() + segundos
    while not condicion():
        assert time.monotonic() < limite, "No ha pasado a tiempo"
        time.sleep(0.05)


def visto(*escondidos):
    return EXE in {p.exe for p in programas.abiertos(escondidos)}


def test_lo_ve_y_se_cierra_como_con_la_x(abrir):
    prueba = abrir()
    assert Programa(EXE, "Python") in programas.abiertos()
    assert programas.pedir_cierre(EXE)
    assert prueba.proceso.wait(10) == 0  # ha salido él: matarlo daría otro código
    assert len(prueba.apuntado("cierre")) == 1
    assert not visto(EXE)


def test_con_algo_sin_guardar_pregunta_y_se_le_espera(abrir):
    prueba = abrir("pregunta")
    assert programas.pedir_cierre(EXE)
    esperar(lambda: user32.FindWindowW(None, "Sin guardar"))
    pregunta = user32.FindWindowW(None, "Sin guardar")
    for _ in range(3):  # volver a pedirlo ni contesta la pregunta ni abre otra
        assert programas.pedir_cierre(EXE)
        time.sleep(0.5)
    assert user32.FindWindowW(None, "Sin guardar") == pregunta
    assert user32.IsWindowVisible(pregunta)
    assert len(prueba.apuntado("cierre")) == 1
    assert prueba.apuntado("respuesta-Yes") == prueba.apuntado("respuesta-No") == []
    assert prueba.proceso.poll() is None and visto()


def test_escondido_junto_al_reloj(abrir):
    prueba = abrir("se esconde")
    assert programas.pedir_cierre(EXE)
    esperar(lambda: not visto())
    assert prueba.proceso.poll() is None
    assert visto(EXE)  # sin ventana solo se ve si se pregunta por él
    assert programas.forzar_cierre(EXE)
    assert prueba.proceso.wait(10) == 1
    assert not visto(EXE)


def rutas_con_ventana():
    """Todas las de la barra de tareas, incluidas las de Windows."""
    encontradas = []

    @programas.POR_VENTANA
    def apuntar(ventana, _):
        if programas._en_la_barra(ventana):
            encontradas.append(programas._ruta(programas._pid(ventana)))
        return True

    user32.EnumWindows(apuntar, 0)
    return encontradas


def test_lo_que_es_de_windows_ni_se_ve_ni_se_cierra(abrir):
    abrir()
    carpeta = Path(programas.WINDOWS)
    bloc = subprocess.Popen([carpeta / "System32" / "notepad.exe"])
    try:
        # Su ventana está ahí: se deja fuera porque es de Windows, no por no haberla visto.
        esperar(lambda: any(Path(r).name.lower() == "notepad.exe" for r in rutas_con_ventana()))
        vistos = {p.exe for p in programas.abiertos({"notepad.exe", "explorer.exe", "lsass.exe"})}
        assert EXE in vistos
        assert not vistos & {"notepad.exe", "explorer.exe", "lsass.exe"}
        antes = programas._procesos({"explorer.exe", "svchost.exe", "lsass.exe"})
        for exe in ("notepad.exe", "explorer.exe"):
            programas.pedir_cierre(exe)
            programas.forzar_cierre(exe)
        time.sleep(1)
        assert bloc.poll() is None
        assert set(antes) <= set(programas._procesos({"explorer.exe", "svchost.exe", "lsass.exe"}))
    finally:
        bloc.kill()


def test_con_solo_permitidos_no_entra_nada_de_windows():
    """Con esa lista se pide el cierre de todo lo que devuelve `abiertos`."""
    propias = [ruta for _, ruta in programas._ventanas()]
    print("En la barra de tareas:", *rutas_con_ventana(), sep="\n  ")
    print("Se cerrarían:", *propias, sep="\n  ")
    assert not [ruta for ruta in propias if es_del_sistema(ruta, programas.WINDOWS)]


@pytest.fixture
def carpeta_de_todos():
    """La de pytest solo la puede abrir un administrador."""
    carpeta = Path(tempfile.gettempdir()) / f"concentracion-{time.time_ns()}"
    carpeta.mkdir()
    yield carpeta
    shutil.rmtree(carpeta, ignore_errors=True)


def test_no_puede_con_uno_abierto_como_administrador(abrir, carpeta_de_todos):
    """El programa de prueba hereda los permisos de administrador de GitHub Actions."""
    prueba = abrir()
    salida, guion = carpeta_de_todos / "sonda.json", carpeta_de_todos / "sonda.cmd"
    errores = carpeta_de_todos / "errores.txt"
    sonda = AQUI / "sonda_sin_permisos.py"
    guion.write_text(f'@"{sys.executable}" "{sonda}" {EXE} "{salida}" > "{errores}" 2>&1\n')
    # 0x20000 es un usuario normal, como cuando se abre la aplicación con doble clic.
    lanzado = subprocess.run(
        ["runas", "/trustlevel:0x20000", str(guion)], capture_output=True, text=True, timeout=10
    )
    print(lanzado)
    limite = time.monotonic() + 12
    while not salida.exists() and time.monotonic() < limite:
        time.sleep(0.1)
    print(errores.read_text(errors="replace") if errores.exists() else "No ha llegado a empezar")
    resultado = json.loads(salida.read_text(encoding="utf-8"))
    print(resultado)
    if resultado["administrador"]:
        pytest.skip("No se ha podido lanzar sin permisos de administrador")
    assert resultado == {"administrador": False, "visto": True, "pedir": False, "forzar": False}
    assert prueba.proceso.poll() is None and prueba.apuntado("cierre") == []


def test_navegadores_instalados():
    instalados = {p.exe: p.nombre for p in programas.navegadores()}
    print(instalados)
    assert "msedge.exe" not in instalados and "iexplore.exe" not in instalados
    if not {"chrome.exe", "firefox.exe"} & set(instalados):
        pytest.skip("No hay otro navegador")
    assert instalados.get("chrome.exe", "Google Chrome") == "Google Chrome"
    assert instalados.get("firefox.exe", "Firefox") == "Firefox"


def test_cierra_chrome(tmp_path):
    ruta = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    if not ruta.exists():
        pytest.skip("Chrome no está instalado")
    orden = [ruta, f"--user-data-dir={tmp_path}", "--no-first-run", "--no-default-browser-check"]
    chrome = subprocess.Popen([*orden, "about:blank"])
    try:
        esperar(lambda: Programa("chrome.exe", "Google Chrome") in programas.abiertos())
        assert programas.pedir_cierre("chrome.exe")
        assert chrome.wait(6) == 0
        assert "chrome.exe" not in {p.exe for p in programas.abiertos()}
    finally:
        chrome.kill()


def test_aviso_en_dos_segundos_y_cierre_a_los_diez(qtbot, tmp_path, abrir):
    """El criterio de la especificación, con la aplicación, el reloj y Windows de verdad."""
    sistema = SistemaWindows()
    almacen = Almacen(tmp_path / "prueba.db")
    control = Control(almacen, RelojSistema(), sistema.sin_entrada)
    control.poner_programa(Programa(EXE, "Python"))
    ventana = Ventana(control, sistema=sistema)
    qtbot.addWidget(ventana, before_close_func=lambda _: setattr(control, "motor", None))
    ventana.show()
    ventana.empezar("Física", "")
    qtbot.wait(1500)
    assert not ventana.aviso.isVisible()

    prueba = abrir()
    delante = user32.GetForegroundWindow()
    qtbot.waitUntil(ventana.aviso.isVisible, timeout=5000)
    tarda = time.time() - prueba.apuntado("abierto")[0]
    assert user32.GetForegroundWindow() == delante  # no quita el teclado
    inicio = time.time()
    qtbot.waitUntil(lambda: bool(prueba.apuntado("cierre")), timeout=15000)
    espera = prueba.apuntado("cierre")[0] - inicio
    print(f"Aviso a los {tarda:.2f} s y cierre {espera:.2f} s después")
    assert tarda < 2
    assert 9.5 < espera < 12
    qtbot.waitUntil(lambda: not ventana.aviso.isVisible(), timeout=2000)
    assert prueba.proceso.wait(10) == 0
    assert control.intentos_sesion() == {"Python": 1}
    control.archivar(timedelta(0), None)
    ventana._acabar()
    almacen.cerrar()
