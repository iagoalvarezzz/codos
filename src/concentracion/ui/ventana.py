"""Ventana principal: preparar una sesión, seguirla y ver el registro."""

from datetime import timedelta

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..control import Control
from ..datos.almacen import SesionInterrumpida
from ..dominio.motor import Aviso, Estado
from ..dominio.plan import TipoPaso, duracion_bloque, duracion_descanso, planificar
from .dialogos import DialogoAjustes, DialogoCierre
from .textos import hora, largo, reloj

ESTILO = """
QLabel#contador { font-size: 72px; font-weight: 300; }
QLabel#estado { font-size: 18px; font-weight: 600; }
QLabel#resumen { font-size: 18px; font-weight: 600; }
QLabel#aviso { font-weight: 600; }
QPushButton { padding: 7px 14px; }
QPushButton#principal { font-size: 15px; font-weight: 600; padding: 10px 18px; }
"""

ACCION_PRINCIPAL = {
    Estado.EXTRA: "descansar",
    Estado.DESCANSO: "terminar_descanso",
    Estado.ENTRE_BLOQUES: "empezar",
    Estado.PAUSA: "reanudar",
}

DIAS = ("L", "M", "X", "J", "V", "S", "D")


class Ventana(QMainWindow):
    def __init__(self, control: Control, interrumpidas: list[SesionInterrumpida] = ()) -> None:
        super().__init__()
        self.control = control
        self.setWindowTitle("Concentración")
        self.setStyleSheet(ESTILO)
        self.paginas = QStackedWidget()
        self.paginas.addWidget(self._pagina_preparar())
        self.paginas.addWidget(self._pagina_marcha())
        self.setCentralWidget(self.paginas)
        self.resize(560, 560)

        self.temporizador = QTimer(self)
        self.temporizador.setInterval(250)
        self.temporizador.timeout.connect(self.latido)
        self._mostrar_preparar()
        if interrumpidas:
            ultima = interrumpidas[-1]
            self.recuperada.setText(
                f"La sesión de {ultima.asignatura} se interrumpió. "
                f"Está guardada hasta las {hora(ultima.fin)}."
            )
            self.recuperada.show()

    # Construcción

    def _pagina_preparar(self) -> QWidget:
        self.recuperada = QLabel(objectName="aviso")
        self.recuperada.setWordWrap(True)
        self.recuperada.hide()
        self.asignatura = QComboBox(editable=True)
        self.asignatura.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.asignatura.lineEdit().setPlaceholderText("Escribe o elige una")
        self.objetivo = QLineEdit(placeholderText="Qué vas a hacer")
        self.horas = QDoubleSpinBox(decimals=1, singleStep=0.5, maximum=16, suffix=" h")
        self.horas.setSpecialValueText("Sin límite")
        self.previsto = QLabel()
        self.previsto.setWordWrap(True)
        self.boton_empezar = QPushButton("Empezar", objectName="principal")
        self.boton_ajustes = QPushButton("Ajustes")

        self.asignatura.currentTextChanged.connect(self._mostrar_previsto)
        self.horas.valueChanged.connect(self._mostrar_previsto)
        self.boton_empezar.clicked.connect(self.empezar)
        self.objetivo.returnPressed.connect(self.boton_empezar.click)
        self.boton_ajustes.clicked.connect(self.abrir_ajustes)

        formulario = QFormLayout()
        formulario.addRow("Asignatura", self.asignatura)
        formulario.addRow("Objetivo", self.objetivo)
        formulario.addRow("Horas de estudio", self.horas)
        botones = QHBoxLayout()
        botones.addWidget(self.boton_empezar, 1)
        botones.addWidget(self.boton_ajustes)

        self.total_hoy = QLabel(objectName="resumen")
        self.tabla = QTableWidget(0, 9)
        self.tabla.setHorizontalHeaderLabels(["Esta semana", *DIAS, "Total"])
        self.tabla.verticalHeader().hide()
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tabla.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        cabecera = self.tabla.horizontalHeader()
        cabecera.setMinimumSectionSize(40)
        cabecera.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(24, 20, 24, 20)
        caja.setSpacing(12)
        caja.addWidget(self.recuperada)
        caja.addLayout(formulario)
        caja.addWidget(self.previsto)
        caja.addLayout(botones)
        caja.addSpacing(12)
        caja.addWidget(self.total_hoy)
        caja.addWidget(self.tabla, 1)
        return pagina

    def _pagina_marcha(self) -> QWidget:
        self.titulo = QLabel()
        self.titulo.setWordWrap(True)
        self.estado = QLabel(objectName="estado")
        self.contador = QLabel(objectName="contador")
        self.progreso = QLabel()
        self.aviso = QLabel(objectName="aviso")
        self.aviso.setWordWrap(True)
        self.boton_principal = QPushButton(objectName="principal")
        self.boton_pausar = QPushButton("Pausar")
        self.boton_terminar = QPushButton("Terminar sesión")
        self.boton_principal.clicked.connect(self._accion_principal)
        self.boton_pausar.clicked.connect(lambda: self._accion("pausar"))
        self.boton_terminar.clicked.connect(self.terminar)

        botones = QHBoxLayout()
        botones.addWidget(self.boton_pausar)
        botones.addWidget(self.boton_terminar)
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        caja.setContentsMargins(24, 20, 24, 20)
        caja.setSpacing(10)
        caja.addWidget(self.titulo)
        caja.addStretch()
        for pieza in (self.estado, self.contador, self.progreso, self.aviso):
            pieza.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caja.addWidget(pieza)
        caja.addStretch()
        caja.addWidget(self.boton_principal)
        caja.addLayout(botones)
        return pagina

    # Preparar

    def _mostrar_preparar(self) -> None:
        actual = self.asignatura.currentText()
        self.asignatura.clear()
        self.asignatura.addItems(self.control.asignaturas())
        self.asignatura.setCurrentText(actual)
        self.objetivo.clear()
        self._mostrar_registro()
        self._mostrar_previsto()
        self.paginas.setCurrentIndex(0)

    def _horas_previstas(self) -> timedelta | None:
        minutos = round(self.horas.value() * 60)
        return timedelta(minutes=minutos) if minutos else None

    def _mostrar_previsto(self) -> None:
        self.boton_empezar.setEnabled(bool(self.asignatura.currentText().strip()))
        previsto = self._horas_previstas()
        config = self.control.config
        if previsto is None:
            self.previsto.setText(f"Bloques de {largo(config.bloque)} hasta que termines tú.")
            return
        pasos = planificar(config, previsto, self.control.ciclo_inicial())
        bloques = sum(p.tipo is TipoPaso.ESTUDIO for p in pasos)
        descansos = sum(
            (p.duracion for p in pasos if p.tipo is TipoPaso.DESCANSO), start=timedelta(0)
        )
        fin = self.control.ahora().utc + previsto + descansos
        texto = "1 bloque" if bloques == 1 else f"{bloques} bloques"
        if descansos:
            texto += f" y {largo(descansos)} de descansos"
        self.previsto.setText(f"{texto}. Si empiezas ahora, terminas a las {hora(fin)}.")

    def _mostrar_registro(self) -> None:
        dias, semana = self.control.semana()
        hoy = semana.get(self.control.hoy(), {})
        self.total_hoy.setText(f"Hoy: {largo(sum(hoy.values(), timedelta(0)))}")
        nombres = sorted({n for por_dia in semana.values() for n in por_dia}, key=str.casefold)
        filas = [(n, [semana.get(d, {}).get(n, timedelta(0)) for d in dias]) for n in nombres]
        if len(filas) > 1:
            por_dia = [sum(semana.get(d, {}).values(), timedelta(0)) for d in dias]
            filas.append(("Total", por_dia))
        self.tabla.setRowCount(len(filas))
        for i, (nombre, valores) in enumerate(filas):
            self.tabla.setItem(i, 0, QTableWidgetItem(nombre))
            for j, valor in enumerate([*valores, sum(valores, timedelta(0))], start=1):
                minutos = round(valor.total_seconds() / 60)
                celda = QTableWidgetItem(f"{minutos // 60}:{minutos % 60:02}" if minutos else "")
                celda.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla.setItem(i, j, celda)

    def abrir_ajustes(self) -> None:
        dialogo = DialogoAjustes(self.control.config, self)
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self.control.cambiar_config(dialogo.config())
            self._mostrar_previsto()

    def empezar(self) -> None:
        self.control.iniciar(
            self.asignatura.currentText(), self.objetivo.text(), self._horas_previstas()
        )
        self.recuperada.hide()
        titulo = self.control.asignatura
        if self.control.objetivo:
            titulo += f": {self.control.objetivo}"
        self.titulo.setText(titulo)
        self.aviso.clear()
        self.paginas.setCurrentIndex(1)
        self._mostrar_marcha()
        self.temporizador.start()

    # En marcha

    def latido(self) -> None:
        self._avisar(self.control.actualizar())
        self._mostrar_marcha()

    def _accion_principal(self) -> None:
        if accion := ACCION_PRINCIPAL.get(self.control.motor.estado):
            self._accion(accion)

    def _accion(self, nombre: str) -> None:
        self.aviso.clear()
        self._avisar(self.control.accion(nombre))
        self._mostrar_marcha()

    def _avisar(self, avisos: list[Aviso]) -> None:
        if not avisos:
            return
        motor, ahora = self.control.motor, self.control.ahora()
        textos = {
            Aviso.FIN_BLOQUE: "Bloque cumplido. Descansa cuando quieras.",
            Aviso.FIN_DESCANSO: "Se acabó el descanso.",
            Aviso.SIGUE_EN_MARCHA: (
                f"Sigue contando: {largo(motor.contador(ahora))} de tiempo extra."
            ),
            Aviso.OBJETIVO_CUMPLIDO: (
                f"Has llegado a {largo(motor.objetivo or timedelta(0))} de estudio. "
                "Puedes terminar o seguir."
            ),
            Aviso.PAUSA_POR_SUSPENSION: "El PC se suspendió y la sesión quedó en pausa.",
        }
        self.aviso.setText(textos[avisos[-1]])
        QApplication.beep()
        QApplication.alert(self)

    def _mostrar_marcha(self) -> None:
        motor, ahora = self.control.motor, self.control.ahora()
        estado, contador = motor.estado, motor.contador(ahora)
        config = motor.config
        nombres = {
            Estado.BLOQUE: f"Bloque {motor.bloque}",
            Estado.EXTRA: "Tiempo extra",
            Estado.DESCANSO: "Descanso",
            Estado.ENTRE_BLOQUES: "Listo para seguir",
            Estado.PAUSA: "En pausa",
        }
        self.estado.setText(nombres[estado])
        cuenta_atras = estado in (Estado.BLOQUE, Estado.DESCANSO)
        siguiente = duracion_bloque(config, motor.restante(ahora))
        if estado is Estado.ENTRE_BLOQUES:
            self.contador.setText(reloj(siguiente))
        else:
            signo = "+" if estado is Estado.EXTRA else ""
            self.contador.setText(signo + reloj(contador, hacia_arriba=cuenta_atras))

        progreso = f"Llevas {largo(motor.estudiado(ahora))}"
        if motor.objetivo is not None:
            progreso += f" de {largo(motor.objetivo)}"
            if motor.restante(ahora) > timedelta(0):
                progreso += f". Terminas hacia las {hora(motor.fin_estimado(ahora))}"
        self.progreso.setText(progreso)

        self.boton_principal.setVisible(estado in ACCION_PRINCIPAL)
        if estado is Estado.EXTRA:
            es_largo = motor.ciclo >= config.bloques_por_ciclo
            descanso = duracion_descanso(config, motor.trabajado(ahora), es_largo)
            self.boton_principal.setText(f"Descansar {largo(descanso)}")
        elif estado is Estado.ENTRE_BLOQUES:
            self.boton_principal.setText(f"Empezar bloque de {largo(siguiente)}")
        elif estado is Estado.DESCANSO:
            self.boton_principal.setText("Terminar el descanso")
        elif estado is Estado.PAUSA:
            self.boton_principal.setText("Reanudar")
        self.boton_pausar.setEnabled(estado in (Estado.BLOQUE, Estado.EXTRA, Estado.DESCANSO))

    def terminar(self) -> None:
        self.temporizador.stop()
        total = self.control.terminar()
        dialogo = DialogoCierre(total, self.control.objetivo, self)
        dialogo.exec()
        # Cerrar el diálogo con la X también guarda: solo se pierde la respuesta.
        aceptado = dialogo.result() == QDialog.DialogCode.Accepted
        self.control.archivar(
            dialogo.recorte if aceptado else timedelta(0),
            dialogo.resultado if aceptado else None,
        )
        self._mostrar_preparar()

    def closeEvent(self, evento: QCloseEvent) -> None:
        if self.control.en_marcha:
            respuesta = QMessageBox.question(
                self,
                "Hay una sesión en marcha",
                "¿Terminar la sesión y salir?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if respuesta != QMessageBox.StandardButton.Yes:
                evento.ignore()
                return
            self.terminar()
        evento.accept()
