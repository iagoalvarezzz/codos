"""Ajustes: cinco valores que se guardan al tocarlos."""

from dataclasses import replace
from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..control import Control
from .piezas import Pasos, cabecera, etiqueta, fila, frase, pagina
from .textos import largo

MINUTOS = {
    "bloque": ("Bloque", [1, *range(5, 181, 5)]),
    "descanso": ("Descanso", [*range(1, 31)]),
    "descanso_largo": ("Descanso largo", [*range(5, 61, 5)]),
    "aviso_extra_cada": ("Aviso en tiempo extra", [*range(5, 121, 5)]),
}


class Ajustes(QWidget):
    volver = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self.pasos: dict[str, Pasos] = {}
        self.valores: dict[str, QLabel] = {}
        lamina, caja = pagina()
        caja.addLayout(cabecera("Ajustes", self.volver.emit))
        caja.addSpacing(20)
        for clave, (titulo, valores) in MINUTOS.items():
            self._linea(caja, clave, titulo, valores)
        self._linea(caja, "bloques_por_ciclo", "Descanso largo cada", [*range(1, 13)])
        caja.addStretch(1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def _linea(self, caja: QVBoxLayout, clave: str, titulo: str, valores: list[int]) -> None:
        self.valores[clave] = frase(px=26)
        self.pasos[clave] = Pasos(valores, self._leer(clave))
        self.pasos[clave].cambiado.connect(lambda valor: self._cambiar(clave, valor))
        self._pintar(clave)
        texto = QVBoxLayout()
        texto.setSpacing(4)
        texto.addWidget(etiqueta(titulo))
        texto.addWidget(self.valores[clave])
        linea = fila()
        linea.addLayout(texto, 1)
        linea.addWidget(self.pasos[clave])
        caja.addSpacing(26)
        caja.addLayout(linea)

    def _leer(self, clave: str) -> int:
        valor = getattr(self._control.config, clave)
        return valor if isinstance(valor, int) else round(valor.total_seconds() / 60)

    def _cambiar(self, clave: str, valor: int) -> None:
        nuevo = valor if clave == "bloques_por_ciclo" else timedelta(minutes=valor)
        self._control.cambiar_config(replace(self._control.config, **{clave: nuevo}))
        self._pintar(clave)

    def _pintar(self, clave: str) -> None:
        valor = self._leer(clave)
        if clave == "bloques_por_ciclo":
            contenido = "1 bloque" if valor == 1 else f"{valor} bloques"
        else:
            contenido = largo(timedelta(minutes=valor))
        self.valores[clave].setText(contenido)
