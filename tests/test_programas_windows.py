"""Cerrar programas de verdad. Solo en Windows, con ventanas y tiempo reales:

QT_QPA_PLATFORM=windows pytest tests/test_programas_windows.py
"""

import json
import subprocess
import sys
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
from concentracion.sistema.dll import kernel32, user32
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
    assert len(prueba.apuntado("cierre")) == 1 and not prueba.apuntado("respuesta")
    assert prueba.proceso.poll() is None and visto()
    # Sin ese cuidado, el programa sí habría vuelto a preguntar.
    user32.PostMessageW(user32.FindWindowW(None, "Programa de prueba"), programas.WM_CLOSE, 0, 0)
    esperar(lambda: len(prueba.apuntado("cierre")) == 2)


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


def test_lo_que_es_de_windows_ni_se_ve_ni_se_cierra(abrir, monkeypatch):
    abrir()
    carpeta = Path(programas.WINDOWS)
    bloc = subprocess.Popen([carpeta / "System32" / "notepad.exe"])
    try:
        # Su ventana está ahí: se deja fuera porque es de Windows, no por no haberla visto.
        esperar(lambda: any(Path(r).name.lower() == "notepad.exe" for r in rutas_con_ventana()))
        vistos = {p.exe for p in programas.abiertos({"notepad.exe", "explorer.exe", "lsass.exe"})}
        assert EXE in vistos
        assert not vistos & {"notepad.exe", "explorer.exe", "lsass.exe"}
        # Las dos llamadas que cierran algo no llegan a hacerse. Mirar si siguen vivos no basta
        # con los servicios: Windows los termina solo cuando no los necesita.
        with monkeypatch.context() as espia:
            llamadas = []
            espia.setattr(user32, "PostMessageW", lambda *_: llamadas.append("pedir") or 1)
            espia.setattr(kernel32, "TerminateProcess", lambda *_: llamadas.append("forzar") or 1)
            for exe in ("notepad.exe", "explorer.exe", "svchost.exe"):
                assert programas._procesos({exe})
                programas.pedir_cierre(exe)
                programas.forzar_cierre(exe)
            assert llamadas == []
            programas.pedir_cierre(EXE)
            programas.forzar_cierre(EXE)
            assert llamadas == ["pedir", "forzar"]
        # Y ahora de verdad.
        antes = programas._procesos({"explorer.exe"})
        for exe in ("notepad.exe", "explorer.exe"):
            programas.pedir_cierre(exe)
            programas.forzar_cierre(exe)
        time.sleep(1)
        assert bloc.poll() is None
        assert set(antes) <= set(programas._procesos({"explorer.exe"}))
    finally:
        bloc.kill()


def test_con_solo_permitidos_no_entra_nada_de_windows():
    """Con esa lista se pide el cierre de todo lo que devuelve `abiertos`."""
    propias = [ruta for _, ruta in programas._ventanas()]
    print("En la barra de tareas:", *rutas_con_ventana(), sep="\n  ")
    print("Se cerrarían:", *propias, sep="\n  ")
    assert not [ruta for ruta in propias if es_del_sistema(ruta, programas.WINDOWS)]


def test_no_se_puede_pedir_a_uno_abierto_como_administrador(abrir):
    """El programa de prueba hereda los permisos de administrador de GitHub Actions."""
    prueba = abrir()
    orden = [sys.executable, AQUI / "sonda_sin_permisos.py", EXE]
    sonda = subprocess.run(orden, capture_output=True, text=True, timeout=15)
    print(sonda)
    # Lo ve, pero Windows no deja pedirle el cierre, y la aplicación se entera.
    assert json.loads(sonda.stdout) == [True, False]
    time.sleep(0.5)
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
        # La primera vez que se abre en una máquina recién creada puede tardar mucho.
        esperar(lambda: Programa("chrome.exe", "Google Chrome") in programas.abiertos(), 60)
        assert programas.pedir_cierre("chrome.exe")
        assert chrome.wait(20) == 0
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
