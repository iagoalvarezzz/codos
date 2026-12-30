import ctypes, os, sys, time
from ctypes import wintypes
sys.path.insert(0, "src")
from PySide6.QtCore import QEventLoop, QPoint, QTimer, QEvent, QObject
from PySide6.QtWidgets import QApplication, QMenu
from concentracion.ui.mini import Mini
app = QApplication([]); u = ctypes.windll.user32
class Ojo(QObject):
    def eventFilter(self, o, e):
        if e.type() in (QEvent.Type.Enter, QEvent.Type.Leave, QEvent.Type.MouseMove): vistos.append(e.type().name)
        return False
vistos = []; m = Mini(QMenu()); ojo = Ojo(); m.installEventFilter(ojo); m.poner("Bloque 1", "12:00", True, .5); m.show(); m.colocar(QPoint(600, 400))
def espera(s): l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()
def estado(q):
    p = wintypes.POINT(); u.GetCursorPos(ctypes.byref(p)); print(f"ZZ {q}: cursor {p.x},{p.y} centro {m.centro.toTuple()} encima={m._encima} nuestro={u.WindowFromPoint(p) == int(m.winId())} {vistos[:8]} n={len(vistos)}", flush=True); vistos.clear()
espera(1); estado("al salir")
for q, x, y in (("fuera", 100, 300), ("cifras", 520, 400), ("espiral", 600, 400), ("espiral otra vez", 602, 401), ("fuera", 100, 300), ("directo a la espiral", 600, 400), ("fuera", 100, 300)): u.SetCursorPos(x, y); espera(.4); estado(q)
for q, dx, dy in (("raton relativo", 500, 100), ("un poco mas", 1, 1)): u.mouse_event(1, dx, dy, 0, 0); espera(.4); estado(q)
sys.stdout.flush(); os._exit(0)
