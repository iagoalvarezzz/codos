from datetime import UTC, datetime, timedelta
from pathlib import Path

from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.reloj import RelojSimulado
from concentracion.edge.servidor import ServidorEdge
from concentracion.sistema.base import Sistema
from concentracion.ui.estilo import cargar_fuentes
from concentracion.ui.ventana import Ventana


class SistemaFalso(Sistema):
    """Apunta lo que se le pide y deja simular lo que haría Windows."""

    hay_atajos = True
    hay_arranque = True
    hay_edge = True

    def __init__(self):
        super().__init__()
        self.quieto = None  # tiempo sin tocar el PC
        self.despierto = False
        self.registrados = {}
        self.ocupadas = set()  # combinaciones de otros programas
        self.arranque = False
        self.activada = None
        self.edge_preparado = 0

    def sin_entrada(self):
        return self.quieto

    def mantener_despierto(self, activo):
        self.despierto = activo

    def poner_atajos(self, atajos):
        self.registrados = atajos
        return {n for n, c in atajos.items() if c in self.ocupadas}

    def escribe_un_caracter(self, combinacion):
        return combinacion == "Ctrl+Alt+E"

    def ventana_activa(self):
        return 77

    def activar_ventana(self, ventana):
        self.activada = ventana

    def arranca_con_windows(self):
        return self.arranque

    def poner_arranque(self, activo):
        self.arranque = activo

    def conectar_edge(self):
        self.edge_preparado += 1
        return Path("C:/extension")


class EdgeFalso(ServidorEdge):
    """Un Edge que se conecta cuando lo dice la prueba. En `bloqueo` queda lo último pedido."""

    conectado = False
    inprivate = False

    def poner(self, bloqueo):
        self.bloqueo = bloqueo

    def conectar(self, conectado=True, inprivate=True):
        self.conectado, self.inprivate = conectado, inprivate
        self.cambiado.emit()


class Banco:
    """Ventana real con reloj simulado: `pasar` hace lo que haría el temporizador."""

    def __init__(self, qtbot, ruta):
        cargar_fuentes()
        self.sistema = SistemaFalso()
        self.reloj = RelojSimulado(datetime(2027, 1, 13, 12, 0, tzinfo=UTC))
        self.almacen = Almacen(ruta)
        self.control = Control(self.almacen, self.reloj, lambda: self.sistema.quieto)
        self.edge = EdgeFalso(self.reloj.ahora)
        interrumpidas = self.almacen.cerrar_interrumpidas()
        self.ventana = Ventana(self.control, interrumpidas, self.sistema, self.edge)
        qtbot.addWidget(self.ventana, before_close_func=lambda _: self.soltar())
        self.ventana.show()

    def soltar(self):
        """Para que cerrar la ventana al acabar la prueba no pregunte nada."""
        self.control.motor = None

    @property
    def pantalla(self):
        return self.ventana.pantallas.currentWidget()

    def horas(self, minutos):
        inicio = self.ventana.inicio
        inicio.pasos.poner(minutos)
        inicio.pasos.cambiado.emit(minutos)

    def escribir(self, qtbot, tiempo):
        self.ventana.inicio.horas.selectAll()
        qtbot.keyClicks(self.ventana.inicio.horas, tiempo)

    def asignatura(self, nombre):
        self.ventana.inicio._escribir()
        self.ventana.inicio.nueva.setText(nombre)

    def empezar(self, asignatura="Física", objetivo="", minutos=0):
        self.horas(minutos)
        self.asignatura(asignatura)
        self.ventana.inicio.objetivo.setText(objetivo)
        self.ventana.inicio.boton_empezar.click()
        self.ventana.temporizador.stop()  # el tiempo lo lleva la prueba

    def pasar(self, lapso: timedelta):
        while lapso > timedelta(0):
            paso = min(lapso, timedelta(seconds=20))
            self.reloj.avanzar(paso)
            self.ventana.marcha.latido()
            lapso -= paso

    def terminar_y_guardar(self):
        self.ventana.marcha.boton_terminar.click()
        self.ventana.cierre.boton_guardar.click()
