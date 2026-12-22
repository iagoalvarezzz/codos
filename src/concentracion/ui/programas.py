"""Programas que se cierran mientras estudias, o los únicos que se dejan abiertos."""

from dataclasses import replace

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ..control import Control
from ..dominio.programas import Programa, Reglas
from ..sistema.base import Sistema
from .estilo import titular
from .piezas import (
    Flujo,
    SoloPara,
    boton,
    cabecera,
    desplazable,
    etiqueta,
    fila,
    frase,
    pagina,
    parrafo,
)

MIRAR_CADA_MS = 2000


def resumen(reglas: Reglas) -> str:
    """Para la línea de Ajustes."""
    cuantos = len(reglas.programas)
    if not cuantos:
        return "Ninguno"
    if reglas.permitir:
        return f"Solo {cuantos}"
    return "1 bloqueado" if cuantos == 1 else f"{cuantos} bloqueados"


def estado_programas(reglas: Reglas, en_marcha: bool = True) -> str:
    cuantos = len(reglas.programas)
    if not cuantos:
        return ""
    programas = "1 programa" if cuantos == 1 else f"{cuantos} programas"
    if reglas.permitir:
        inicio = "Todo cerrado" if en_marcha else "Al empezar se cierra todo"
        return f"{inicio} menos {programas}"
    if en_marcha:
        return f"{programas} {'bloqueado' if cuantos == 1 else 'bloqueados'}"
    return f"Al empezar se {'cierra' if cuantos == 1 else 'cierran'} {programas}"


class Programas(QWidget):
    volver = Signal()

    def __init__(self, control: Control, sistema: Sistema) -> None:
        super().__init__()
        self._control = control
        self._sistema = sistema
        self._abiertos: list[Programa] = []
        self._navegadores: list[Programa] = []

        self.modos = {
            permitir: boton(titulo, lambda p=permitir: self._cambiar_modo(p), alto=40)
            for permitir, titulo in ((False, "Bloquear"), (True, "Permitir solo"))
        }
        for pieza in self.modos.values():
            pieza.setCheckable(True)
        self.para = SoloPara()
        self.explicacion = parrafo()
        self.lineas = QVBoxLayout()
        self.lineas.setSpacing(10)
        self.nota_forzar = parrafo(
            "Forzar cierra también los que se esconden junto al reloj, como Discord, y los que "
            "preguntan si guardar. Lo que no hayas guardado se pierde."
        )
        self.abiertos = Flujo()
        self.navegadores = Flujo()
        self.zona_navegadores = QWidget()
        caja_navegadores = QVBoxLayout(self.zona_navegadores)
        caja_navegadores.setContentsMargins(0, 26, 0, 0)
        caja_navegadores.setSpacing(12)
        caja_navegadores.addWidget(etiqueta("Otros navegadores"))
        caja_navegadores.addWidget(parrafo("Las webs solo se bloquean en Edge."))
        caja_navegadores.addLayout(self.navegadores)

        contenido = QWidget()
        caja = QVBoxLayout(contenido)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(0)
        caja.addSpacing(14)
        caja.addWidget(self.para)
        caja.addLayout(fila(*self.modos.values(), None))
        caja.addSpacing(14)
        caja.addWidget(self.explicacion)
        caja.addSpacing(18)
        caja.addLayout(self.lineas)
        caja.addSpacing(10)
        caja.addWidget(self.nota_forzar)
        caja.addSpacing(26)
        caja.addWidget(etiqueta("Abiertos ahora"))
        caja.addSpacing(12)
        caja.addWidget(parrafo("Abre un programa y aparecerá aquí."))
        caja.addSpacing(12)
        caja.addLayout(self.abiertos)
        caja.addWidget(self.zona_navegadores)
        caja.addStretch(1)

        lamina, marco = pagina()
        marco.addLayout(cabecera("Programas", self.volver.emit))
        marco.addSpacing(12)
        marco.addWidget(desplazable(contenido), 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

        self._reloj = QTimer(self)
        self._reloj.setInterval(MIRAR_CADA_MS)
        self._reloj.timeout.connect(self.mirar)

    def mostrar(self) -> None:
        self.para.poner(self._control.perfil)
        self._abiertos = self._sistema.programas_abiertos()
        self._navegadores = self._sistema.navegadores()
        self._pintar()

    def mirar(self) -> None:
        """Rehace las fichas solo si algo ha cambiado, para no quitarlas al ir a pulsarlas."""
        abiertos = self._sistema.programas_abiertos()
        if abiertos != self._abiertos:
            self._abiertos = abiertos
            self._pintar_fichas()

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._reloj.start()

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._reloj.stop()

    # Lista

    def _pintar(self) -> None:
        reglas = self._control.reglas
        for permitir, pieza in self.modos.items():
            pieza.setChecked(permitir == reglas.permitir)
        if reglas.permitir:
            texto = "Al estudiar se cierra todo menos estos. Los de Windows no se tocan."
            if not reglas.programas:
                texto = "Elige los que necesitas. Mientras no haya ninguno, no se cierra nada."
        else:
            texto = "Se cierran al estudiar, con 10 segundos para guardar."
        self.explicacion.setText(texto)
        while linea := self.lineas.takeAt(0):
            linea.widget().hide()
            linea.widget().deleteLater()
        for programa in reglas.programas:
            self.lineas.addWidget(self._linea(programa, reglas.permitir))
        self.nota_forzar.setVisible(bool(reglas.programas) and not reglas.permitir)
        self._pintar_fichas()

    def _linea(self, programa: Programa, permitir: bool) -> QWidget:
        quitar = boton("×", lambda: self._quitar(programa.exe), alto=40)
        quitar.setFixedWidth(40)
        quitar.setStyleSheet("border-radius: 20px; padding: 0;")
        quitar.setFont(titular(20))
        quitar.setAccessibleName(f"Quitar {programa.nombre}")
        piezas = [frase(programa.nombre, 17), quitar]
        if not permitir:
            forzar = boton("Forzar", lambda: self._forzar(programa), alto=40)
            forzar.setCheckable(True)
            forzar.setChecked(programa.forzar)
            forzar.setAccessibleName(f"Forzar el cierre de {programa.nombre}")
            piezas.insert(1, forzar)
        linea = QWidget()
        caja = fila(*piezas)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setStretch(0, 1)
        linea.setLayout(caja)
        return linea

    def _pintar_fichas(self) -> None:
        reglas = self._control.reglas
        puestos = {p.exe for p in reglas.programas}
        self.abiertos.vaciar()
        for programa in self._abiertos:
            if programa.exe not in puestos:
                self.abiertos.addWidget(self._ficha(programa))
        a_la_vista = puestos | {p.exe for p in self._abiertos}
        otros = [p for p in self._navegadores if p.exe not in a_la_vista]
        self.navegadores.vaciar()
        for programa in otros:
            self.navegadores.addWidget(self._ficha(programa))
        self.zona_navegadores.setVisible(bool(otros) and not reglas.permitir)

    def _ficha(self, programa: Programa) -> QPushButton:
        ficha = boton("", lambda: self._poner(programa), alto=38)
        corto = ficha.fontMetrics().elidedText(programa.nombre, Qt.TextElideMode.ElideRight, 280)
        ficha.setText(f"+ {corto.replace('&', '&&')}")
        ficha.setAccessibleName(f"Añadir {programa.nombre}")
        return ficha

    def _cambiar_modo(self, permitir: bool) -> None:
        self._control.solo_permitidos = permitir
        self._pintar()

    def _poner(self, programa: Programa) -> None:
        self._control.poner_programa(programa)
        self._pintar()

    def _forzar(self, programa: Programa) -> None:
        self._control.poner_programa(replace(programa, forzar=not programa.forzar))
        self._pintar()

    def _quitar(self, exe: str) -> None:
        self._control.quitar_programa(exe)
        self._pintar()
