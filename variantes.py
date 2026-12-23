"""La misma muestra con varias formas de dibujar la letra."""
import base64, sys
from PySide6.QtCore import QBuffer, Qt, QRect
from PySide6.QtGui import QFont, QFontDatabase, QImage, QPainter, QColor, QPixmap
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication([]); app.setStyle("Fusion"); escala, fuentes = sys.argv[1], sys.argv[2]
R = "src/concentracion/ui/recursos/"
for f in ((R+"unbounded_black.ttf", R+"inter_medium.ttf") if fuentes == "v" else ("u2.ttf", "i2.ttf")): assert QFontDatabase.addApplicationFont(f) >= 0
F = QFont
def letra(fam, px, peso, esp, hint, estr):
    f = QFont(fam); f.setWeight(peso); f.setPixelSize(px); f.setLetterSpacing(F.SpacingType.PercentageSpacing, esp)
    if fam == "Unbounded": f.setFeature(F.Tag("tnum"), 1)
    f.setHintingPreference(hint); f.setStyleStrategy(estr); return f
class M(QWidget):
    def __init__(s, h, e, fondo="#FFE500", tinta="#0D0D0D"): super().__init__(); s.h, s.e, s.f, s.t = h, e, fondo, tinta; s.resize(420, 190)
    def paintEvent(s, _):
        p = QPainter(s); p.fillRect(s.rect(), QColor(s.f)); p.setPen(QColor(s.t)); U = QFont.Weight.Black
        for y, t, px, esp in ((22, "WEBS BLOQUEADAS · BLOQUE 1", 13, 104), (52, "Ajustes 25 min Práctica", 26, 99), (74, "Empezar Cambiar Descansar Más ajustes", 14, 99)):
            p.setFont(letra("Unbounded", px, U, esp, s.h, s.e)); p.drawText(8, y, t)
        p.setFont(letra("Inter", 15, QFont.Weight.Medium, 100, s.h, s.e)); p.drawText(8, 96, "Terminar antes de tiempo cuesta un minuto y una frase.")
        p.setFont(letra("Unbounded", 80, U, 100, s.h, s.e)); p.drawText(8, 172, "48:29 ae")
D, N, V = F.HintingPreference.PreferDefaultHinting, F.HintingPreference.PreferNoHinting, F.HintingPreference.PreferVerticalHinting
A, G = F.StyleStrategy.PreferDefault, F.StyleStrategy.NoSubpixelAntialias
print("INFO", app.platformName(), app.primaryScreen().devicePixelRatio())
for n, h, e in (("actual", D, A), ("sinajuste", N, A), ("sinajustegris", N, G), ("gris", D, G), ("vertical", V, A)):
    for c, col in (("a", ()), ("n", ("#0D0D0D", "#FFE500"))):
        w = M(h, e, *col); w.show(); app.processEvents(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.ReadWrite); w.grab().save(b, "PNG"); w.hide()
        t = base64.b64encode(bytes(b.data())).decode()
        for i in range(0, len(t), 3000): print(f"IMG|{escala}_{fuentes}_{n}_{c}|{t[i:i+3000]}|")
