"""Ajustes: valores que se guardan al tocarlos."""

from collections.abc import Iterable
from dataclasses import replace
from datetime import timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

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
    parrafo,
    vestir,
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
ATAJOS = {"pausar": "Pausar o reanudar", "descansar": "Descansar o seguir", "nota": "Nota rápida"}


class BotonAtajo(QPushButton):
    """Al pulsarlo, la siguiente combinación de teclas pasa a ser el atajo."""

    escuchando = Signal(bool)
    elegido = Signal(str)

    def __init__(self) -> None:
        super().__init__("Cambiar")
        vestir(self, alto=40)
        self._atento = False
        self.clicked.connect(lambda: self._escuchar(True))

    def _escuchar(self, atento: bool) -> None:
        if atento != self._atento:
            self._atento = atento
            self.setText("Púlsalo" if atento else "Cambiar")
            if atento:
                self.setFocus()
            self.escuchando.emit(atento)

    def focusOutEvent(self, evento) -> None:
        self._escuchar(False)
        super().focusOutEvent(evento)

    def keyPressEvent(self, evento) -> None:
        if not self._atento:
            super().keyPressEvent(evento)
        elif evento.key() == Qt.Key.Key_Escape:
            self._escuchar(False)
        elif evento.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            self._terminar("")
        elif combinacion := leer_teclas(evento):
            self._terminar(combinacion)

    def _terminar(self, combinacion: str) -> None:
        self.elegido.emit(combinacion)
        self._escuchar(False)


def leer_teclas(evento) -> str:
    """«Ctrl+Alt+P», o vacío si aún falta la tecla o no vale como atajo global."""
    # En Windows, Ctrl+Alt+letra puede llegar como otro carácter: se mira la tecla física.
    tecla = evento.nativeVirtualKey() or int(evento.key())
    numero = int(evento.key()) - int(Qt.Key.Key_F1) + 1
    es_f = 1 <= numero <= 12
    if not es_f and not (0x30 <= tecla <= 0x39 or 0x41 <= tecla <= 0x5A):
        return ""
    nombres = {
        Qt.KeyboardModifier.ControlModifier: "Ctrl",
        Qt.KeyboardModifier.AltModifier: "Alt",
        Qt.KeyboardModifier.ShiftModifier: "Mayús",
    }
    partes = [nombre for m, nombre in nombres.items() if evento.modifiers() & m]
    # Sin Ctrl ni Alt, el atajo se comería una tecla de escribir.
    if not es_f and not {"Ctrl", "Alt"} & set(partes):
        return ""
    return "+".join([*partes, f"F{numero}" if es_f else chr(tecla)])


class Ajustes(QWidget):
    volver = Signal()
    atajos_cambiados = Signal()
    webs = Signal()
    programas = Signal()

    def __init__(self, control: Control, sistema: Sistema) -> None:
        super().__init__()
        self._control = control
        self._sistema = sistema
        self._rechazo = ""
        self.pasos: dict[str, Pasos] = {}
        self.valores: dict[str, QLabel] = {}
        self.atajos: dict[str, BotonAtajo] = {}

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
        self.problema = parrafo()
        self.problema.setContentsMargins(0, 8, 0, 0)
        self.problema.hide()
        if sistema.hay_atajos:
            for clave, titulo in ATAJOS.items():
                self._linea_atajo(caja, clave, titulo)
            caja.addWidget(self.problema)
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

    # Atajos

    def _linea_atajo(self, caja: QVBoxLayout, clave: str, titulo: str) -> None:
        self.valores[clave] = frase(self._control.atajos[clave] or "Sin atajo", 20)
        pieza = self.atajos[clave] = BotonAtajo()
        pieza.escuchando.connect(self._escuchar)
        pieza.elegido.connect(lambda combinacion: self._cambiar_atajo(clave, combinacion))
        self._linea(caja, clave, titulo, pieza)

    def _escuchar(self, atento: bool) -> None:
        if atento:
            # Mientras se elige, los actuales no deben saltar.
            self._sistema.poner_atajos({})
            self._avisar("Pulsa la combinación. Supr la quita y Esc la deja como estaba.")
        else:
            self.atajos_cambiados.emit()

    def _cambiar_atajo(self, clave: str, combinacion: str) -> None:
        otros = {c for n, c in self._control.atajos.items() if n != clave}
        if combinacion and combinacion in otros:
            self._rechazo = f"{combinacion} ya es otro atajo."
        elif combinacion and self._sistema.escribe_un_caracter(combinacion):
            self._rechazo = f"{combinacion} escribe un carácter en tu teclado. Elige otra."
        else:
            self._rechazo = ""
            self._control.cambiar_atajo(clave, combinacion)
            self.valores[clave].setText(combinacion or "Sin atajo")

    def poner_ocupados(self, nombres: Iterable[str]) -> None:
        """Después de registrar los atajos: cuáles tiene ya otro programa."""
        ocupados = [self._control.atajos[n] for n in ATAJOS if n in nombres]
        if self._rechazo:
            self._avisar(self._rechazo)
        elif ocupados:
            self._avisar(f"{' y '.join(ocupados)}: lo usa otro programa. Elige otra combinación.")
        else:
            self._avisar("")
        self._rechazo = ""

    def _avisar(self, contenido: str) -> None:
        self.problema.setText(contenido)
        self.problema.setVisible(bool(contenido))

    # Arranque

    def _alternar_arranque(self) -> None:
        self._sistema.poner_arranque(not self._sistema.arranca_con_windows())
        self._pintar_arranque()

    def _pintar_arranque(self) -> None:
        activo = self._sistema.arranca_con_windows()
        self.valores["arranque"].setText("Sí" if activo else "No")
        self.arranque.setText("Quitar" if activo else "Activar")
