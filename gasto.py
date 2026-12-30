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
from concentracion.ui.estilo import cargar_fuentes
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); cargar_fuentes(); r = RelojSimulado(datetime(2027, 1, 11, 14, 0, tzinfo=UTC)); sis = SistemaFalso(); sis.quieto = timedelta(0)
v = Ventana(Control(Almacen(Path(tempfile.mkdtemp()) / "a.db"), r, lambda: sis.quieto), sistema=sis, edge=EdgeFalso(r.ahora))
v.hay_bandeja = True; v.show(); u = ctypes.windll.user32; tiras = []
def espera(s): QTimerFin = time.monotonic() + s; from PySide6.QtCore import QEventLoop, QTimer; l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()
def pasar(mins):
    for _ in range(mins * 3): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
def foto(): c = v.mini.centro; tiras.append(app.primaryScreen().grabWindow(0, c.x() - 155, c.y() - 34, 200, 68))
def gasto(q): a, t = time.process_time(), time.monotonic(); espera(8); print(f"ZZ {q}: {100 * (time.process_time() - a) / (time.monotonic() - t):.2f} % de un nucleo", flush=True)
def raton(d): c = v.mini.centro; u.SetCursorPos(c.x() + d, c.y())
v.control.nueva_asignatura("Fisica"); v.volver(); v.empezar("Fisica", ""); v.temporizador.stop(); v.close(); v.mini.colocar(QPoint(960, 690)); raton(-500)
espera(.5); foto(); v.mini.plegar(True); espera(.4); foto(); pasar(12); espera(.3); foto(); gasto("plegado, bloque")
v.hide(); v.mini._pulso.stop(); gasto("sin espiral"); v.mini._pulso.start()
pasar(14); espera(3); [(espera(1.5), foto()) for _ in range(5)]; gasto("plegado, tiempo extra")
v.mini.plegar(False); espera(.5); foto(); raton(0); espera(.4); foto(); raton(-500); espera(.3); gasto("desplegado, tiempo extra")
v.marcha.hacer_principal(); pasar(2); espera(1.5); foto(); v.mini.plegar(True); espera(.4); foto()
h = QPixmap(1030, 74 * ((len(tiras) + 4) // 5)); h.fill("gray"); q = QPainter(h)
for i, t in enumerate(tiras): q.drawPixmap(i % 5 * 206, i // 5 * 74, t)
q.end(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); h.save(b, "PNG"); d = base64.b64encode(bytes(b.data())).decode()
for i in range(0, len(d), 3000): print(f"IMG|espiral|{d[i:i+3000]}|")
sys.stdout.flush(); os._exit(0)
