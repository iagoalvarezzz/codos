from datetime import UTC, datetime, timedelta
from pathlib import Path

from concentracion.control import Control
from concentracion.datos.almacen import Almacen
from concentracion.dominio.estricto import FRASE
from concentracion.dominio.programas import Programa
from concentracion.dominio.reloj import RelojSimulado
from concentracion.edge.servidor import ServidorEdge
from concentracion.sistema.base import Sistema
from concentracion.ui.estilo import cargar_fuentes
from concentracion.ui.ventana import Ventana


class SistemaFalso(Sistema):
    """Apunta lo que se le pide y deja simular lo que haría Windows."""

    hay_arranque = True
    hay_edge = True
    hay_programas = True

    def __init__(self):
        super().__init__()
        self.quieto = None  # tiempo sin tocar el PC
        self.despierto = False
        self.arranque = False
        self.activada = None
        self.encima = False  # hay otro programa delante de la ventana
        self.mirados = []
        self.edge_preparado = 0
        # Programas abiertos y qué hacen al pedirles el cierre: "cierra", "pregunta",
        # "se esconde", "no se deja" o "ni a la fuerza". Los escondidos siguen sin ventana.
        self.programas = {}
        self.escondidos = {}
        self.instalados = []  # navegadores
        self.pedidos = []
        self.forzados = []

    def abrir_programa(self, nombre, al_cerrar="cierra"):
        self.escondidos.pop(nombre, None)
        self.programas[nombre] = al_cerrar

    def tapada(self, ventana, puntos):
        self.mirados = list(puntos)
        return self.encima

    def programas_abiertos(self, sin_ventana=()):
        exes = {n: f"{n.lower()}.exe" for n in [*self.programas, *self.escondidos]}
        return [
            Programa(exe, nombre)
            for nombre, exe in sorted(exes.items())
            if nombre in self.programas or exe in sin_ventana
        ]

    def pedir_cierre(self, exe):
        self.pedidos.append(exe)
        for nombre, al_cerrar in list(self.programas.items()):
            if f"{nombre.lower()}.exe" == exe:
                if al_cerrar in ("no se deja", "ni a la fuerza"):
                    return False
                if al_cerrar != "pregunta":
                    del self.programas[nombre]
                if al_cerrar == "se esconde":
                    self.escondidos[nombre] = al_cerrar
        return True

    def forzar_cierre(self, exe):
        self.forzados.append(exe)
        if "ni a la fuerza" in self.programas.values():
            return False
        for abiertos in (self.programas, self.escondidos):
            for nombre in [n for n in abiertos if f"{n.lower()}.exe" == exe]:
                del abiertos[nombre]
        return True

    def navegadores(self):
        return self.instalados

    def sin_entrada(self):
        return self.quieto

    def mantener_despierto(self, activo):
        self.despierto = activo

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
        # Sin esperar al disco en cada guardado, que solo importa si se va la luz. En Windows
        # las pruebas de varias semanas guardan miles de veces y pasarían del límite.
        self.almacen._con.execute("PRAGMA synchronous = OFF")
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

    def pasar(self, lapso: timedelta, paso=timedelta(seconds=20)):
        while lapso > timedelta(0):
            paso = min(lapso, paso)
            self.reloj.avanzar(paso)
            self.ventana.marcha.latido()
            lapso -= paso

    def segundos(self, cuantos):
        """Al ritmo real del temporizador, cuatro veces por segundo."""
        self.pasar(timedelta(seconds=cuantos), timedelta(milliseconds=250))

    def pedir_salida(self, frase=FRASE, espera=60):
        """Modo estricto: pulsa Terminar, espera y escribe."""
        self.ventana.marcha.boton_terminar.click()
        self.segundos(espera)
        self.ventana.salida.campo.setText(frase)

    def terminar_y_guardar(self):
        self.ventana.marcha.boton_terminar.click()
        self.ventana.cierre.boton_guardar.click()
