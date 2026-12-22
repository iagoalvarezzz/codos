"""Cierre de la sesión: cuánto has estudiado y si has hecho lo previsto."""

from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..datos.almacen import Resultado
from .piezas import Cifra, Pasos, boton, etiqueta, fila, frase, pagina
from .textos import largo


class Cierre(QWidget):
    guardar = Signal(object, object)

    def __init__(self) -> None:
        super().__init__()
        self._total = timedelta(0)
        self.total = Cifra(maximo=68)
        self.descuento = frase()
        self.pregunta = frase(px=18)
        self.boton_guardar = boton("Guardar", lambda: self._guardar(None), macizo=True, alto=64)
        self.respuestas = {
            Resultado.CONSEGUIDO: boton("Sí", macizo=True, alto=64),
            Resultado.A_MEDIAS: boton("A medias", alto=64),
            Resultado.NO_CONSEGUIDO: boton("No", alto=64),
        }
        for resultado, pieza in self.respuestas.items():
            pieza.clicked.connect(lambda _=False, r=resultado: self._guardar(r))

        lamina, caja = pagina()
        caja.addSpacing(40)
        caja.addWidget(etiqueta("Has estudiado"))
        caja.addSpacing(12)
        caja.addWidget(self.total)
        caja.addSpacing(34)
        self.pasos = Pasos([0], 0)
        self.pasos.cambiado.connect(lambda _: self._pintar())
        linea = fila(self.descuento, self.pasos)
        linea.setStretch(0, 1)
        caja.addLayout(linea)
        caja.addStretch(1)
        caja.addWidget(self.pregunta)
        caja.addSpacing(16)
        caja.addLayout(fila(*self.respuestas.values()))
        caja.addWidget(self.boton_guardar)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self, total: timedelta, objetivo: str) -> None:
        self._total = total
        minutos = int(total.total_seconds() // 60)
        self.pasos.poner(0, [*range(0, minutos, 5), minutos])
        self.pregunta.setText(f"¿Has hecho «{objetivo}»?")
        self.pregunta.setVisible(bool(objetivo))
        for pieza in self.respuestas.values():
            pieza.setVisible(bool(objetivo))
        self.boton_guardar.setVisible(not objetivo)
        self._pintar()

    @property
    def recorte(self) -> timedelta:
        return timedelta(minutes=self.pasos.valor)

    def _pintar(self) -> None:
        self.total.setText(largo(self._total - self.recorte))
        self.descuento.setText(
            f"Quitas los últimos {largo(self.recorte)}"
            if self.recorte
            else "Quitar minutos del final"
        )

    def _guardar(self, resultado: Resultado | None) -> None:
        self.guardar.emit(self.recorte, resultado)
