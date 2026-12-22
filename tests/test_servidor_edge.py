"""El lado de la aplicación y el puente, sin navegador."""

import json
import subprocess
import sys
from datetime import timedelta

import pytest
from PySide6.QtNetwork import QLocalSocket

from ayudas import m
from concentracion.dominio.bloqueo import Bloqueo
from concentracion.dominio.reloj import RelojSimulado
from concentracion.edge.mensajes import Lector, MensajeInvalido, empaquetar
from concentracion.edge.servidor import CADUCA, ServidorEdge

CANAL = "concentracion-prueba-servidor"
WEBS = ("x.com", "youtube.com")
HOLA = {"tipo": "hola", "version": "1", "inprivate": True}


class Extension:
    """Habla con la aplicación como lo haría la extensión a través del puente."""

    def __init__(self, qtbot, canal=CANAL):
        self.qtbot, self.lector, self.recibidos = qtbot, Lector(), []
        self.canal = QLocalSocket()
        self.canal.readyRead.connect(self._leer)
        self.canal.connectToServer(canal)
        assert self.canal.waitForConnected(2000)

    def _leer(self):
        self.recibidos += self.lector.leer(self.canal.readAll().data())

    def decir(self, **mensaje):
        self.canal.write(empaquetar(mensaje))
        self.canal.flush()

    def recibe(self, cuantos=1):
        self.qtbot.waitUntil(lambda: len(self.recibidos) >= cuantos, timeout=2000)
        recibidos, self.recibidos = self.recibidos, []
        return recibidos

    def calla(self):
        self.qtbot.wait(30)
        assert self.recibidos == []


@pytest.fixture
def reloj():
    return RelojSimulado()


@pytest.fixture
def servidor(qtbot, reloj):
    servidor = ServidorEdge(reloj.ahora, CANAL, version="1")
    yield servidor
    servidor.cerrar()


@pytest.fixture
def extension(qtbot, servidor):
    extension = Extension(qtbot)
    with qtbot.waitSignal(servidor.cambiado, timeout=2000):
        extension.decir(**HOLA)
    assert not extension.recibe()[0]["bloquear"]
    return extension


def bloqueo(reloj, minutos=25):
    return Bloqueo(True, WEBS, "bloque", reloj.ahora().utc + m(minutos))


def ms(momento):
    return round(momento.timestamp() * 1000)


def test_al_conectar_recibe_lo_que_haya(qtbot, servidor, reloj):
    servidor.poner(bloqueo(reloj))
    assert not servidor.conectado
    extension = Extension(qtbot)
    extension.calla()  # hasta que no se presenta no se le dice nada
    extension.decir(**HOLA)
    [estado] = extension.recibe()
    assert estado == {
        "tipo": "estado",
        "bloquear": True,
        "webs": list(WEBS),
        "rotulo": "bloque",
        "hasta": ms(reloj.ahora().utc + m(25)),
        "vence": ms(reloj.ahora().utc + CADUCA),
    }
    assert servidor.conectado and servidor.inprivate


def test_solo_envia_los_cambios_y_una_senal_cada_minuto(servidor, extension, reloj):
    fin = reloj.ahora().utc + m(25)
    servidor.poner(Bloqueo(True, WEBS, "bloque", fin))
    extension.recibe()
    for i in range(1, 5):
        reloj.avanzar(timedelta(seconds=11))
        servidor.poner(Bloqueo(True, WEBS, "bloque", fin + timedelta(milliseconds=i)))
    extension.calla()
    reloj.avanzar(timedelta(seconds=20))
    servidor.poner(Bloqueo(True, WEBS, "bloque", fin))
    [senal] = extension.recibe()
    assert senal["vence"] == ms(reloj.ahora().utc + CADUCA)
    servidor.poner(Bloqueo(True, WEBS, "extra"))
    assert extension.recibe()[0]["rotulo"] == "extra"
    servidor.poner(Bloqueo())
    [libre] = extension.recibe()
    assert (libre["bloquear"], libre["webs"]) == (False, [])
    reloj.avanzar(m(5))
    servidor.poner(Bloqueo())
    extension.calla()


def test_al_cerrar_levanta_el_bloqueo(servidor, extension, reloj):
    servidor.poner(bloqueo(reloj))
    extension.recibe()
    servidor.cerrar()
    assert not extension.recibe()[0]["bloquear"]


def test_solo_cuenta_intentos_de_la_lista(qtbot, servidor, extension, reloj):
    intentos = []
    servidor.intento.connect(intentos.append)
    extension.decir(tipo="intento", web="x.com")  # aún no hay nada bloqueado
    qtbot.wait(30)
    servidor.poner(bloqueo(reloj))
    extension.recibe()
    for web in ("banco.es", "youtube.com", ["x.com"]):
        extension.decir(tipo="intento", web=web)
    qtbot.waitUntil(lambda: bool(intentos), timeout=2000)
    qtbot.wait(30)
    assert intentos == ["youtube.com"]


def test_varios_perfiles(qtbot, servidor, extension, reloj):
    otra = Extension(qtbot)
    otra.decir(**HOLA | {"inprivate": False})
    otra.recibe()
    assert not servidor.inprivate  # basta un perfil sin permiso para avisar
    servidor.poner(bloqueo(reloj))
    assert extension.recibe()[0]["bloquear"] and otra.recibe()[0]["bloquear"]
    otra.canal.abort()
    qtbot.waitUntil(lambda: servidor.inprivate, timeout=2000)
    extension.canal.abort()
    qtbot.waitUntil(lambda: not servidor.conectado, timeout=2000)


def test_pide_recargar_una_extension_de_otra_version(qtbot, servidor):
    extension = Extension(qtbot)
    extension.decir(**HOLA | {"version": "0.9"})
    assert extension.recibe(2)[1] == {"tipo": "recargar", "version": "1"}


def test_un_puente_de_otra_carpeta_se_cambia(qtbot, servidor):
    extension = Extension(qtbot)
    extension.decir(tipo="puente", ruta=sys.executable)
    extension.calla()
    extension.decir(tipo="puente", ruta="C:\\antigua\\Concentracion.exe")
    assert extension.recibe() == [{"tipo": "reconectar"}]
    otra = Extension(qtbot)
    otra.decir(tipo="puente", ruta="C:\\antigua\\Concentracion.exe")
    otra.calla()  # si Edge insiste, se acepta: cortarle otra vez no acabaría nunca


@pytest.mark.parametrize(
    "basura", [b"\xff\xff\xff\xff", b"\x02\x00\x00\x00[]", b"\x01\x00\x00\x00{"]
)
def test_corta_a_quien_no_habla_el_mismo_idioma(qtbot, servidor, basura):
    extension = Extension(qtbot)
    with qtbot.waitSignal(extension.canal.disconnected, timeout=2000):
        extension.canal.write(basura)


def test_mensajes_partidos_y_pegados():
    junto = empaquetar({"a": "ñ"}) + empaquetar({"b": 2})
    lector = Lector()
    recibidos = [m for i in range(len(junto)) for m in lector.leer(junto[i : i + 1])]
    assert recibidos == [{"a": "ñ"}, {"b": 2}]
    assert Lector().leer(junto) == recibidos
    with pytest.raises(MensajeInvalido):
        Lector().leer(b"\xff\xff\xff\xff")


def test_el_puente_pasa_los_mensajes_y_acaba_con_edge(qtbot, servidor, reloj):
    orden = [sys.executable, "-m", "concentracion.edge.puente", "--canal", CANAL]
    puente = subprocess.Popen(
        [*orden, "chrome-extension://prueba/"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )

    def leer():
        longitud = int.from_bytes(puente.stdout.read(4), sys.byteorder)
        return json.loads(puente.stdout.read(longitud))

    assert leer() == {"tipo": "conectada"}
    with qtbot.waitSignal(servidor.cambiado, timeout=5000):
        puente.stdin.write(empaquetar(HOLA))
        puente.stdin.flush()
    assert not leer()["bloquear"]
    servidor.poner(bloqueo(reloj))
    assert leer()["webs"] == list(WEBS)
    puente.stdin.close()
    assert puente.wait(5) == 0
    puente.stdout.close()
