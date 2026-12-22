"""Diario: la semana de un vistazo y cada día al tocarlo."""

from collections import Counter
from datetime import date, timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..control import Control
from ..dominio.bloqueo import mostrar_web
from .piezas import (
    Barras,
    Cifra,
    Pasos,
    cabecera,
    desplazable,
    etiqueta,
    fila,
    frase,
    pagina,
    parrafo,
)
from .textos import dia_corto, largo, semana_corta


class Diario(QWidget):
    volver = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._dias: list[date] = []
        self._semana: dict[date, dict[str, timedelta]] = {}
        self._intentos: dict[date, Counter[str]] = {}
        self.titulo = etiqueta()
        self.semanas = Pasos([0], 0, ("‹", "›"), ("Semana anterior", "Semana siguiente"))
        self.semanas.cambiado.connect(lambda _: self._leer())
        self.total = Cifra(maximo=68)
        self.barras = Barras("LMXJVSD")
        self.barras.elegido.connect(self._pintar)
        self._zona = desplazable(QWidget())

        lamina, caja = pagina()
        caja.addLayout(cabecera("Diario", self.volver.emit))
        caja.addSpacing(26)
        caja.addLayout(fila(self.titulo, None, self.semanas))
        caja.addSpacing(6)
        caja.addWidget(self.total)
        caja.addSpacing(22)
        caja.addWidget(self.barras)
        caja.addSpacing(26)
        caja.addWidget(self._zona, 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        """Se abre siempre por la semana actual."""
        self.semanas.poner(0, [*range(-self._control.semanas_anteriores(), 1)])
        self._leer()

    def _leer(self) -> None:
        self._dias, self._semana = self._control.semana(-self.semanas.valor)
        self._intentos = self._control.intentos_semana(-self.semanas.valor)
        hoy = self._control.hoy()
        totales = [sum(self._semana.get(d, {}).values(), timedelta(0)) for d in self._dias]
        self.barras.poner(
            [t.total_seconds() for t in totales],
            [largo(t) for t in totales],
            [f"{dia_corto(d)}: {largo(t)}" for d, t in zip(self._dias, totales, strict=True)],
            self._dias.index(hoy) if hoy in self._dias else None,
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

    def intentos(self) -> list[tuple[str, str]]:
        """Webs que se han intentado abrir en lo elegido, de más a menos veces."""
        elegido = self.barras.seleccion
        dias = self._dias if elegido is None else [self._dias[elegido]]
        suma = sum((self._intentos.get(dia, Counter()) for dia in dias), Counter())
        return [(mostrar_web(web), str(veces)) for web, veces in suma.most_common()]

    def _pintar(self, elegido: int | None) -> None:
        dias = self._dias if elegido is None else [self._dias[elegido]]
        total = sum((t for d in dias for t in self._semana.get(d, {}).values()), timedelta(0))
        if elegido is None:
            rotulo = semana_corta(self._dias[0], self._control.hoy())
        else:
            rotulo = dia_corto(self._dias[elegido])
        self.titulo.setText(rotulo.upper())
        self.total.setText(largo(total))
        lista = QWidget()
        caja = QVBoxLayout(lista)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(12)
        lineas = self.lineas()
        self._pintar_lineas(caja, lineas)
        if not lineas:
            actual = self.semanas.valor == 0 and elegido is None
            vacio = "Aquí aparecerá lo que estudies." if actual else "Sin estudio."
            caja.addWidget(parrafo(vacio))
        if intentos := self.intentos():
            caja.addSpacing(14)
            caja.addWidget(etiqueta("Intentos bloqueados"))
            self._pintar_lineas(caja, intentos)
        caja.addStretch(1)
        self._zona.setWidget(lista)

    @staticmethod
    def _pintar_lineas(caja: QVBoxLayout, lineas: list[tuple[str, str]]) -> None:
        for nombre, dato in lineas:
            valor = frase(dato)
            valor.setWordWrap(False)
            linea = fila(frase(nombre), valor)
            linea.setStretch(0, 1)
            caja.addLayout(linea)
