"""Abre el instalador como lo haría una persona, sin pulsar nada, y fotografía la pantalla."""
import base64, subprocess, sys, time, hashlib
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication([])
pantalla = app.primaryScreen()
def foto(nombre):
    caja = QByteArray(); b = QBuffer(caja); b.open(QIODevice.OpenModeFlag.WriteOnly)
    im = pantalla.grabWindow(0).toImage(); im.save(b, "PNG")
    t = base64.b64encode(bytes(caja)).decode()
    for i in range(0, len(t), 6000): print(f"IMG|{nombre}|{t[i:i+6000]}|", flush=True)
def lanzar(nombre, tope, cada, *orden):
    t0 = time.monotonic(); p = subprocess.Popen([sys.argv[1], *orden]); n = 0; ultimo = None
    while p.poll() is None and time.monotonic() - t0 < tope:
        app.processEvents()
        im = pantalla.grabWindow(0).toImage(); h = hashlib.md5(bytes(im.constBits())).hexdigest()
        if h != ultimo and time.monotonic() - t0 > n * cada: foto(f"{nombre}{n}"); n += 1
        ultimo = h; time.sleep(.05)
    print(f"ZZ {nombre}: codigo {p.poll()} en {time.monotonic() - t0:.1f} s", flush=True)
    return p
def callar(): subprocess.run(["taskkill", "/F", "/IM", "Codos.exe"], capture_output=True)
lanzar("mano", 40, 2, "/SILENT"); time.sleep(4); foto("mano_fin")
lanzar("otravez", 40, 5, "/SILENT")
time.sleep(3); callar(); time.sleep(1)
v = QWidget(); v.setWindowTitle("Concentracion.Receptor"); v.winId()
p = lanzar("ocupado", 9, 4, "/SILENT"); foto("ocupado_fin"); subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
