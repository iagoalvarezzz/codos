"""Cierre de sesión y ajustes del temporizador."""

from dataclasses import replace
from datetime import timedelta

from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..datos.almacen import Resultado
from ..dominio.plan import Config
from .textos import largo

RESPUESTAS = {
    Resultado.CONSEGUIDO: "Sí",
    Resultado.A_MEDIAS: "A medias",
    Resultado.NO_CONSEGUIDO: "No",
}


def _minutos(valor: int, minimo: int, maximo: int) -> QSpinBox:
    caja = QSpinBox()
    caja.setRange(minimo, maximo)
    caja.setSuffix(" min")
    caja.setValue(valor)
    return caja


class DialogoCierre(QDialog):
    def __init__(self, total: timedelta, objetivo: str, padre: QWidget | None = None) -> None:
        super().__init__(padre)
        self.setWindowTitle("Sesión terminada")
        self._total = total
        self.recorte_min = _minutos(0, 0, int(total.total_seconds() // 60))
        self.resumen = QLabel()
        self.resumen.setObjectName("resumen")
        self.recorte_min.valueChanged.connect(self._mostrar_total)
        self._mostrar_total()

        self.grupo = QButtonGroup(self)
        fila = QHBoxLayout()
        self.opciones = {}
        for resultado, texto in RESPUESTAS.items():
            boton = QRadioButton(texto)
            self.grupo.addButton(boton)
            self.opciones[resultado] = boton
            fila.addWidget(boton)
        fila.addStretch()

        pregunta = QLabel(f"¿Has hecho «{objetivo}»?" if objetivo else "¿Has hecho lo previsto?")
        pregunta.setWordWrap(True)
        formulario = QFormLayout()
        formulario.addRow("Descontar del final", self.recorte_min)
        botones = QDialogButtonBox()
        botones.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.accepted.connect(self.accept)

        caja = QVBoxLayout(self)
        caja.setSpacing(12)
        for pieza in (self.resumen, pregunta):
            caja.addWidget(pieza)
        caja.addLayout(fila)
        caja.addLayout(formulario)
        caja.addWidget(botones)

    def _mostrar_total(self) -> None:
        self.resumen.setText(f"Estudio: {largo(self._total - self.recorte)}")

    @property
    def recorte(self) -> timedelta:
        return timedelta(minutes=self.recorte_min.value())

    @property
    def resultado(self) -> Resultado | None:
        return next((r for r, boton in self.opciones.items() if boton.isChecked()), None)


class DialogoAjustes(QDialog):
    CAMPOS = {
        "bloque": ("Bloque", 1, 180),
        "descanso": ("Descanso", 1, 60),
        "descanso_largo": ("Descanso largo", 1, 120),
        "aviso_extra_cada": ("Aviso en tiempo extra cada", 1, 180),
    }

    def __init__(self, config: Config, padre: QWidget | None = None) -> None:
        super().__init__(padre)
        self.setWindowTitle("Ajustes")
        self._config = config
        formulario = QFormLayout(self)
        self.cajas = {}
        for clave, (texto, minimo, maximo) in self.CAMPOS.items():
            valor = round(getattr(config, clave).total_seconds() / 60)
            self.cajas[clave] = _minutos(valor, minimo, maximo)
            formulario.addRow(texto, self.cajas[clave])
        self.ciclo = QSpinBox()
        self.ciclo.setRange(1, 12)
        self.ciclo.setValue(config.bloques_por_ciclo)
        formulario.addRow("Bloques hasta el descanso largo", self.ciclo)
        botones = QDialogButtonBox()
        botones.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        formulario.addRow(botones)

    def config(self) -> Config:
        duraciones = {c: timedelta(minutes=caja.value()) for c, caja in self.cajas.items()}
        return replace(self._config, **duraciones, bloques_por_ciclo=self.ciclo.value())
