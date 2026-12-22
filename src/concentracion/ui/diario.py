"""Diario: la semana de un vistazo y cada día al tocarlo."""

from datetime import date, timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from ..control import Control
from .piezas import Barras, Cifra, cabecera, etiqueta, fila, frase, pagina, parrafo
from .textos import dia_corto, largo


class Diario(QWidget):
    volver = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._dias: list[date] = []
        self._semana: dict[date, dict[str, timedelta]] = {}
        self.titulo = etiqueta()
        self.total = Cifra(maximo=68)
        self.barras = Barras("LMXJVSD")
        self.barras.elegido.connect(self._pintar)
        self._zona = QScrollArea(widgetResizable=True)

        lamina, caja = pagina()
        caja.addLayout(cabecera("Diario", self.volver.emit))
        caja.addSpacing(36)
        caja.addWidget(self.titulo)
        caja.addSpacing(12)
        caja.addWidget(self.total)
        caja.addSpacing(30)
        caja.addWidget(self.barras)
        caja.addSpacing(26)
        caja.addWidget(self._zona, 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        self._dias, self._semana = self._control.semana()
        totales = [sum(self._semana.get(d, {}).values(), timedelta(0)) for d in self._dias]
        self.barras.poner(
            [t.total_seconds() for t in totales],
            [f"{dia_corto(d)}: {largo(t)}" for d, t in zip(self._dias, totales, strict=True)],
            self._dias.index(self._control.hoy()),
        )
        self._pintar(None)

    def lineas(self) -> list[tuple[str, str]]:
        """Asignaturas de lo elegido, de más a menos tiempo."""
        elegido = self.barras.seleccion
        dias = self._dias if elegido is None else [self._dias[elegido]]
        suma: dict[str, timedelta] = {}
        for dia in dias:
            for nombre, tiempo in self._semana.get(dia, {}).items():
                suma[nombre] = suma.get(nombre, timedelta(0)) + tiempo
        orden = sorted(suma.items(), key=lambda par: (-par[1], par[0].casefold()))
        return [(nombre, largo(tiempo)) for nombre, tiempo in orden]

    def _pintar(self, elegido: int | None) -> None:
        dias = self._dias if elegido is None else [self._dias[elegido]]
        total = sum((t for d in dias for t in self._semana.get(d, {}).values()), timedelta(0))
        rotulo = "Esta semana" if elegido is None else dia_corto(self._dias[elegido])
        self.titulo.setText(rotulo.upper())
        self.total.setText(largo(total))
        lista = QWidget()
        caja = QVBoxLayout(lista)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(12)
        lineas = self.lineas()
        for nombre, tiempo in lineas:
            valor = frase(tiempo)
            valor.setWordWrap(False)
            linea = fila(frase(nombre), valor)
            linea.setStretch(0, 1)
            caja.addLayout(linea)
        if not lineas:
            caja.addWidget(parrafo("Aquí aparecerá lo que estudies."))
        caja.addStretch(1)
        self._zona.setWidget(lista)
