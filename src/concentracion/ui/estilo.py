"""Amarillo y negro, sin más: el lenguaje visual de weiki-weiki."""

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

AMARILLO = "#FFE500"
TINTA = "#0D0D0D"
RECURSOS = Path(__file__).parent / "recursos"


def cargar_fuentes() -> None:
    for archivo in ("unbounded_black.ttf", "inter_medium.ttf"):
        if QFontDatabase.addApplicationFont(str(RECURSOS / archivo)) < 0:
            raise RuntimeError(f"No se pudo cargar la tipografía {archivo}")


def _fuente(familia: str, peso: QFont.Weight, px: int) -> QFont:
    fuente = QFont(familia)
    fuente.setWeight(peso)
    fuente.setPixelSize(px)
    # Sin esto, Windows encaja cada letra en píxeles enteros: con la pantalla al 125 o al
    # 150 % las curvas salen cortadas por arriba y por abajo, y al 100 % mal espaciadas.
    fuente.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return fuente


def titular(px: int, espaciado: float = 96) -> QFont:
    """Unbounded Black: cifras, títulos y botones."""
    fuente = _fuente("Unbounded", QFont.Weight.Black, px)
    fuente.setLetterSpacing(QFont.SpacingType.PercentageSpacing, espaciado)
    # Cifras del mismo ancho, para que el contador no baile cada segundo.
    fuente.setFeature(QFont.Tag("tnum"), 1)
    return fuente


def texto(px: int = 15) -> QFont:
    """Inter Medium: explicaciones."""
    return _fuente("Inter", QFont.Weight.Medium, px)


def mezcla(fondo: str, tinta: str, parte: float) -> str:
    a, b = QColor(fondo), QColor(tinta)
    canales = zip(a.getRgb()[:3], b.getRgb()[:3], strict=True)
    return QColor(*(round(x + (y - x) * parte) for x, y in canales)).name()


def hoja(fondo: str = AMARILLO, tinta: str = TINTA) -> str:
    apagado = mezcla(fondo, tinta, 0.45)
    velo = mezcla(fondo, tinta, 0.12)
    realce = mezcla(tinta, fondo, 0.3)
    return f"""
    QWidget {{ background: {fondo}; color: {tinta}; }}
    QPushButton {{ border: 3px solid {tinta}; padding: 0 16px; }}
    QPushButton:hover {{ background: {velo}; }}
    QPushButton:focus {{ background: {mezcla(fondo, tinta, 0.25)}; }}
    QPushButton[macizo="true"], QPushButton:checked {{ background: {tinta}; color: {fondo}; }}
    QPushButton[macizo="true"]:hover {{ background: {mezcla(tinta, fondo, 0.15)}; }}
    QPushButton[macizo="true"]:focus, QPushButton:checked:focus {{ background: {realce}; }}
    QPushButton:disabled {{ border-color: {apagado}; color: {apagado}; }}
    QPushButton[macizo="true"]:disabled {{ background: {apagado}; color: {fondo}; }}
    QLineEdit {{
        border: 0; border-bottom: 2px solid {tinta}; padding: 12px 0 6px 0;
        placeholder-text-color: {mezcla(fondo, tinta, 0.6)};
        selection-background-color: {tinta}; selection-color: {fondo};
    }}
    QLineEdit[cifra="true"] {{ padding: 0; }}
    QScrollArea {{ border: 0; }}
    QScrollBar:vertical {{ width: 16px; background: transparent; }}
    QScrollBar::handle:vertical {{ 
        background: {tinta}; border-radius: 4px; min-height: 30px; margin-left: 8px;
    }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QMessageBox QPushButton {{ min-height: 34px; border-radius: 20px; }}
    QMenu {{ border: 3px solid {tinta}; padding: 6px; }}
    QMenu::item {{ padding: 6px 14px; }}
    QMenu::item:selected {{ background: {tinta}; color: {fondo}; }}
    QToolTip {{ background: {TINTA}; color: {AMARILLO}; border: 0; padding: 5px; }}
    """
