"""Diario: la semana de un vistazo y cada día al tocarlo."""

from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Signal
from PySide6.QtWidgets import QFileDialog, QVBoxLayout, QWidget

from ..control import Control
from ..datos.exportar import exportar
from .piezas import (
    Barras,
    Cifra,
    Pasos,
    boton,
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
        self.meta = parrafo()
        self.boton_exportar = boton("Exportar", self._exportar, alto=40)
        self.exportado = parrafo()
        self.barras = Barras("LMXJVSD")
        self.barras.elegido.connect(self._pintar)
        self._zona = desplazable(QWidget())

        lamina, caja = pagina()
        linea = cabecera("Diario", self.volver.emit)
        linea.addWidget(self.boton_exportar)
        caja.addLayout(linea)
        caja.addSpacing(10)
        caja.addWidget(self.exportado)
        caja.addSpacing(16)
        caja.addLayout(fila(self.titulo, None, self.semanas))
        caja.addSpacing(6)
        caja.addWidget(self.total)
        caja.addSpacing(6)
        caja.addWidget(self.meta)
        caja.addSpacing(16)
        caja.addWidget(self.barras)
        caja.addSpacing(26)
        caja.addWidget(self._zona, 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        """Se abre siempre por la semana actual."""
        self.semanas.poner(0, [*range(-self._control.semanas_anteriores(), 1)])
        self.boton_exportar.setVisible(bool(self._control.historial()))
        self.exportado.hide()
        self.meta.setVisible(bool(self._control.horas_semana))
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
        """Webs y programas que se han intentado abrir en lo elegido, de más a menos veces."""
        elegido = self.barras.seleccion
        dias = self._dias if elegido is None else [self._dias[elegido]]
        suma = sum((self._intentos.get(dia, Counter()) for dia in dias), Counter())
        return [(nombre, str(veces)) for nombre, veces in suma.most_common()]

    def _pintar(self, elegido: int | None) -> None:
        dias = self._dias if elegido is None else [self._dias[elegido]]
        total = sum((t for d in dias for t in self._semana.get(d, {}).values()), timedelta(0))
        if elegido is None:
            rotulo = semana_corta(self._dias[0], self._control.hoy())
        else:
            rotulo = dia_corto(self._dias[elegido])
        self.titulo.setText(rotulo.upper())
        self.total.setText(largo(total))
        # Solo esta semana: el objetivo de las anteriores pudo ser otro.
        actual = self.semanas.valor == 0 and elegido is None
        self.meta.setText(lo_que_falta(total, self._control.horas_semana) if actual else "")
        lista = QWidget()
        caja = QVBoxLayout(lista)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(12)
        lineas = self.lineas()
        self._pintar_lineas(caja, lineas)
        if not lineas:
            vacio = "Aquí aparecerá lo que estudies." if actual else "Sin estudio."
            caja.addWidget(parrafo(vacio))
        if intentos := self.intentos():
            caja.addSpacing(14)
            caja.addWidget(etiqueta("Intentos bloqueados"))
            self._pintar_lineas(caja, intentos)
        caja.addStretch(1)
        self._zona.setWidget(lista)

    def _exportar(self) -> None:
        documentos = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        propuesta = str(Path(documentos) / "estudio.csv")
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar", propuesta, "CSV (*.csv)")
        if not ruta:
            return
        try:
            exportar(Path(ruta), self._control.historial())
            self.exportado.setText(f"Guardado en {Path(ruta).name}")
        except OSError:
            self.exportado.setText("No se ha podido guardar. Si lo tienes abierto, ciérralo.")
        self.exportado.show()

    @staticmethod
    def _pintar_lineas(caja: QVBoxLayout, lineas: list[tuple[str, str]]) -> None:
        for nombre, dato in lineas:
            valor = frase(dato)
            valor.setWordWrap(False)
            linea = fila(frase(nombre), valor)
            linea.setStretch(0, 1)
            caja.addLayout(linea)


def lo_que_falta(total: timedelta, horas: int) -> str:
    """De 20 h. Te faltan 7 h 30 min."""
    if not horas:
        return ""
    # Con los minutos ya redondeados, para que cuadre con el total que se ve encima.
    faltan = horas * 60 - round(total.total_seconds() / 60)
    if faltan <= 0:
        return f"Objetivo de {horas} h cumplido"
    return f"De {horas} h. Te faltan {largo(timedelta(minutes=faltan))}"
