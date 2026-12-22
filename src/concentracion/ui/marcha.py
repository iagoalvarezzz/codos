"""Sesión en marcha: negro mientras estudias, amarillo cuando no."""

from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..control import Control
from ..dominio.motor import Aviso, Estado
from ..dominio.plan import duracion_bloque, duracion_descanso
from .estilo import AMARILLO, TINTA, hoja
from .piezas import Cifra, boton, etiqueta, fila, frase, pagina, parrafo
from .textos import hora, largo, reloj

ROTULOS = {
    Estado.EXTRA: "Tiempo extra",
    Estado.DESCANSO: "Descanso",
    Estado.ENTRE_BLOQUES: "Siguiente bloque",
    Estado.PAUSA: "En pausa",
}
PRINCIPAL = {
    Estado.EXTRA: "descansar",
    Estado.DESCANSO: "terminar_descanso",
    Estado.ENTRE_BLOQUES: "empezar",
    Estado.PAUSA: "reanudar",
}


class Marcha(QWidget):
    avisado = Signal()
    terminar = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._suspendido = False
        self._negro: bool | None = None

        self.asignatura = frase(px=22)
        self.objetivo = parrafo()
        self.estado = etiqueta()
        self.contador = Cifra(maximo=120)
        self.detalle = frase()
        self.progreso = parrafo()
        self.principal = boton("", self._principal, macizo=True, alto=64)
        politica = self.principal.sizePolicy()
        politica.setRetainSizeWhenHidden(True)
        self.principal.setSizePolicy(politica)
        self.pausar = boton("Pausar", lambda: self.accion("pausar"))
        self.boton_terminar = boton("Terminar", self.terminar.emit)

        lamina, caja = pagina()
        caja.addWidget(self.asignatura)
        caja.addSpacing(4)
        caja.addWidget(self.objetivo)
        caja.addStretch(2)
        caja.addWidget(self.estado)
        caja.addSpacing(12)
        caja.addWidget(self.contador)
        caja.addSpacing(16)
        caja.addWidget(self.detalle)
        caja.addSpacing(6)
        caja.addWidget(self.progreso)
        caja.addStretch(3)
        caja.addWidget(self.principal)
        caja.addSpacing(12)
        caja.addLayout(fila(self.pausar, self.boton_terminar, espacio=12))
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        self._suspendido = False
        self.asignatura.setText(self._control.asignatura)
        self.objetivo.setText(self._control.objetivo)
        self._pintar()

    def latido(self) -> None:
        self._atender(self._control.actualizar())

    def accion(self, nombre: str) -> None:
        self._atender(self._control.accion(nombre))

    def _principal(self) -> None:
        if accion := PRINCIPAL.get(self._control.motor.estado):
            self.accion(accion)

    def _atender(self, avisos: list[Aviso]) -> None:
        if Aviso.PAUSA_POR_SUSPENSION in avisos:
            self._suspendido = True
        elif self._control.motor.estado is not Estado.PAUSA:
            self._suspendido = False
        self._pintar()
        if avisos:
            self.avisado.emit()

    def _pintar(self) -> None:
        motor, ahora = self._control.motor, self._control.ahora()
        estado, config = motor.estado, motor.config
        restante = motor.restante(ahora)
        siguiente = duracion_bloque(config, restante)
        estudiando = estado in (Estado.BLOQUE, Estado.EXTRA)
        self._tema(negro=estudiando)

        self.estado.setText(ROTULOS.get(estado, f"Bloque {motor.bloque}").upper())
        if estado is Estado.ENTRE_BLOQUES:
            self.contador.setText(reloj(siguiente))
        else:
            atras = estado in (Estado.BLOQUE, Estado.DESCANSO)
            self.contador.setText(reloj(motor.contador(ahora), hacia_arriba=atras))

        detalle = ""
        if estado is Estado.EXTRA:
            if restante == timedelta(0):
                detalle = f"Has llegado a {largo(motor.objetivo)}"
            elif motor.contador(ahora) < config.aviso_extra_cada:
                detalle = "Descansa cuando quieras"
            else:
                detalle = f"{largo(motor.trabajado(ahora))} sin descansar"
        elif estado is Estado.ENTRE_BLOQUES:
            detalle = "Se acabó el descanso"
        elif self._suspendido:
            detalle = "El PC se suspendió"
        self.detalle.setText(detalle)

        progreso = f"Llevas {largo(motor.estudiado(ahora))}"
        if restante is not None:
            progreso += f" de {largo(motor.objetivo)}"
            if restante > timedelta(0):
                progreso += f" · terminas a las {hora(motor.fin_estimado(ahora))}"
        self.progreso.setText(progreso)

        if estado is Estado.EXTRA:
            es_largo = motor.ciclo >= config.bloques_por_ciclo
            descanso = duracion_descanso(config, motor.trabajado(ahora), es_largo)
            self.principal.setText(f"Descansar {largo(descanso)}")
        elif estado is not Estado.BLOQUE:
            self.principal.setText(
                {
                    Estado.DESCANSO: "Volver ya",
                    Estado.ENTRE_BLOQUES: "Seguir",
                    Estado.PAUSA: "Reanudar",
                }[estado]
            )
        self.principal.setVisible(estado in PRINCIPAL)
        self.pausar.setVisible(estado not in (Estado.PAUSA, Estado.ENTRE_BLOQUES))

    def _tema(self, negro: bool) -> None:
        if negro != self._negro:
            self._negro = negro
            self.setStyleSheet(hoja(TINTA, AMARILLO) if negro else hoja())
