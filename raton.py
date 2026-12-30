import ctypes, sys, tempfile, time
from datetime import datetime, timedelta, UTC
from pathlib import Path
sys.path.insert(0, "tests")
from PySide6.QtWidgets import QApplication
from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); r = RelojSimulado(datetime(2027, 1, 11, 14, 0, tzinfo=UTC)); sis = SistemaFalso(); sis.quieto = timedelta(0)
v = Ventana(Control(Almacen(Path(tempfile.mkdtemp()) / "a.db"), r, lambda: sis.quieto), sistema=sis, edge=EdgeFalso(r.ahora))
v.resize(440, 720); v.move(100, 20); v.show(); v.raise_(); v.activateWindow(); u = ctypes.windll.user32
def espera(s):
    fin = time.monotonic() + s
    while time.monotonic() < fin: app.processEvents(); time.sleep(.01)
def pasar(mins):
    for _ in range(mins * 3): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
def clics(n):
    b = v.marcha.principal; p = b.mapToGlobal(b.rect().center()); e = v.devicePixelRatio(); u.SetCursorPos(int(p.x() * e), int(p.y() * e)); espera(.3)
    for _ in range(n): u.mouse_event(2, 0, 0, 0, 0); espera(.03); u.mouse_event(4, 0, 0, 0, 0); espera(.08)
    espera(.7)
def dice(q): print("ZZ", q, "|", v.marcha.estado.text(), v.marcha.contador.text(), "|", v.marcha.principal.text(), flush=True)
v.control.nueva_asignatura("Fisica"); v.volver(); v.empezar("Fisica", ""); v.temporizador.stop(); espera(.5)
pasar(25); dice("bloque cumplido"); clics(1); dice("un clic en Descansar"); pasar(2); clics(2); dice("doble clic en Volver ya"); clics(1); dice("un clic en Descansar"); pasar(3); dice("se cumple solo"); clics(1); dice("un clic en Seguir")
import os; os._exit(0)
