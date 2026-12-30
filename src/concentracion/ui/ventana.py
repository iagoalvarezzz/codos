"""Ventana principal, icono de la bandeja y mini contador."""

from datetime import timedelta

from PySide6.QtCore import QEvent, QPoint, QTimer, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QSystemTrayIcon,
    QWidget,
)

from .. import NOMBRE
from ..control import Control
from ..datos.almacen import Resultado, SesionInterrumpida
from ..dominio.motor import Estado
from ..dominio.programas import Orden
from ..edge.servidor import ServidorEdge
from ..sistema.base import Sistema
from .ajustes import Ajustes
from .aviso import AvisoCierre
from .cierre import Cierre
from .diario import Diario
from .dibujos import sacar
from .estilo import RECURSOS, hoja
from .inicio import Inicio
from .marcha import Marcha
from .mini import MARGEN, MiniDibujo, MiniEspiral
from .notas import NotaRapida
from .programas import Programas
from .salida import SalidaEstricta
from .textos import hora
from .webs import Webs

# Un tiempo extra más largo que esto parece un olvido: se deja que Windows suspenda el PC.
DESPIERTO_EN_EXTRA = timedelta(hours=2)


class Ventana(QMainWindow):
    salir = Signal()

    def __init__(
        self,
        control: Control,
        interrumpidas: list[SesionInterrumpida] = (),
        sistema: Sistema | None = None,
        edge: ServidorEdge | None = None,
    ) -> None:
        super().__init__()
        self.control = control
        self.sistema = sistema or Sistema()
        self.edge = edge or ServidorEdge(control.ahora)
        self.setWindowTitle(NOMBRE)
        self._iconos = {n: QIcon(str(RECURSOS / f"icono{n}.png")) for n in ("", "_estudio")}
        self.setWindowIcon(self._iconos[""])
        self.setStyleSheet(hoja())
        self.setMinimumSize(380, 640)
        self.resize(440, 720)

        self.inicio = Inicio(control, self.edge)
        self.marcha = Marcha(control, self.edge)
        self.salida = SalidaEstricta(control)
        self.cierre = Cierre(control)
        self.diario = Diario(control)
        self.ajustes = Ajustes(control, self.sistema)
        self.webs = Webs(control, self.sistema, self.edge)
        self.programas = Programas(control, self.sistema)
        self.pantallas = QStackedWidget()
        for pantalla in (
            self.inicio,
            self.marcha,
            self.salida,
            self.cierre,
            self.diario,
            self.ajustes,
            self.webs,
            self.programas,
        ):
            self.pantallas.addWidget(pantalla)
        self.setCentralWidget(self.pantallas)
        self.nota = NotaRapida(control, self.sistema)
        self.aviso = AvisoCierre()
        self._crear_menu()
        self._crear_mini()
        self.bandeja = QSystemTrayIcon(self._iconos[""], self)
        self.bandeja.setContextMenu(self.menu)
        self.bandeja.activated.connect(self._pulsar_bandeja)
        self.bandeja.messageClicked.connect(self.abrir)
        self.hay_bandeja = QSystemTrayIcon.isSystemTrayAvailable()
        self.bandeja.setVisible(self.hay_bandeja)

        self.inicio.empezar.connect(self.empezar)
        self.inicio.diario.connect(self.abrir_diario)
        self.inicio.ajustes.connect(self.abrir_ajustes)
        self.diario.volver.connect(self.volver)
        self.ajustes.volver.connect(self.volver)
        self.ajustes.webs.connect(self.abrir_webs)
        self.webs.volver.connect(self.abrir_ajustes)
        self.ajustes.programas.connect(self.abrir_programas)
        self.ajustes.mini.connect(self._cambiar_mini)
        self.programas.volver.connect(self.abrir_ajustes)
        self.edge.intento.connect(self.control.registrar_intento)
        self.edge.cambiado.connect(self._edge_cambia)
        self.marcha.terminar.connect(self.pedir_terminar)
        self.salida.seguir.connect(lambda: self._ir(self.marcha))
        self.salida.terminar.connect(self.terminar)
        self.marcha.avisado.connect(self._avisar)
        self.marcha.pintada.connect(self._sincronizar)
        self.marcha.pintada.connect(self._pintar_salida)
        self.marcha.nota.connect(self.nota.abrir)
        self.cierre.guardar.connect(self.guardar)
        self.sistema.se_suspende.connect(self._suspender)
        self.sistema.abrir.connect(self.abrir)
        self.sistema.cerrar.connect(self._ceder)

        self.temporizador = QTimer(self)
        self.temporizador.setInterval(250)
        self.temporizador.timeout.connect(self.marcha.latido)
        self._hora_inicio = QTimer(self)
        self._hora_inicio.setInterval(10_000)
        self._hora_inicio.timeout.connect(self.inicio.actualizar_hora)
        self.volver()
        if interrumpidas:
            ultima = interrumpidas[-1]
            self.inicio.aviso.setText(
                f"La sesión de {ultima.asignatura} se cortó. "
                f"Está guardada hasta las {hora(ultima.fin)}."
            )
            self.inicio.aviso.show()

    # Pantallas

    def _ir(self, pantalla: QWidget) -> None:
        self.pantallas.setCurrentWidget(pantalla)
        # Sin esto Qt pasaría el foco al primer botón y parecería elegido.
        pantalla.setFocus()
        self._sincronizar()

    @property
    def _estudiando(self) -> bool:
        """Hay una sesión abierta que aún no está en la pantalla de cierre."""
        return self.control.en_marcha and self.control.motor.estado is not Estado.CERRADA

    def abrir(self) -> None:
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def volver(self) -> None:
        self.inicio.mostrar()
        self._ir(self.inicio)
        self._hora_inicio.start()

    def abrir_diario(self) -> None:
        self.diario.mostrar()
        self._ir(self.diario)

    def abrir_ajustes(self) -> None:
        self.ajustes.mostrar()
        self._ir(self.ajustes)

    def abrir_webs(self) -> None:
        self.webs.mostrar()
        self._ir(self.webs)

    def abrir_programas(self) -> None:
        self.programas.mostrar()
        self._ir(self.programas)

    def _edge_cambia(self) -> None:
        self.webs.pintar_conexion()
        self.inicio.pintar_webs()
        self.marcha.pintar_webs()

    def empezar(self, asignatura: str, objetivo: str) -> None:
        self.control.iniciar(asignatura, objetivo, self.control.previsto)
        self._hora_inicio.stop()
        self.inicio.aviso.hide()
        self.inicio.objetivo.clear()
        self.marcha.mostrar()
        self._ir(self.marcha)
        self.temporizador.start()

    def pedir_terminar(self) -> None:
        if not self.control.cuesta_salir:
            self.terminar()
        elif self.pantallas.currentWidget() is not self.salida:
            self.salida.mostrar()
            self._ir(self.salida)
            self.salida.campo.setFocus()

    def _pintar_salida(self) -> None:
        if self.pantallas.currentWidget() is not self.salida:
            return
        if self.control.cuesta_salir:
            self.salida.pintar()
        else:
            # Mientras esperaba ha cumplido lo previsto: ya puede terminar sin más.
            self._ir(self.marcha)

    def terminar(self) -> None:
        self.temporizador.stop()
        self.cierre.mostrar()
        self._ir(self.cierre)

    def guardar(self, resultado: Resultado | None) -> None:
        self.control.archivar(self.cierre.recorte, resultado, self.cierre.descontadas)
        self.volver()

    # Bandeja y mini contador

    def _crear_menu(self) -> None:
        self.menu = QMenu(self)
        self.menu.addAction("Abrir", self.abrir)
        self.accion_principal: QAction = self.menu.addAction("", self.marcha.hacer_principal)
        self.menu.addAction("Nota rápida", self.nota.abrir)
        self.menu.addSeparator()
        self.accion_mini: QAction = self.menu.addAction("Mini contador")
        self.accion_mini.setCheckable(True)
        self.accion_mini.setChecked(self.control.preferencia("mini", "1") == "1")
        self.accion_mini.toggled.connect(self._alternar_mini)
        self.menu.addSeparator()
        self.menu.addAction("Salir", self._pedir_salir)

    def _crear_mini(self) -> None:
        """El que se haya elegido en los ajustes, en su último sitio."""
        preferencia = self.control.preferencia
        plegado = preferencia("mini_punto") == "1"
        lugar = preferencia("mini_lugar")
        if preferencia("mini_dibujo") == "1":
            self.mini = MiniDibujo(self.menu, self._sacar_dibujo, plegado)
            if propio := preferencia("mini_lugar_dibujo"):
                self.mini.colocar(QPoint(*map(int, propio.split(","))))
            elif lugar:
                # La primera vez, donde estaba la espiral, sin quedar pegado al borde.
                self.mini.colocar(QPoint(*map(int, lugar.split(",")[:2])), MARGEN)
            else:
                self.mini.colocar(None)
        else:
            self.mini = MiniEspiral(self.menu, plegado)
            if lugar:
                x, y, a_la_izquierda = map(int, lugar.split(","))
                self.mini.a_la_izquierda = bool(a_la_izquierda)
                self.mini.colocar(QPoint(x, y))
            elif sitio := preferencia("mini_sitio"):
                # Hasta la 0.9.1 se guardaba la esquina del contador, y el punto iba a su derecha.
                x, y = map(int, sitio.split(","))
                self.mini.colocar(QPoint(x + 133, y + 15))
            else:
                self.mini.colocar(None)
        self.mini.abrir.connect(self.abrir)
        self.mini.cambiado.connect(self._recordar_mini)

    def _recordar_mini(self) -> None:
        mini, guardar = self.mini, self.control.guardar_preferencia
        guardar("mini_punto", str(int(mini.plegado)))
        sitio = f"{mini.centro.x()},{mini.centro.y()}"
        if isinstance(mini, MiniDibujo):
            guardar("mini_lugar_dibujo", sitio)
        else:
            guardar("mini_lugar", f"{sitio},{int(mini.a_la_izquierda)}")

    def _cambiar_mini(self) -> None:
        self.mini.hide()
        self.mini.deleteLater()
        self._crear_mini()

    def _sacar_dibujo(self) -> int:
        dibujo, mazo = sacar(self.control.preferencia("mini_mazo"))
        self.control.guardar_preferencia("mini_mazo", mazo)
        return dibujo

    def _reloj_a_la_vista(self) -> bool:
        if self.isMinimized() or not self.isVisible():
            return False
        if self.isActiveWindow() or QApplication.activeModalWidget():
            return True
        # Detrás de otro programa: basta con que tape una parte del tiempo.
        contador = self.marcha.contador
        esquina, escala = contador.mapTo(self, QPoint()), self.devicePixelRatioF()
        puntos = [
            QPoint(
                round((esquina.x() + contador.width() * x) * escala),
                round((esquina.y() + contador.height() * y) * escala),
            )
            for x, y in ((0.5, 0.5), (0.1, 0.2), (0.9, 0.2), (0.1, 0.8), (0.9, 0.8))
        ]
        return not self.sistema.tapada(int(self.winId()), puntos)

    def _alternar_mini(self, activo: bool) -> None:
        self.control.guardar_preferencia("mini", "1" if activo else "0")
        self._sincronizar()

    def _pulsar_bandeja(self, motivo: QSystemTrayIcon.ActivationReason) -> None:
        if motivo == QSystemTrayIcon.ActivationReason.Trigger:
            self.abrir()

    def _sincronizar(self) -> None:
        """Pone de acuerdo con la sesión lo que está fuera de la ventana."""
        marcha, estudiando = self.marcha, self._estudiando
        estado = self.control.motor.estado if estudiando else None
        negro = estado in (Estado.BLOQUE, Estado.EXTRA)
        self.accion_principal.setVisible(estudiando and not marcha.principal.isHidden())
        self.accion_principal.setText(marcha.principal.text())

        self.bandeja.setIcon(self._iconos["_estudio" if negro else ""])
        tiempo = marcha.contador.text()
        resumen = f"{self.control.asignatura}: {marcha.rotulo.lower()}, {tiempo}"
        self.bandeja.setToolTip(resumen if estudiando else NOMBRE)

        motor = self.control.motor
        parte, bloque = 0.0, 0
        if estudiando:
            parte = motor.parte(self.control.ahora(), self.mini.desde_lo_hecho)
            bloque = motor.bloque
        self.mini.poner(marcha.rotulo, tiempo, negro, parte, estado is Estado.EXTRA, bloque)
        hace_falta = estudiando and self.accion_mini.isChecked() and not self._reloj_a_la_vista()
        self.mini.setVisible(hace_falta)

        if estado is Estado.EXTRA:
            ahora = self.control.ahora()
            despierto = self.control.motor.contador(ahora) < DESPIERTO_EN_EXTRA
        else:
            despierto = estado in (Estado.BLOQUE, Estado.DESCANSO)
        self.sistema.mantener_despierto(despierto)
        self.edge.poner(self.control.bloqueo())
        if self.sistema.hay_programas:
            self._vigilar()

    def _vigilar(self) -> None:
        """Cierra los programas a los que les ha llegado la hora y enseña la cuenta atrás."""
        cerrar = {
            Orden.PEDIR: self.sistema.pedir_cierre,
            Orden.FORZAR: self.sistema.forzar_cierre,
        }
        for orden, programa in self.control.vigilar(self.sistema.programas_abiertos):
            if cerrar[orden](programa.exe):
                continue
            # Aunque no se le pueda pedir, forzarlo puede ir bien: antes de decir nada, se prueba.
            falta_forzar = (
                orden is Orden.PEDIR and programa.exe in self.control.reglas_ahora().forzados
            )
            if not falta_forzar and self.control.no_se_deja(programa.exe):
                self._globo(
                    f"No puedo cerrar {programa.nombre}",
                    "Está abierto como administrador. Ciérralo tú.",
                )
        self.aviso.poner(self.control.por_cerrar())

    def _avisar(self) -> None:
        QApplication.beep()
        QApplication.alert(self)
        if self.hay_bandeja and not self.isActiveWindow():
            self._globo(self.marcha.rotulo, self.marcha.detalle.text())

    def _globo(self, titulo: str, mensaje: str) -> None:
        self.bandeja.showMessage(titulo, mensaje, self.bandeja.icon())

    # Sistema

    def _suspender(self) -> None:
        if self._estudiando:
            self.marcha.suspender()

    # Cierre

    def _confirmar_salida(self) -> bool:
        pregunta = QMessageBox(self)
        pregunta.setWindowTitle(NOMBRE)
        pregunta.setText("Hay una sesión en marcha.")
        salir = pregunta.addButton("Terminar y salir", QMessageBox.ButtonRole.AcceptRole)
        seguir = pregunta.addButton("Seguir", QMessageBox.ButtonRole.RejectRole)
        pregunta.setDefaultButton(seguir)
        pregunta.exec()
        return pregunta.clickedButton() is salir

    def _pedir_salir(self) -> None:
        """Salir del todo, desde la bandeja o el mini contador."""
        if self._estudiando:
            self.abrir()
            if self.control.cuesta_salir:
                self.pedir_terminar()
                return
            if not self._confirmar_salida():
                return
        self._acabar()

    def _ceder(self) -> None:
        """Se cierra para que la actualicen, salvo que haya una sesión sin guardar."""
        if not self.control.en_marcha:
            self._acabar()

    def _acabar(self) -> None:
        self.temporizador.stop()
        if self._estudiando:
            self.control.archivar(timedelta(0), None)
        elif self.control.en_marcha:
            self.control.archivar(self.cierre.recorte, None, self.cierre.descontadas)
        self.edge.cerrar()
        self.sistema.mantener_despierto(False)
        for pieza in (self.mini, self.nota, self.aviso, self.bandeja):
            pieza.hide()
        self.hide()
        self.salir.emit()

    def closeEvent(self, evento: QCloseEvent) -> None:
        """Con una sesión en marcha, la X la deja contando en la bandeja."""
        if self._estudiando and self.hay_bandeja:
            evento.ignore()
            self.hide()
            if not self.control.preferencia("aviso_bandeja"):
                self.control.guardar_preferencia("aviso_bandeja", "1")
                self._globo("Sigo contando", "Ábreme desde este icono, junto al reloj.")
        elif self._estudiando and self.control.cuesta_salir:
            evento.ignore()
            self.pedir_terminar()
        elif self._estudiando and not self._confirmar_salida():
            evento.ignore()
        else:
            evento.accept()
            self._acabar()

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._sincronizar()

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._sincronizar()

    def changeEvent(self, evento: QEvent) -> None:
        super().changeEvent(evento)
        if evento.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange):
            self._sincronizar()
