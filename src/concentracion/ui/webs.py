"""Webs que se bloquean mientras estudias y conexión con Edge."""

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from .. import NOMBRE
from ..control import Control
from ..dominio.bloqueo import mostrar_web
from ..edge.servidor import ServidorEdge
from ..sistema.base import Sistema
from .estilo import texto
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

SUGERENCIAS = (
    "youtube.com",
    "instagram.com",
    "x.com",
    "tiktok.com",
    "twitch.tv",
    "reddit.com",
    "netflix.com",
)
EXTENSIONES = "edge://extensions"


def cuantas(webs: int) -> str:
    return "Ninguna" if not webs else "1 web" if webs == 1 else f"{webs} webs"


def estado_webs(webs: int, edge: ServidorEdge, en_marcha: bool = True) -> str:
    """Lo que se bloquea de verdad, para no dar por hecho que funciona."""
    if not webs:
        return ""
    if not edge.conectado:
        return "Edge sin conectar: no se bloquea ninguna web"
    if en_marcha:
        bloqueadas = "1 web bloqueada" if webs == 1 else f"{webs} webs bloqueadas"
    else:
        bloqueadas = f"Al empezar se {'bloquea' if webs == 1 else 'bloquean'} {cuantas(webs)}"
    return bloqueadas if edge.inprivate else f"{bloqueadas}, salvo en InPrivate"


class Webs(QWidget):
    volver = Signal()

    def __init__(self, control: Control, sistema: Sistema, edge: ServidorEdge) -> None:
        super().__init__()
        self._control = control
        self._sistema = sistema
        self._edge = edge
        self._guia = False

        self.para = SoloPara()
        self.fichas = Flujo()
        self.nueva = QLineEdit(placeholderText="Añade otra: marca.com")
        self.nueva.setFont(texto())
        self.nueva.returnPressed.connect(self._escribir)
        self.nueva.textEdited.connect(lambda _: self.problema.hide())
        self.problema = parrafo("Escribe la dirección de una web, como marca.com")
        self.problema.hide()
        self.rotulo_sugerencias = etiqueta("Sugerencias")
        self.sugerencias = Flujo()

        self.conexion = frase(px=20)
        self.conectar = boton("Conectar", self._conectar, alto=40)
        self.aviso = parrafo()
        self.pasos = QWidget()
        self._crear_pasos()

        contenido = QWidget()
        caja = QVBoxLayout(contenido)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(0)
        caja.addSpacing(14)
        caja.addWidget(self.para)
        caja.addWidget(etiqueta("Bloqueadas al estudiar"))
        caja.addSpacing(12)
        caja.addLayout(self.fichas)
        caja.addSpacing(4)
        caja.addWidget(self.nueva)
        caja.addSpacing(6)
        caja.addWidget(self.problema)
        caja.addSpacing(22)
        caja.addWidget(self.rotulo_sugerencias)
        caja.addSpacing(12)
        caja.addLayout(self.sugerencias)
        caja.addSpacing(30)
        estado = QVBoxLayout()
        estado.setSpacing(4)
        estado.addWidget(etiqueta("Edge"))
        estado.addWidget(self.conexion)
        linea = fila()
        linea.addLayout(estado, 1)
        linea.addWidget(self.conectar)
        caja.addLayout(linea)
        caja.addSpacing(8)
        caja.addWidget(self.aviso)
        caja.addWidget(self.pasos)
        caja.addStretch(1)

        lamina, marco = pagina()
        marco.addLayout(cabecera("Webs", self.volver.emit))
        marco.addSpacing(12)
        self._zona = desplazable(contenido)
        marco.addWidget(self._zona, 1)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(lamina)

    def mostrar(self) -> None:
        self.para.poner(self._control.perfil)
        self._guia = False
        self.nueva.clear()
        self.problema.hide()
        self._pintar_webs()
        self.pintar_conexion()

    # Lista

    def _pintar_webs(self) -> None:
        webs = self._control.webs
        self.fichas.vaciar()
        for web in webs:
            ficha = boton(f"{mostrar_web(web)}  ×", lambda w=web: self._quitar(w), alto=38)
            ficha.setAccessibleName(f"Quitar {mostrar_web(web)}")
            self.fichas.addWidget(ficha)
        self.sugerencias.vaciar()
        libres = [web for web in SUGERENCIAS if web not in webs]
        for web in libres:
            self.sugerencias.addWidget(boton(f"+ {web}", lambda w=web: self._poner(w), alto=38))
        self.rotulo_sugerencias.setVisible(bool(libres))

    def _poner(self, web: str) -> None:
        self._control.poner_web(web)
        self._pintar_webs()

    def _quitar(self, web: str) -> None:
        self._control.quitar_web(web)
        self._pintar_webs()

    def _escribir(self) -> None:
        escrita = self._control.poner_web(self.nueva.text()) is not None
        self.problema.setHidden(escrita)
        if escrita:
            self.nueva.clear()
            self._pintar_webs()

    # Edge

    def pintar_conexion(self) -> None:
        conectado = self._edge.conectado
        self.conexion.setText("Conectado" if conectado else "Sin conectar")
        self.conectar.setHidden(conectado or self._guia)
        self.pasos.setHidden(conectado or not self._guia)
        aviso = ""
        if conectado and not self._edge.inprivate:
            aviso = (
                "En InPrivate no bloquea. En edge://extensions, entra en los detalles de "
                f"{NOMBRE} y activa «Permitir en InPrivate»."
            )
        elif not conectado and not self._guia:
            aviso = "Si ya lo conectaste, abre Edge y espera medio minuto."
        self.aviso.setText(aviso)
        self.aviso.setVisible(bool(aviso))

    def _conectar(self) -> None:
        try:
            self.carpeta = str(self._sistema.conectar_edge())
        except OSError as error:
            self.aviso.setText(f"No se ha podido preparar la conexión: {error.strerror or error}")
            self.aviso.show()
            return
        self._control.guardar_preferencia("edge", "1")
        self._guia = True
        self.pintar_conexion()
        # Con una lista larga, los pasos quedan por debajo de lo que se ve.
        barra = self._zona.verticalScrollBar()
        QTimer.singleShot(0, self, lambda: barra.setValue(barra.maximum()))

    def _crear_pasos(self) -> None:
        self.carpeta = ""
        caja = QVBoxLayout(self.pasos)
        caja.setContentsMargins(0, 8, 0, 0)
        caja.setSpacing(14)
        copiar_direccion = boton("Copiar", lambda: self._copiar(EXTENSIONES), alto=32)
        copiar_carpeta = boton("Copiar", lambda: self._copiar(self.carpeta), alto=32)
        for contenido, pieza in (
            (f"1. Pega {EXTENSIONES} en la barra de direcciones de Edge.", copiar_direccion),
            ("2. Activa «Modo de desarrollador» y pulsa «Cargar desempaquetado».", None),
            ("3. En la ventana que se abre, pega la carpeta y acepta.", copiar_carpeta),
            (f"4. En los detalles de {NOMBRE}, activa «Permitir en InPrivate».", None),
        ):
            linea = fila(parrafo(contenido), *([pieza] if pieza else []))
            linea.setStretch(0, 1)
            caja.addLayout(linea)

    def _copiar(self, contenido: str) -> None:
        QGuiApplication.clipboard().setText(contenido)
