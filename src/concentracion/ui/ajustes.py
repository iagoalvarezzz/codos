"""Ajustes: valores que se guardan al tocarlos."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

from PySide6.QtCore import QPoint, Signal
from PySide6.QtWidgets import QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from ..control import Control
from ..sistema.base import Sistema
from .piezas import (
    Flujo,
    Pasos,
    boton,
    cabecera,
    desplazable,
    etiqueta,
    ficha,
    fila,
    frase,
    pagina,
    parrafo,
)
from .programas import resumen
from .textos import largo
from .webs import cuantas

# Clave, título y valores posibles, en minutos salvo los bloques.
A_LA_VISTA = {
    "bloque": ("Bloque", [1, *range(5, 181, 5)]),
    "descanso": ("Descanso", [*range(1, 31)]),
}
DETRAS_DE_MAS = {
    "descanso_largo": ("Descanso largo", [*range(5, 61, 5)]),
    "bloques_por_ciclo": ("Descanso largo cada", [*range(1, 13)]),
    "aviso_extra_cada": ("Aviso en tiempo extra", [*range(5, 121, 5)]),
}
FIGURAS_MINI = {"dibujo": "Dibujo aleatorio", "espiral": "Espiral", "": "No mostrar"}
# Cómo es el mini contador: clave, título y, si está puesto y si no, lo que pone y su botón.
DEL_MINI = {
    "mini_relleno": (
        "Fondo del mini contador",
        ("Relleno", "Cambiar"),
        ("Cuatro esquinas", "Cambiar"),
    ),
    "mini_reloj": ("Reloj del mini contador", ("Sí", "Ocultar"), ("No", "Mostrar")),
}
HORAS_SEMANA = [*range(0, 71)]
ESTRICTO = "Terminar antes de tiempo cuesta un minuto y una frase."


class Ajustes(QWidget):
    volver = Signal()
    webs = Signal()
    programas = Signal()
    mini = Signal()

    def __init__(self, control: Control, sistema: Sistema) -> None:
        super().__init__()
        self._control = control
        self._sistema = sistema
        self.pasos: dict[str, Pasos] = {}
        self.valores: dict[str, QLabel] = {}
        # Lo que solo se ve a veces: lo que no depende de la asignatura y lo que hay tras «Más».
        self._de_todas: list[QWidget] = []
        self._detras: list[QWidget] = []

        self.para = Flujo()
        self.zona_para = QWidget()
        arriba = QVBoxLayout(self.zona_para)
        arriba.setContentsMargins(0, 14, 0, 0)
        arriba.setSpacing(12)
        arriba.addWidget(etiqueta("Perfil"))
        arriba.addLayout(self.para)
        self.quitar = boton("Quitar", self._quitar_perfil, alto=40)
        self.arranque = boton("", self._alternar_arranque, alto=40)
        self.estricto = boton("", self._alternar_estricto, alto=40)
        self.mas = boton("Más ajustes", lambda: self._ver_mas(not self._todo), alto=40)

        contenido = QWidget()
        self._caja = QVBoxLayout(contenido)
        self._caja.setContentsMargins(0, 0, 0, 0)
        self._caja.setSpacing(0)
        self._caja.addWidget(self.zona_para)
        if sistema.hay_edge:
            self._linea("webs", "Webs bloqueadas", boton("Cambiar", self.webs.emit, alto=40))
        if sistema.hay_programas:
            cambiar = boton("Cambiar", self.programas.emit, alto=40)
            self._linea("programas", "Programas", cambiar)
        for clave, (titulo, valores) in A_LA_VISTA.items():
            self._linea_duracion(clave, titulo, valores)
        self._de_todas += [
            self._linea_pasos("horas", "Objetivo semanal", HORAS_SEMANA, self._cambiar_horas),
            self._linea("estricto", "Modo estricto", self.estricto, px=20, explicacion=ESTRICTO),
        ]
        self._caja.addSpacing(20)
        self._caja.addWidget(self.mas)
        for clave, (titulo, valores) in DETRAS_DE_MAS.items():
            self._detras.append(self._linea_duracion(clave, titulo, valores))
        self.figura_mini = boton("Cambiar", self._cambiar_figura_mini, alto=40)
        lineas = [self._linea("figura_mini", "Mini contador", self.figura_mini, px=20)]
        self.del_mini: dict[str, QPushButton] = {}
        for clave, (titulo, _, _) in DEL_MINI.items():
            self.del_mini[clave] = boton("", lambda c=clave: self._alternar_del_mini(c), alto=40)
            lineas.append(self._linea(clave, titulo, self.del_mini[clave], px=20))
        _, self._linea_relleno, self._linea_reloj = lineas
        self._detras += lineas
        self._de_todas += lineas
        self._linea_arranque = self._linea("arranque", "Abrir con Windows", self.arranque, px=20)
        self._detras.append(self._linea_arranque)
        self._de_todas.append(self._linea_arranque)
        self._linea_perfil = self._linea("perfil", "Perfil propio", self.quitar, px=20)
        self._caja.addStretch(1)

        lamina, marco = pagina()
        marco.addLayout(cabecera("Ajustes", self.volver.emit))
        marco.addSpacing(12)
        marco.addWidget(desplazable(contenido), 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)
        self.mostrar()

    def mostrar(self) -> None:
        self._ver_mas(False)
        self._pintar()

    def _pintar(self) -> None:
        control = self._control
        if "webs" in self.valores:
            self.valores["webs"].setText(cuantas(len(control.webs)))
        if "programas" in self.valores:
            self.valores["programas"].setText(resumen(control.reglas))
        for clave, pasos in self.pasos.items():
            pasos.poner(self._leer(clave))
            self._pintar_valor(clave)
        estricto = control.estricto
        self.valores["estricto"].setText("Sí" if estricto else "No")
        self.estricto.setText("Quitar" if estricto else "Activar")
        self.valores["figura_mini"].setText(FIGURAS_MINI[control.figura_mini])
        for clave, (_, puesto, quitado) in DEL_MINI.items():
            valor, accion = puesto if control.del_mini(clave) else quitado
            self.valores[clave].setText(valor)
            self.del_mini[clave].setText(accion)
        self._pintar_arranque()
        self._pintar_perfiles()
        self._mostrar_lineas()

    def _mostrar_lineas(self) -> None:
        propios = bool(self._control.perfil)
        for linea in {*self._de_todas, *self._detras}:
            oculta = (linea in self._detras and not self._todo) or (
                linea in self._de_todas and propios
            )
            linea.setHidden(oculta)
        if not self._sistema.hay_arranque:
            self._linea_arranque.hide()
        figura = self._control.figura_mini
        if figura != "dibujo":
            self._linea_relleno.hide()  # la espiral se ve bien sin fondo desde el principio
        if not figura:
            self._linea_reloj.hide()
        self._linea_perfil.setVisible(propios)

    def _ver_mas(self, todo: bool) -> None:
        self._todo = todo
        self.mas.setText("Menos ajustes" if todo else "Más ajustes")
        self._mostrar_lineas()

    def _linea(
        self, clave: str, titulo: str, pieza: QWidget, px: int = 26, explicacion: str = ""
    ) -> QWidget:
        self.valores[clave] = frase(px=px)
        texto = QVBoxLayout()
        texto.setSpacing(4)
        rotulo = etiqueta(titulo)
        rotulo.setWordWrap(True)
        texto.addWidget(rotulo)
        texto.addWidget(self.valores[clave])
        if explicacion:
            texto.addWidget(parrafo(explicacion))
        caja = fila()
        caja.setContentsMargins(0, 17, 0, 0)
        caja.addLayout(texto, 1)
        caja.addWidget(pieza)
        linea = QWidget()
        linea.setLayout(caja)
        self._caja.addWidget(linea)
        return linea

    # Valores con − y +

    def _linea_duracion(self, clave: str, titulo: str, valores: list[int]) -> QWidget:
        return self._linea_pasos(clave, titulo, valores, lambda v: self._cambiar(clave, v))

    def _linea_pasos(
        self, clave: str, titulo: str, valores: list[int], cambiar: Callable[[int], None]
    ) -> QWidget:
        pasos = self.pasos[clave] = Pasos(valores, self._leer(clave))
        pasos.cambiado.connect(cambiar)
        pasos.cambiado.connect(lambda _: self._pintar_valor(clave))
        return self._linea(clave, titulo, pasos)

    def _leer(self, clave: str) -> int:
        if clave == "horas":
            return self._control.horas_semana
        valor = getattr(self._control.config, clave)
        return valor if isinstance(valor, int) else round(valor.total_seconds() / 60)

    def _cambiar(self, clave: str, valor: int) -> None:
        nuevo = valor if clave == "bloques_por_ciclo" else timedelta(minutes=valor)
        self._control.cambiar_config(replace(self._control.config, **{clave: nuevo}))

    def _cambiar_horas(self, horas: int) -> None:
        self._control.horas_semana = horas

    def _pintar_valor(self, clave: str) -> None:
        valor = self._leer(clave)
        if clave == "horas":
            contenido = f"{valor} h" if valor else "Ninguno"
        elif clave == "bloques_por_ciclo":
            contenido = "1 bloque" if valor == 1 else f"{valor} bloques"
        else:
            contenido = largo(timedelta(minutes=valor))
        self.valores[clave].setText(contenido)

    # Ajustes propios de una asignatura

    def _pintar_perfiles(self) -> None:
        control, perfiles = self._control, self._control.perfiles()
        self._sin_perfil = [a for a in control.asignaturas() if a not in perfiles]
        self.para.vaciar()
        for nombre in ("", *perfiles):
            pieza = ficha(nombre or "General", lambda n=nombre: self._elegir_perfil(n))
            pieza.setCheckable(True)
            pieza.setChecked(nombre == control.perfil)
            self.para.addWidget(pieza)
        if self._sin_perfil:
            self.otra = boton("+", self._ofrecer, alto=38)
            self.otra.setAccessibleName("Nuevo perfil")
            self.para.addWidget(self.otra)
        # Con una sola asignatura, el suyo y el general serían lo mismo.
        self.zona_para.setVisible(bool(perfiles) or len(self._sin_perfil) > 1)
        self.valores["perfil"].setText(control.perfil)

    def _ofrecer(self) -> None:
        menu = QMenu(self)
        for nombre in self._sin_perfil:
            menu.addAction(nombre.replace("&", "&&"), lambda n=nombre: self.crear_perfil(n))
        menu.popup(self.otra.mapToGlobal(QPoint(0, self.otra.height())))

    def crear_perfil(self, asignatura: str) -> None:
        self._control.crear_perfil(asignatura)
        self._pintar()

    def _elegir_perfil(self, asignatura: str) -> None:
        self._control.elegir_perfil(asignatura)
        self._pintar()

    def _quitar_perfil(self) -> None:
        self._control.quitar_perfil()
        self._pintar()

    # Lo demás

    def _alternar_estricto(self) -> None:
        self._control.estricto = not self._control.estricto
        self._pintar()

    def _cambiar_figura_mini(self) -> None:
        self._control.cambiar_figura_mini()
        self.mini.emit()
        self._pintar()

    def _alternar_del_mini(self, clave: str) -> None:
        self._control.alternar_del_mini(clave)
        self.mini.emit()
        self._pintar()

    def _alternar_arranque(self) -> None:
        self._sistema.poner_arranque(not self._sistema.arranca_con_windows())
        self._pintar_arranque()

    def _pintar_arranque(self) -> None:
        activo = self._sistema.arranca_con_windows()
        self.valores["arranque"].setText("Sí" if activo else "No")
        self.arranque.setText("Quitar" if activo else "Activar")
