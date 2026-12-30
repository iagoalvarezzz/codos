import base64, ctypes, os, sys, tempfile, time
from datetime import datetime, timedelta, UTC
from pathlib import Path
sys.path.insert(0, "tests")
from PySide6.QtCore import QBuffer, QPoint
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); r = RelojSimulado(datetime(2027, 1, 11, 14, 0, tzinfo=UTC)); sis = SistemaFalso(); sis.quieto = timedelta(0)
v = Ventana(Control(Almacen(Path(tempfile.mkdtemp()) / "a.db"), r, lambda: sis.quieto), sistema=sis, edge=EdgeFalso(r.ahora))
v.hay_bandeja = True; v.show(); u = ctypes.windll.user32; tiras = []
def espera(s):
    fin = time.monotonic() + s
    while time.monotonic() < fin: app.processEvents(); time.sleep(.004)
def pasar(mins):
    for _ in range(mins * 3): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
def foto(): c = v.mini.centro; tiras.append(app.primaryScreen().grabWindow(0, max(0, c.x() - 160), c.y() - 40, 340, 80))
def clic():
    p = v.mini.centro; e = v.mini.devicePixelRatio(); u.SetCursorPos(int(p.x() * e), int(p.y() * e)); u.mouse_event(2, 0, 0, 0, 0); espera(.03); u.mouse_event(4, 0, 0, 0, 0)
v.control.nueva_asignatura("Fisica"); v.volver(); v.empezar("Fisica", ""); v.temporizador.stop(); v.close(); pasar(7); espera(.4)
for x, y in ((500, 200), (0, 400), (5000, 5000)):
    if v.mini.plegado is False: clic(); espera(.4)
    v.mini.colocar(QPoint(min(x, 1000), min(y, 740))); espera(.2); foto(); print("ZZ plegado", v.mini.centro.toTuple(), flush=True)
    clic()
    for _ in range(3): espera(.045); foto()
    espera(.4); foto(); print("ZZ desplegado", v.mini.centro.toTuple(), "izquierda" if v.mini.a_la_izquierda else "derecha", flush=True)
pasar(20); espera(.2); foto(); v.marcha.hacer_principal(); pasar(2); espera(.2); foto()
print("ZZ dpr", v.mini.devicePixelRatio(), "pantalla", app.primaryScreen().size().toTuple())
h = QPixmap(1040, 90 * ((len(tiras) + 2) // 3)); h.fill("gray"); q = QPainter(h)
for i, t in enumerate(tiras): q.drawPixmap(i % 3 * 347, i // 3 * 90, t)
q.end(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); h.save(b, "PNG"); d = base64.b64encode(bytes(b.data())).decode()
for i in range(0, len(d), 3000): print(f"IMG|minis|{d[i:i+3000]}|")
sys.stdout.flush(); os._exit(0)
