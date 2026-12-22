"""Dibuja el icono: un cronómetro con cara de concentración, en amarillo y negro.

    python empaquetado/hacer_icono.py

Escribe recursos/icono.png (ventana), recursos/icono_estudio.png (bandeja mientras se
estudia) y empaquetado/icono.ico (ejecutable).
"""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from concentracion.ui.estilo import AMARILLO, RECURSOS, TINTA


def dibujar(lado: int, fondo: str = AMARILLO, tinta: str = TINTA) -> QImage:
    imagen = QImage(lado, lado, QImage.Format.Format_ARGB32)
    imagen.fill(Qt.GlobalColor.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(lado / 100, lado / 100)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(fondo))
    p.drawRoundedRect(QRectF(0, 0, 100, 100), 24, 24)
    p.translate(50, 55)
    p.rotate(-8)
    # Cuerpo, botón y pulsador.
    p.setBrush(QColor(tinta))
    p.drawEllipse(QPointF(0, 0), 30, 30)
    p.drawRoundedRect(QRectF(-9, -43, 18, 8), 4, 4)
    p.save()
    p.rotate(42)
    p.drawRoundedRect(QRectF(-4, -41, 8, 8), 3, 3)
    p.restore()
    # Ojos a media asta y boca pequeña: tranquilo y a lo suyo.
    p.setBrush(QColor(fondo))
    for x in (-10, 10):
        p.drawPie(QRectF(x - 6, -12, 12, 15), 180 * 16, 180 * 16)
    p.drawRoundedRect(QRectF(-4.5, 11, 9, 5), 2.5, 2.5)
    p.end()
    return imagen


if __name__ == "__main__":
    app = QGuiApplication([])
    assert dibujar(256).save(str(RECURSOS / "icono.png"))
    assert dibujar(256, TINTA, AMARILLO).save(str(RECURSOS / "icono_estudio.png"))
    assert dibujar(256).save(str(Path(__file__).parent / "icono.ico"))
