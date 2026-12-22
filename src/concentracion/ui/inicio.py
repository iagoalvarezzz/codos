"""Pantalla de inicio: cuánto, qué y empezar."""

from datetime import timedelta

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QLineEdit, QMenu, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ..control import Control
from ..dominio.plan import TipoPaso, planificar
from .estilo import texto
from .piezas import Cifra, Flujo, Pasos, boton, etiqueta, fila, frase, pagina, parrafo
from .textos import hora, largo

MEDIA_HORA = 30
LIBRE = 0


class Inicio(QWidget):
    empezar = Signal(str, str)
    diario = Signal()
    ajustes = Signal()

    def __init__(self, control: Control) -> None:
        super().__init__()
        self._control = control
        self._elegida = ""

        self.aviso = parrafo()
        self.aviso.hide()
        previsto = control.previsto
        minutos = LIBRE if previsto is None else round(previsto.total_seconds() / 60)
        self.pasos = Pasos([LIBRE, *range(MEDIA_HORA, 12 * 60 + 1, MEDIA_HORA)], minutos)
        self.pasos.cambiado.connect(self._cambiar_horas)
        self.horas = Cifra()
        self.previsto = frase()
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
        arriba.addSpacing(34)
        arriba.addWidget(etiqueta("Asignatura"))
        arriba.addSpacing(12)
        arriba.addLayout(self.fichas)
        arriba.addWidget(self.nueva)
        arriba.addSpacing(6)
        arriba.addWidget(self.objetivo)
        arriba.addStretch(1)
        zona = QScrollArea(widgetResizable=True)
        zona.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        zona.setWidget(contenido)

        hoja, caja = pagina()
        ajustes = boton("Ajustes", self.ajustes.emit, alto=40)
        caja.addLayout(fila(frase("concentración", 20), None, ajustes))
        caja.addSpacing(8)
        caja.addWidget(zona, 1)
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
        self.actualizar_hora()
        _, semana = self._control.semana()
        hoy = sum(semana.get(self._control.hoy(), {}).values(), timedelta(0))
        self.boton_diario.setText(f"Diario · hoy {largo(hoy)}" if hoy else "Diario")

    def actualizar_hora(self) -> None:
        """Se llama también cada pocos segundos: la hora de fin depende de la de ahora."""
        previsto, config = self._control.previsto, self._control.config
        if previsto is None:
            self.horas.setText("Libre")
            self.previsto.setText(f"Bloques de {largo(config.bloque)} hasta que pares")
            return
        pasos = planificar(config, previsto, self._control.ciclo_inicial())
        bloques = sum(p.tipo is TipoPaso.ESTUDIO for p in pasos)
        fin = self._control.ahora().utc + sum((p.duracion for p in pasos), timedelta(0))
        self.horas.setText(largo(previsto))
        cuantos = "1 bloque" if bloques == 1 else f"{bloques} bloques"
        self.previsto.setText(f"{cuantos} · terminas a las {hora(fin)}")

    def _cambiar_horas(self, minutos: int) -> None:
        self._control.previsto = timedelta(minutes=minutos) if minutos else None
        self.actualizar_hora()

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

    def _elegir(self, nombre: str) -> None:
        """Marca la ficha sin rehacer la lista, para no perder el foco del teclado."""
        self._elegida = nombre
        self.nueva.clear()
        self.nueva.hide()
        for i in range(self.fichas.count()):
            ficha = self.fichas.itemAt(i).widget()
            ficha.setChecked(ficha.accessibleName() == nombre)
        self._activar()

    def _escribir(self) -> None:
        self._pintar_fichas(escribir=True)
        self.nueva.setFocus()

    def _crear(self) -> None:
        if self.nueva.text().strip():
            self._elegida = self._control.nueva_asignatura(self.nueva.text())
            self._pintar_fichas()
            self.objetivo.setFocus()

    def _activar(self) -> None:
        escrita = not self.nueva.isHidden() and self.nueva.text().strip()
        self.boton_empezar.setEnabled(bool(escrita or self._elegida))

    def _empezar(self) -> None:
        self._crear()
        if self._elegida:
            self.empezar.emit(self._elegida, self.objetivo.text())
