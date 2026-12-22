"""Sesión en marcha: negro mientras estudias, amarillo cuando no."""

from datetime import timedelta

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..control import Control
from ..dominio.motor import Aviso, Estado
from ..dominio.plan import duracion_bloque, duracion_descanso
from ..edge.servidor import ServidorEdge
from .estilo import AMARILLO, TINTA, hoja
from .notas import Notas
from .piezas import Cifra, boton, etiqueta, fila, frase, pagina, parrafo
from .programas import estado_programas
from .textos import hora, largo, reloj
from .webs import estado_webs

ROTULOS = {
    Estado.EXTRA: "Tiempo extra",
    Estado.DESCANSO: "Descanso",
    Estado.ENTRE_BLOQUES: "Siguiente bloque",
    Estado.PAUSA: "En pausa",
}
EN_EL_DESCANSO = (
    "Levántate y da una vuelta",
    "Levántate y bebe agua",
    "Levántate y estira la espalda",
    "Levántate y asómate a la ventana",
)
PRINCIPAL = {
    Estado.EXTRA: "descansar",
    Estado.DESCANSO: "terminar_descanso",
    Estado.ENTRE_BLOQUES: "empezar",
    Estado.PAUSA: "reanudar",
}


class Marcha(QWidget):
    avisado = Signal()
    pintada = Signal()
    terminar = Signal()
    nota = Signal()

    def __init__(self, control: Control, edge: ServidorEdge) -> None:
        super().__init__()
        self._control = control
        self._edge = edge
        self._suspendido = False
        self._negro: bool | None = None
        self._estado_pintado: Estado | None = None
        self.rotulo = ""

        self.asignatura = frase(px=22)
        self.objetivo = parrafo()
        self.estado = etiqueta()
        self.contador = Cifra(maximo=120)
        self.detalle = frase()
        self.invitacion = frase(px=26)
        self.progreso = parrafo()
        self.webs = parrafo()
        self.programas = parrafo()
        self.notas = Notas(control)
        self.principal = boton("", self.hacer_principal, macizo=True, alto=64)
        for pieza in (self.principal, self.notas):  # al esconderse dejan su hueco
            politica = pieza.sizePolicy()
            politica.setRetainSizeWhenHidden(True)
            pieza.setSizePolicy(politica)
        self.pausar = boton("Pausar", lambda: self.accion("pausar"))
        self.boton_terminar = boton("Terminar", self.terminar.emit)

        lamina, caja = pagina()
        cabecera = fila(self.asignatura, boton("Nota", self.nota.emit, alto=40))
        cabecera.setStretch(0, 1)
        caja.addLayout(cabecera)
        caja.addSpacing(4)
        caja.addWidget(self.objetivo)
        caja.addStretch(2)
        caja.addWidget(self.estado)
        caja.addSpacing(12)
        caja.addWidget(self.contador)
        caja.addSpacing(16)
        caja.addWidget(self.invitacion)
        caja.addWidget(self.detalle)
        caja.addSpacing(6)
        caja.addWidget(self.progreso)
        caja.addWidget(self.webs)
        caja.addWidget(self.programas)
        caja.addSpacing(20)
        caja.addWidget(self.notas, 3)
        caja.addSpacing(12)
        caja.addWidget(self.principal)
        caja.addSpacing(12)
        caja.addLayout(fila(self.pausar, self.boton_terminar, espacio=12))
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        self._suspendido = False
        self._estado_pintado = None
        self.asignatura.setText(self._control.asignatura)
        self.objetivo.setText(self._control.objetivo)
        self.webs.setVisible(bool(self._control.webs))
        self.programas.setVisible(bool(self._control.programas))
        self._pintar()

    def latido(self) -> None:
        self._atender(self._control.actualizar())

    def accion(self, nombre: str) -> None:
        self._atender(self._control.accion(nombre))

    def suspender(self) -> None:
        """Windows va a suspender el PC. Sin pitido: ya no hay nadie delante."""
        self._atender(self._control.accion("suspender"), avisar=False)

    def alternar_pausa(self) -> None:
        en_pausa = self._control.motor.estado is Estado.PAUSA
        self.accion("reanudar" if en_pausa else "pausar")

    def hacer_principal(self) -> None:
        """Lo que haría el botón macizo: descansar, volver, seguir o reanudar."""
        if accion := PRINCIPAL.get(self._control.motor.estado):
            self.accion(accion)

    def _atender(self, avisos: list[Aviso], avisar: bool = True) -> None:
        if Aviso.PAUSA_POR_SUSPENSION in avisos:
            self._suspendido = True
        elif self._control.motor.estado is not Estado.PAUSA:
            self._suspendido = False
        self._pintar()
        if avisos and avisar:
            self.avisado.emit()

    def _pintar(self) -> None:
        motor, ahora = self._control.motor, self._control.ahora()
        estado, config = motor.estado, motor.config
        restante = motor.restante(ahora)
        siguiente = duracion_bloque(config, restante)
        estudiando = estado in (Estado.BLOQUE, Estado.EXTRA)
        self._tema(negro=estudiando)

        if estado is not self._estado_pintado:
            self._estado_pintado = estado
            self.notas.mostrar()
            self.notas.setVisible(estado in (Estado.DESCANSO, Estado.ENTRE_BLOQUES))
        self.rotulo = ROTULOS.get(estado, f"Bloque {motor.bloque}")
        self.estado.setText(self.rotulo.upper())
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
        descansando = estado is Estado.DESCANSO
        self.detalle.setHidden(descansando)
        self.invitacion.setVisible(descansando)
        self.invitacion.setText(EN_EL_DESCANSO[(motor.bloque - 1) % len(EN_EL_DESCANSO)])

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
        self.pintar_webs()
        self.programas.setText(estado_programas(self._control.reglas_ahora()))
        self.pintada.emit()

    def pintar_webs(self) -> None:
        bloqueadas = len(self._control.bloqueo().webs)
        self.webs.setText(estado_webs(bloqueadas, self._edge))

    def _tema(self, negro: bool) -> None:
        if negro != self._negro:
            self._negro = negro
            self.setStyleSheet(hoja(TINTA, AMARILLO) if negro else hoja())
