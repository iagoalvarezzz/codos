"""Pinta las pantallas con el Windows de verdad y las manda al registro en base64."""
import base64, os, sys, tempfile, pathlib
sys.path.insert(0, "tests")
from datetime import timedelta, datetime, UTC
from PySide6.QtCore import QBuffer, qVersion
from PySide6.QtGui import QFontInfo, QRawFont, QGuiApplication
from PySide6.QtWidgets import QApplication
from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.programas import Programa
from concentracion.ui.estilo import cargar_fuentes, texto, titular
from concentracion.ui.ventana import Ventana
from banco import SistemaFalso, EdgeFalso
app = QApplication([]); app.setStyle("Fusion"); cargar_fuentes(); app.setFont(texto())
s = QGuiApplication.primaryScreen()
print("INFO", qVersion(), app.platformName(), "escala", s.devicePixelRatio(), "dpi", s.logicalDotsPerInch(), QFontInfo(titular(14)).family(), QFontInfo(titular(14)).weight(), QFontInfo(texto()).family(), flush=True)
r = RelojSimulado(datetime(2027,1,11,8,0,tzinfo=UTC)); al = Almacen(pathlib.Path(tempfile.mkdtemp())/"a.db")
sis = SistemaFalso(); sis.quieto = timedelta(0); e = EdgeFalso(r.ahora); v = Ventana(Control(al,r,lambda: sis.quieto),sistema=sis,edge=e); v.resize(440,720); v.show()
def foto(n, w=None):
    for _ in range(5): app.processEvents()
    b = QBuffer(); b.open(QBuffer.OpenModeFlag.ReadWrite); (w or v).grab().save(b, "PNG")
    t = base64.b64encode(bytes(b.data())).decode()
    for i in range(0, len(t), 3000): print(f"IMG|{sys.argv[1]}_{n}|{t[i:i+3000]}|")
    sys.stdout.flush()
c = v.control
for a in ("TFG","Práctica musical","Física"): c.nueva_asignatura(a)
for w in ("youtube.com","instagram.com"): c.poner_web(w)
c.poner_programa(Programa("discord.exe","Discord")); e.conectar()
v.volver(); v.inicio.poner_minutos(240); foto("1inicio")
v.abrir_ajustes(); foto("2ajustes"); v.volver()
v.empezar("Física","Problemas del tema 3"); v.temporizador.stop()
for _ in range(20): r.avanzar(timedelta(seconds=20)); v.marcha.latido()
foto("3bloque"); foto("4mini", v.mini)
v.mini._minimizar(True); foto("5punto", v.mini); v.mini._minimizar(False); v.volver() if False else None
v.inicio.poner_minutos(0); foto("6libre", v.inicio)
