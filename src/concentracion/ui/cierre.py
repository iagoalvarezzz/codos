"""Cierre de la sesión: cuánto has estudiado y si has hecho lo previsto."""

from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ..control import Control
from ..datos.almacen import Resultado
from ..dominio.bloqueo import mostrar_web
from ..dominio.inactividad import Ausencia
from .notas import Notas
from .piezas import Cifra, Pasos, boton, etiqueta, fila, frase, pagina, parrafo
from .textos import hora, largo


class Cierre(QWidget):
    guardar = Signal(object)

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._total = timedelta(0)
        # Ausencia, estudio que contó y botón para descontarla.
        self.ausencias: list[tuple[Ausencia, timedelta, QPushButton]] = []
        self.notas = Notas(control)
        self.total = Cifra(maximo=68)
        self.intentos = parrafo()
        self.descuento = frase()
        self.pregunta = frase(px=18)
        self.boton_guardar = boton("Guardar", lambda: self.guardar.emit(None), macizo=True, alto=64)
        self.respuestas = {
            Resultado.CONSEGUIDO: boton("Sí", macizo=True, alto=64),
            Resultado.A_MEDIAS: boton("A medias", alto=64),
            Resultado.NO_CONSEGUIDO: boton("No", alto=64),
        }
        for resultado, pieza in self.respuestas.items():
            pieza.clicked.connect(lambda _=False, r=resultado: self.guardar.emit(r))

        lamina, caja = pagina()
        caja.addSpacing(40)
        caja.addWidget(etiqueta("Has estudiado"))
        caja.addSpacing(12)
        caja.addWidget(self.total)
        caja.addSpacing(8)
        caja.addWidget(self.intentos)
        caja.addSpacing(28)
        self._ratos = QVBoxLayout()
        self._ratos.setSpacing(12)
        self._ratos.setContentsMargins(0, 0, 0, 14)
        caja.addLayout(self._ratos)
        self.pasos = Pasos([0], 0)
        self.pasos.cambiado.connect(lambda _: self._pintar())
        linea = fila(self.descuento, self.pasos)
        linea.setStretch(0, 1)
        caja.addLayout(linea)
        caja.addSpacing(20)
        caja.addWidget(self.notas, 1)
        caja.addSpacing(12)
        caja.addWidget(self.pregunta)
        caja.addSpacing(16)
        caja.addLayout(fila(*self.respuestas.values()))
        caja.addWidget(self.boton_guardar)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        """Para el tiempo y enseña lo estudiado. No se guarda hasta elegir una respuesta."""
        self._total = self._control.terminar()
        objetivo = self._control.objetivo
        self.pasos.poner(0)
        intentos = self._control.intentos_sesion().most_common()
        self.intentos.setText(
            "Intentos bloqueados: " + " · ".join(f"{mostrar_web(w)} {n}" for w, n in intentos)
        )
        self.intentos.setVisible(bool(intentos))
        self._pintar_ausencias()
        self.notas.mostrar()
        self.pregunta.setText(f"¿Has hecho «{objetivo}»?")
        self.pregunta.setVisible(bool(objetivo))
        for pieza in self.respuestas.values():
            pieza.setVisible(bool(objetivo))
        self.boton_guardar.setVisible(not objetivo)
        self._pintar()

    @property
    def recorte(self) -> timedelta:
        return timedelta(minutes=self.pasos.valor)

    @property
    def descontadas(self) -> list[Ausencia]:
        return [ausencia for ausencia, _, pieza in self.ausencias if pieza.isChecked()]

    def _pintar_ausencias(self) -> None:
        while linea := self._ratos.takeAt(0):
            linea.widget().hide()
            linea.widget().deleteLater()
        self.ausencias = []
        for ausencia, estudio in self._control.ausencias():
            pieza = boton(f"Quitar {largo(estudio)}", self._pintar, alto=40)
            pieza.setCheckable(True)
            self.ausencias.append((ausencia, estudio, pieza))
            linea = QWidget()
            texto = parrafo(f"De {hora(ausencia.desde)} a {hora(ausencia.hasta)} sin tocar el PC")
            caja = fila(texto, pieza)
            caja.setContentsMargins(0, 0, 0, 0)
            caja.setStretch(0, 1)
            linea.setLayout(caja)
            self._ratos.addWidget(linea)

    def _pintar(self) -> None:
        quitado = sum((e for _, e, pieza in self.ausencias if pieza.isChecked()), timedelta(0))
        queda = self._total - quitado
        minutos = int(queda.total_seconds() // 60)
        self.pasos.poner(min(self.pasos.valor, minutos), [*range(0, minutos, 5), minutos])
        self.total.setText(largo(queda - self.recorte))
        self.descuento.setText(
            f"Quitas los últimos {largo(self.recorte)}"
            if self.recorte
            else "Quitar minutos del final"
        )
