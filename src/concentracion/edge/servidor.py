"""Lado de la aplicación: dice a la extensión qué bloquear y recibe los intentos."""

import sys
from collections.abc import Callable
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ..dominio.bloqueo import Bloqueo
from ..dominio.reloj import Instante
from .mensajes import Lector, MensajeInvalido, empaquetar

# Si la aplicación muere, el bloqueo se levanta solo cuando pasa este tiempo sin noticias.
CADUCA = timedelta(minutes=10)
REPETIR = timedelta(minutes=1)
# El final previsto se recalcula en cada latido y varía unos milisegundos.
MARGEN = timedelta(seconds=2)


def _ms(momento: datetime) -> int:
    return round(momento.timestamp() * 1000)


class _Cliente(QObject):
    """Un perfil de Edge conectado. Solo cuenta cuando la extensión ha saludado."""

    recibido = Signal(object, dict)
    perdido = Signal(object)

    def __init__(self, canal: QLocalSocket, servidor: QObject) -> None:
        super().__init__(servidor)
        canal.setParent(self)
        self.canal = canal
        self.saludo: dict | None = None
        self._lector = Lector()
        canal.readyRead.connect(self.leer)
        canal.disconnected.connect(self._perder)

    def leer(self) -> None:
        try:
            for mensaje in self._lector.leer(self.canal.readAll().data()):
                self.recibido.emit(self, mensaje)
        except MensajeInvalido:
            self.canal.abort()

    def enviar(self, mensaje: dict) -> None:
        self.canal.write(empaquetar(mensaje))
        self.canal.flush()

    def _perder(self) -> None:
        self.perdido.emit(self)


class ServidorEdge(QObject):
    cambiado = Signal()  # se ha conectado o desconectado una extensión
    intento = Signal(str)

    def __init__(
        self, ahora: Callable[[], Instante], nombre: str = "", version: str | None = None
    ) -> None:
        """Sin nombre no escucha a nadie. `version` es la de la extensión que trae la aplicación."""
        super().__init__()
        self._ahora = ahora
        self._version = version
        self._bloqueo = Bloqueo()
        self._enviado: timedelta | None = None
        self._clientes: list[_Cliente] = []
        self._rechazados: set[str] = set()
        self._servidor = QLocalServer(self)
        self._servidor.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._servidor.newConnection.connect(self._aceptar)
        if nombre:
            # Resto de una ejecución que acabó mal. La aplicación solo se abre una vez.
            QLocalServer.removeServer(nombre)
            self._servidor.listen(nombre)

    @property
    def conectado(self) -> bool:
        return any(c.saludo for c in self._clientes)

    @property
    def inprivate(self) -> bool:
        """Si la extensión también actúa en InPrivate, en todos los perfiles conectados."""
        return self.conectado and all(
            c.saludo.get("inprivate") is True for c in self._clientes if c.saludo
        )

    def poner(self, bloqueo: Bloqueo) -> None:
        """Se llama en cada latido, pero solo envía los cambios y una señal cada minuto."""
        mono = self._ahora().mono
        cambia = not _iguales(bloqueo, self._bloqueo)
        toca = bloqueo.activo and (self._enviado is None or mono - self._enviado >= REPETIR)
        if cambia or toca:
            self._bloqueo, self._enviado = bloqueo, mono
            for cliente in self._clientes:
                self._enviar_estado(cliente)

    def cerrar(self) -> None:
        """Levanta el bloqueo y espera a que salga el mensaje."""
        self.poner(Bloqueo())
        for cliente in list(self._clientes):
            cliente.canal.waitForBytesWritten(500)
            cliente.canal.disconnectFromServer()
        self._servidor.close()

    def _enviar_estado(self, cliente: _Cliente) -> None:
        if not cliente.saludo:
            return
        b = self._bloqueo
        cliente.enviar(
            {
                "tipo": "estado",
                "bloquear": b.activo,
                "webs": list(b.webs),
                "rotulo": b.rotulo,
                "hasta": _ms(b.hasta) if b.hasta else None,
                "vence": _ms(self._ahora().utc + CADUCA) if b.activo else 0,
            },
        )

    def _aceptar(self) -> None:
        while canal := self._servidor.nextPendingConnection():
            cliente = _Cliente(canal, self)
            self._clientes.append(cliente)
            cliente.recibido.connect(self._atender)
            cliente.perdido.connect(self._perder)
            cliente.leer()

    def _perder(self, cliente: _Cliente) -> None:
        if cliente in self._clientes:
            self._clientes.remove(cliente)
            cliente.deleteLater()
            self.cambiado.emit()

    def _atender(self, cliente: _Cliente, mensaje: dict) -> None:
        tipo = mensaje.get("tipo")
        if tipo == "puente":
            ruta = str(mensaje.get("ruta"))
            # Lo lanzó una versión que estaba en otra carpeta. Se pide una sola vez: si Edge
            # insiste con el mismo programa, es mejor hablar con él que cortarle sin fin.
            if ruta != sys.executable and ruta not in self._rechazados:
                self._rechazados.add(ruta)
                cliente.enviar({"tipo": "reconectar"})
        elif tipo == "hola":
            cliente.saludo = mensaje
            self._enviar_estado(cliente)
            if self._version and mensaje.get("version") != self._version:
                cliente.enviar({"tipo": "recargar", "version": self._version})
            self.cambiado.emit()
        elif tipo == "intento" and mensaje.get("web") in self._bloqueo.webs:
            self.intento.emit(mensaje["web"])


def _iguales(a: Bloqueo, b: Bloqueo) -> bool:
    if (a.activo, a.webs, a.rotulo) != (b.activo, b.webs, b.rotulo):
        return False
    if a.hasta is None or b.hasta is None:
        return a.hasta is b.hasta
    return abs(a.hasta - b.hasta) < MARGEN
