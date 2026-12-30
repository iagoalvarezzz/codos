import base64, ctypes, os, sys, tempfile, time
from datetime import datetime, timedelta, UTC
from pathlib import Path
E = float(sys.argv[1]); os.environ["QT_SCALE_FACTOR"] = str(E); sys.path.insert(0, "tests")
from PySide6.QtCore import QBuffer, QEventLoop, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget
from concentracion.control import Control, MINI
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.ui.estilo import cargar_fuentes, TINTA
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); cargar_fuentes(); r = RelojSimulado(datetime(2027, 1, 11, 14, 0, tzinfo=UTC)); sis = SistemaFalso(); sis.quieto = timedelta(0)
c = Control(Almacen(Path(tempfile.mkdtemp()) / "a.db"), r, lambda: sis.quieto)
v = Ventana(c, sistema=sis, edge=EdgeFalso(r.ahora)); v.hay_bandeja = True; v.show(); u = ctypes.windll.user32; tiras = []; D, F, R = MINI
def espera(s): l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()
def pon(*p):
    for k in MINI:
        if c.del_mini(k) != (k in p): c.alternar_del_mini(k)
    v._cambiar_mini(); v._sincronizar(); espera(.4)
P = app.primaryScreen(); PX, PY = u.GetSystemMetrics(0), u.GetSystemMetrics(1); Z = P.availableGeometry(); print("ZZ pantalla", PX, PY, Z.getRect(), P.geometry().getRect(), "dpr", P.devicePixelRatio())
W, H = round(200 * E), round(210 * E)
def foto(dx, dy):  # junto a esa esquina, con la barra de tareas
    g = P.grabWindow(0).toImage(); y0 = min(round((Z.y() + Z.height() + 20) * E), PY) - H if dy < 0 else 0
    tiras.append(g.copy(PX - W if dx < 0 else 0, y0, W, H)); return g
def raton(x, y): u.SetCursorPos(round(x * E), round(y * E))
def coge(): m = v.mini.centro; raton(m.x(), m.y()); espera(.05); u.mouse_event(2, 0, 0, 0, 0); espera(.05); return m.x(), m.y()
def suelta(): u.mouse_event(4, 0, 0, 0, 0); espera(.9)
def mueve(a, b, t, paso=.008):
    ini = time.monotonic()
    while (p := (time.monotonic() - ini) / t) < 1: raton(a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p); espera(paso)
    raton(*b); espera(.02)
fondo = QWidget(); fondo.setStyleSheet("background:#2f7f86"); fondo.showFullScreen(); espera(.3)
v.control.nueva_asignatura("Fisica"); v.volver(); v.empezar("Fisica", ""); v.temporizador.stop(); v.close(); espera(.5)
for _ in range(36): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
# Lo que tarda cada cosa mientras se arrastra
from concentracion.ui import mini as M
pint, vez, salto = [], [], []; op, og, omv = M.MiniDibujo.paintEvent, M.MiniDibujo._mover_goma, M.MiniDibujo._mover
def cron(lista, f):
    def g(*a, **k): t = time.perf_counter(); x = f(*a, **k); lista.append(1000 * (time.perf_counter() - t)); return x
    return g
M.MiniDibujo.paintEvent = cron(pint, op); M.MiniDibujo._mover = cron(salto, omv)
ult = [0]
def goma(self):
    t = time.perf_counter(); ult[0] and t - ult[0] < .2 and vez.append(1000 * (t - ult[0])); ult[0] = t; og(self)
M.MiniDibujo._mover_goma = goma
def res(n, l): l = sorted(l); l and print(f"ZZ {n}: n={len(l)} mediana={l[len(l)//2]:.1f} p95={l[int(len(l)*.95)]:.1f} max={l[-1]:.1f} ms", flush=True)
def borde(dx, dy, alto):
    x = Z.x() + (Z.width() if dx < 0 else 0); y = Z.y() + (Z.height() if dy < 0 else 0); g = P.grabWindow(0).toImage(); mal = 0
    X, Y = (PX - 1 if dx < 0 else 0), (round(y * E) - 1 if dy < 0 else 0)
    for i in range(round(138 * E)): mal += g.pixelColor(X + dx * i, Y).name() != TINTA.lower()
    for i in range(round((alto - 2) * E)): mal += g.pixelColor(X, Y + dy * i).name() != TINTA.lower()
    print("ZZ esquina", dx, dy, "pixeles que no son del color:", mal, flush=True)
for p, alto in (((D, F), 140), ((D, F, R), 164)):
    pon(*p); m = v.mini; m.colocar(Z.center()); espera(.1)
    BR = Z.x() + Z.width() - 70, Z.y() + Z.height() - alto + 70
    a = coge(); cpu, t = time.process_time(), time.monotonic()
    mueve(a, (BR[0] - 45, BR[1] - 45), .5); espera(.25); foto(-1, -1)
    raton(BR[0] - 25, BR[1] - 25)
    for q in (.03, .05, .06): espera(q); foto(-1, -1)
    espera(.8); suelta(); foto(-1, -1); print(f"ZZ gasto arrastrando: {100 * (time.process_time() - cpu) / (time.monotonic() - t):.1f} %"); borde(-1, -1, alto)
    a = coge(); mueve(a, (BR[0] - 68, BR[1] - 68), .4); espera(.5); foto(-1, -1); mueve((BR[0] - 68, BR[1] - 68), (110, 110), .5); espera(.3); foto(1, 1); mueve((110, 110), (85, 85), .2); espera(.7); suelta(); foto(1, 1); borde(1, 1, alto)
pon(D, R); v.mini.colocar(Z.bottomRight()); espera(.3); foto(-1, -1)
c.marcha if hasattr(c, "marcha") else 0
pon(D, F); m = v.mini; espera(.5)
if E == 1:
    a, t = time.process_time(), time.monotonic(); espera(6); print(f"ZZ enganchado y quieto: {100 * (time.process_time() - a) / (time.monotonic() - t):.2f} % de un nucleo")
res("pintar", pint); res("entre pasos de la goma", vez); res("mover y repintar", salto)
n = 6; f = -(-len(tiras) // n); h = QPixmap(n * (W + 4), f * (H + 4)); h.fill("gray"); q = QPainter(h)
for i, t in enumerate(tiras): t.setDevicePixelRatio(1); q.drawImage(i % n * (W + 4), i // n * (H + 4), t)
q.end(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); h.save(b, "PNG"); d = base64.b64encode(bytes(b.data())).decode()
for i in range(0, len(d), 3000): print(f"IMG|e{round(100 * E)}|{d[i:i+3000]}|")
sys.stdout.flush(); os._exit(0)
