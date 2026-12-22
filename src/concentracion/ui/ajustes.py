"""Ajustes: valores que se guardan al tocarlos."""

from dataclasses import replace
from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..control import Control
from ..sistema.base import Sistema
from .piezas import (
    Pasos,
    boton,
    cabecera,
    desplazable,
    etiqueta,
    fila,
    frase,
    pagina,
)
from .programas import resumen
from .textos import largo
from .webs import cuantas

MINUTOS = {
    "bloque": ("Bloque", [1, *range(5, 181, 5)]),
    "descanso": ("Descanso", [*range(1, 31)]),
    "descanso_largo": ("Descanso largo", [*range(5, 61, 5)]),
    "aviso_extra_cada": ("Aviso en tiempo extra", [*range(5, 121, 5)]),
}


class Ajustes(QWidget):
    volver = Signal()
    webs = Signal()
    programas = Signal()

    def __init__(self, control: Control, sistema: Sistema) -> None:
        super().__init__()
        self._control = control
        self._sistema = sistema
        self.pasos: dict[str, Pasos] = {}
        self.valores: dict[str, QLabel] = {}

        contenido = QWidget()
        caja = QVBoxLayout(contenido)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(0)
        if sistema.hay_edge:
            self.valores["webs"] = frase(px=26)
            abrir_webs = boton("Cambiar", self.webs.emit, alto=40)
            self._linea(caja, "webs", "Webs bloqueadas", abrir_webs)
        if sistema.hay_programas:
            self.valores["programas"] = frase(px=26)
            abrir_programas = boton("Cambiar", self.programas.emit, alto=40)
            self._linea(caja, "programas", "Programas", abrir_programas)
        for clave, (titulo, valores) in MINUTOS.items():
            self._linea_pasos(caja, clave, titulo, valores)
        self._linea_pasos(caja, "bloques_por_ciclo", "Descanso largo cada", [*range(1, 13)])
        self.arranque = boton("", self._alternar_arranque, alto=40)
        if sistema.hay_arranque:
            self.valores["arranque"] = frase(px=20)
            self._linea(caja, "arranque", "Abrir con Windows", self.arranque)
            self._pintar_arranque()
        caja.addStretch(1)

        lamina, marco = pagina()
        marco.addLayout(cabecera("Ajustes", self.volver.emit))
        marco.addSpacing(12)
        marco.addWidget(desplazable(contenido), 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        if "webs" in self.valores:
            self.valores["webs"].setText(cuantas(len(self._control.webs)))
        if "programas" in self.valores:
            self.valores["programas"].setText(resumen(self._control.reglas))

    def _linea(self, caja: QVBoxLayout, clave: str, titulo: str, pieza: QWidget) -> None:
        texto = QVBoxLayout()
        texto.setSpacing(4)
        texto.addWidget(etiqueta(titulo))
        texto.addWidget(self.valores[clave])
        linea = fila()
        linea.addLayout(texto, 1)
        linea.addWidget(pieza)
        caja.addSpacing(22)
        caja.addLayout(linea)

    # Duraciones

    def _linea_pasos(self, caja: QVBoxLayout, clave: str, titulo: str, valores: list[int]) -> None:
        self.valores[clave] = frase(px=26)
        self.pasos[clave] = Pasos(valores, self._leer(clave))
        self.pasos[clave].cambiado.connect(lambda valor: self._cambiar(clave, valor))
        self._pintar(clave)
        self._linea(caja, clave, titulo, self.pasos[clave])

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

    # Arranque

    def _alternar_arranque(self) -> None:
        self._sistema.poner_arranque(not self._sistema.arranca_con_windows())
        self._pintar_arranque()

    def _pintar_arranque(self) -> None:
        activo = self._sistema.arranca_con_windows()
        self.valores["arranque"].setText("Sí" if activo else "No")
        self.arranque.setText("Quitar" if activo else "Activar")
