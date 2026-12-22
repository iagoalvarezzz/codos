"""Pantalla de inicio: cuánto, qué y empezar."""

from datetime import timedelta

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

from ..control import Control
from ..dominio.plan import Paso, TipoPaso, planificar
from ..edge.servidor import ServidorEdge
from .estilo import texto
from .piezas import (
    CifraEscrita,
    Flujo,
    Pasos,
    boton,
    desplazable,
    etiqueta,
    fila,
    frase,
    pagina,
    parrafo,
)
from .programas import estado_programas
from .textos import hora, largo, leer_minutos
from .webs import estado_webs

MEDIA_HORA = 30
MAXIMO = 12 * 60
LIBRE = 0


class Inicio(QWidget):
    empezar = Signal(str, str)
    diario = Signal()
    ajustes = Signal()

    def __init__(self, control: Control, edge: ServidorEdge) -> None:
        super().__init__()
        self._control = control
        self._edge = edge
        self._elegida = ""

        self.aviso = parrafo()
        self.aviso.hide()
        previsto = control.previsto
        # Minutos elegidos. None mientras se escribe algo que aún no se entiende.
        self._minutos = LIBRE if previsto is None else round(previsto.total_seconds() / 60)
        valores = [LIBRE, *range(MEDIA_HORA, MAXIMO + 1, MEDIA_HORA)]
        self.pasos = Pasos(valores, self._minutos)
        self.pasos.cambiado.connect(self.poner_minutos)
        self.horas = CifraEscrita()
        self.horas.setAccessibleName("Tiempo de estudio")
        self.horas.setToolTip("Púlsalo para escribir el tiempo: 47, 1:30, 2 h")
        self.horas.textEdited.connect(self._escribir_horas)
        self.horas.editingFinished.connect(self._fijar_horas)
        self.horas.returnPressed.connect(self.setFocus)
        self.previsto = frase()
        self.descansos = parrafo()
        self.webs = parrafo()
        self.programas = parrafo()
        self.fichas = Flujo()
        self.nueva = QLineEdit(placeholderText="Escribe una asignatura")
        self.nueva.setFont(texto())
        self.nueva.returnPressed.connect(self._crear)
        self.nueva.textChanged.connect(self._activar)
        self.objetivo = QLineEdit(placeholderText="¿Qué vas a hacer? (opcional)")
        self.objetivo.setFont(texto())
        self.objetivo.returnPressed.connect(self._empezar)
        self.boton_empezar = boton("Empezar", self._empezar, macizo=True, alto=64)
        self.boton_diario = boton("Diario", self.diario.emit)

        # Lo de arriba se desplaza si hay muchas asignaturas; los botones no se mueven.
        contenido = QWidget()
        arriba = QVBoxLayout(contenido)
        arriba.setContentsMargins(0, 0, 0, 0)
        arriba.setSpacing(0)
        arriba.addWidget(self.aviso)
        arriba.addSpacing(22)
        arriba.addLayout(fila(etiqueta("Estudiar"), None, self.pasos))
        arriba.addSpacing(6)
        arriba.addWidget(self.horas)
        arriba.addSpacing(12)
        arriba.addWidget(self.previsto)
        arriba.addSpacing(4)
        arriba.addWidget(self.descansos)
        arriba.addWidget(self.webs)
        arriba.addWidget(self.programas)
        arriba.addSpacing(28)
        arriba.addWidget(etiqueta("Asignatura"))
        arriba.addSpacing(12)
        arriba.addLayout(self.fichas)
        arriba.addWidget(self.nueva)
        arriba.addSpacing(6)
        arriba.addWidget(self.objetivo)
        arriba.addStretch(1)

        hoja, caja = pagina()
        ajustes = boton("Ajustes", self.ajustes.emit, alto=40)
        caja.addLayout(fila(frase("concentración", 20), None, ajustes))
        caja.addSpacing(8)
        caja.addWidget(desplazable(contenido), 1)
        caja.addSpacing(16)
        caja.addWidget(self.boton_empezar)
        caja.addSpacing(12)
        caja.addWidget(self.boton_diario)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(hoja)

    def mostrar(self) -> None:
        nombres = self._control.asignaturas()
        if self._elegida not in nombres:
            self._elegida = next(iter(nombres), "")
        self._pintar_fichas()
        self._usar_sus_ajustes()
        self.poner_minutos(self._minutos)
        _, semana = self._control.semana()
        hoy = sum(semana.get(self._control.hoy(), {}).values(), timedelta(0))
        self.boton_diario.setText(f"Diario · hoy {largo(hoy)}" if hoy else "Diario")

    def _usar_sus_ajustes(self) -> None:
        """Los de la asignatura elegida: cambian el reparto y lo que se bloquea."""
        self._control.elegir_perfil(self._elegida)
        self.actualizar_hora()
        self.pintar_webs()
        self.programas.setText(estado_programas(self._control.reglas, en_marcha=False))
        self.programas.setVisible(bool(self.programas.text()))

    def pintar_webs(self) -> None:
        self.webs.setText(estado_webs(len(self._control.webs), self._edge, en_marcha=False))
        self.webs.setVisible(bool(self.webs.text()))

    # Tiempo

    def poner_minutos(self, minutos: int) -> None:
        self._minutos = minutos
        self._control.previsto = timedelta(minutes=minutos) if minutos else None
        self.pasos.poner(minutos)
        self.horas.setText(largo(timedelta(minutes=minutos)) if minutos else "Libre")
        self.actualizar_hora()
        self._activar()

    def _escribir_horas(self, escrito: str) -> None:
        """Mientras se escribe ya se ve el reparto, pero aún no se guarda nada."""
        leido = leer_minutos(escrito)
        self._minutos = None if leido is None else min(leido, MAXIMO)
        if self._minutos is not None:
            self.pasos.poner(self._minutos)
        self.actualizar_hora()
        self._activar()

    def _fijar_horas(self) -> None:
        if self._minutos is None:
            previsto = self._control.previsto or timedelta(0)
            self._minutos = round(previsto.total_seconds() / 60)
        self.poner_minutos(self._minutos)

    def actualizar_hora(self) -> None:
        """Se llama también cada pocos segundos: la hora de fin depende de la de ahora."""
        config = self._control.config
        if self._minutos is None:
            self.previsto.setText("Escribe 47, 1:30 o 2 h")
            self.descansos.setText("")
            return
        if self._minutos == LIBRE:
            self.previsto.setText("Hasta que pares")
            self.descansos.setText(
                f"Bloques de {largo(config.bloque)}, descansos de {largo(config.descanso)}"
            )
            return
        pasos = planificar(config, timedelta(minutes=self._minutos), self._control.ciclo_inicial())
        fin = self._control.ahora().utc + sum((p.duracion for p in pasos), timedelta(0))
        self.previsto.setText(f"Terminas a las {hora(fin)}")
        self.descansos.setText(resumen(pasos))

    # Asignaturas

    def _pintar_fichas(self, escribir: bool = False) -> None:
        self.fichas.vaciar()
        nombres = self._control.asignaturas()
        for nombre in nombres:
            self.fichas.addWidget(self._ficha(nombre))
        if nombres:
            self.fichas.addWidget(boton("+", self._escribir, alto=38))
        self.nueva.clear()
        self.nueva.setVisible(escribir or not nombres)
        self._activar()

    def _ficha(self, nombre: str) -> QPushButton:
        ficha = boton("", lambda: self._elegir(nombre), alto=38)
        medida = ficha.fontMetrics()
        corto = medida.elidedText(nombre, Qt.TextElideMode.ElideRight, 280)
        ficha.setText(corto.replace("&", "&&"))  # Qt usa «&» para marcar atajos
        ficha.setAccessibleName(nombre)
        ficha.setCheckable(True)
        ficha.setChecked(nombre == self._elegida)
        ficha.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        ficha.customContextMenuRequested.connect(lambda p: self._menu(ficha, nombre, p))
        return ficha

    def _menu(self, ficha: QPushButton, nombre: str, punto: QPoint) -> None:
        menu = QMenu(self)
        menu.addAction(f"Quitar {nombre.replace('&', '&&')}", lambda: self.quitar(nombre))
        menu.popup(ficha.mapToGlobal(punto))

    def quitar(self, nombre: str) -> None:
        self._control.quitar_asignatura(nombre)
        if self._elegida == nombre:
            self._elegida = next(iter(self._control.asignaturas()), "")
        self._pintar_fichas()
        self._usar_sus_ajustes()

    def _elegir(self, nombre: str) -> None:
        """Marca la ficha sin rehacer la lista, para no perder el foco del teclado."""
        self._elegida = nombre
        self.nueva.clear()
        self.nueva.hide()
        for i in range(self.fichas.count()):
            ficha = self.fichas.itemAt(i).widget()
            ficha.setChecked(ficha.accessibleName() == nombre)
        self._usar_sus_ajustes()
        self._activar()

    def _escribir(self) -> None:
        self._pintar_fichas(escribir=True)
        self.nueva.setFocus()

    def _crear(self) -> None:
        if self.nueva.text().strip():
            self._elegida = self._control.nueva_asignatura(self.nueva.text())
            self._pintar_fichas()
            self._usar_sus_ajustes()
            self.objetivo.setFocus()

    def _activar(self) -> None:
        escrita = not self.nueva.isHidden() and self.nueva.text().strip()
        lista = bool(escrita or self._elegida)
        self.boton_empezar.setEnabled(lista and self._minutos is not None)

    def _empezar(self) -> None:
        self._fijar_horas()
        self._crear()
        if self._elegida:
            self.empezar.emit(self._elegida, self.objetivo.text())


def resumen(pasos: list[Paso]) -> str:
    """2 bloques · 1 descanso de 5 min."""
    descansos = [p.duracion for p in pasos if p.tipo is TipoPaso.DESCANSO]
    bloques = len(pasos) - len(descansos)
    if not descansos:
        return "1 bloque, sin descansos"
    partes = f"{bloques} bloques · {len(descansos)} "
    partes += "descanso" if len(descansos) == 1 else "descansos"
    if len(set(descansos)) == 1:
        return f"{partes} de {largo(descansos[0])}"
    return f"{partes}, {largo(sum(descansos, timedelta(0)))} en total"
