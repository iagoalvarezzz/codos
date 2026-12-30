import base64, ctypes, os, sys, tempfile, time
from datetime import datetime, timedelta, UTC
from pathlib import Path
E = float(sys.argv[1]); os.environ["QT_SCALE_FACTOR"] = str(E); sys.path.insert(0, "tests")
from PySide6.QtCore import QBuffer, QEventLoop, QPoint, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.ui.estilo import cargar_fuentes
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); cargar_fuentes(); r = RelojSimulado(datetime(2027, 1, 11, 14, 0, tzinfo=UTC)); sis = SistemaFalso(); sis.quieto = timedelta(0)
c = Control(Almacen(Path(tempfile.mkdtemp()) / "a.db"), r, lambda: sis.quieto); c.guardar_preferencia("mini_dibujo", "1")
v = Ventana(c, sistema=sis, edge=EdgeFalso(r.ahora)); v.hay_bandeja = True; v.show(); u = ctypes.windll.user32; tiras = []
def espera(s): l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()
def pasar(mins):
    for _ in range(mins * 3): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
def foto(): g = v.mini.geometry(); tiras.append(app.primaryScreen().grabWindow(0, g.x() - 4, g.y() - 4, 148, 172))
def gasto(q):
    if E == 1: a, t = time.process_time(), time.monotonic(); espera(6); print(f"ZZ {q}: {100 * (time.process_time() - a) / (time.monotonic() - t):.2f} % de un nucleo", flush=True)
v.control.nueva_asignatura("Fisica"); v.volver(); v.empezar("Fisica", ""); v.temporizador.stop(); v.close(); u.SetCursorPos(5, 5)
espera(.5); foto(); v.mini.plegar(True); espera(.4); foto(); pasar(12); espera(.3); foto(); gasto("solo el dibujo, bloque"); v.mini.plegar(False); espera(.4); foto()
pasar(14); espera(3); foto(); espera(2); foto(); gasto("con tiempo, extra"); v.mini.plegar(True); espera(.4); foto(); gasto("solo el dibujo, extra")
v.marcha.hacer_principal(); pasar(2); espera(1.5); foto(); v.mini.plegar(False); espera(.4); foto(); pasar(80); foto()
W, H = round(152 * E), round(176 * E); h = QPixmap(5 * W, 2 * H); h.fill("gray"); q = QPainter(h)
for i, t in enumerate(tiras): t.setDevicePixelRatio(1); q.drawPixmap(i % 5 * W, i // 5 * H, t)
q.end(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); h.save(b, "PNG"); d = base64.b64encode(bytes(b.data())).decode()
for i in range(0, len(d), 3000): print(f"IMG|e{round(100 * E)}|{d[i:i+3000]}|")
sys.stdout.flush(); os._exit(0)
