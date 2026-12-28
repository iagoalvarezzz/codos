"""La extensión, el puente y la aplicación, juntos y con un navegador real.

El navegador tiene su propio reloj, así que aquí el simulado arranca en la hora de verdad.
"""

import sys
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("playwright")

from playwright.sync_api import sync_playwright

from ayudas import m
from concentracion.dominio.bloqueo import Bloqueo
from concentracion.dominio.reloj import RelojSimulado
from concentracion.edge import canal
from concentracion.edge.servidor import CADUCA, ServidorEdge
from navegador import PROGRAMA, Navegador, hay_navegador

pytestmark = pytest.mark.skipif(not hay_navegador(), reason="No hay navegador")

CANAL = canal() if PROGRAMA else "concentracion-prueba"
WEBS = ("video.test", "guardada.test")
BLOQUEADA = "bloqueada.html"


@pytest.fixture(scope="module")
def navegador(tmp_path_factory):
    with sync_playwright() as playwright:
        navegador = Navegador(playwright, tmp_path_factory.mktemp("edge"), CANAL)
        yield navegador
        navegador.cerrar()


class App:
    """La parte de la aplicación que habla con Edge."""

    def __init__(self, qtbot, navegador):
        self.qtbot, self.navegador = qtbot, navegador
        self.reloj = RelojSimulado(datetime.now(UTC))
        self.intentos = []
        self.abrir()

    def abrir(self):
        self.edge = ServidorEdge(self.reloj.ahora, CANAL)
        self.edge._rechazados.add(PROGRAMA)  # el ejecutable no es quien ejecuta la prueba
        self.edge.intento.connect(self.intentos.append)
        self.qtbot.waitUntil(lambda: self.edge.conectado, timeout=15000)

    def poner(self, bloqueo):
        self.edge.poner(bloqueo)
        self.esperar_bloqueo(bloqueo.activo)

    def esperar_bloqueo(self, activo):
        funcion = "async () => (await chrome.storage.session.get('estado')).estado?.bloquear"
        self.qtbot.waitUntil(
            lambda: bool(self.navegador.en_extension(funcion)) is activo, timeout=8000
        )

    def bloquear(self, rotulo="bloque", minutos=25):
        self.poner(Bloqueo(True, WEBS, rotulo, self.reloj.ahora().utc + m(minutos)))

    def esperar(self, condicion):
        self.qtbot.waitUntil(condicion, timeout=8000)

    def morir(self):
        """Como si se matara la aplicación: no llega a decir nada."""
        for cliente in list(self.edge._clientes):
            cliente.canal.abort()
        self.edge._servidor.close()


@pytest.fixture
def app(qtbot, navegador):
    app = App(qtbot, navegador)
    app.poner(Bloqueo())
    yield app
    app.edge.poner(Bloqueo())
    app.esperar_bloqueo(False)
    app.morir()
    for pagina in navegador.contexto.pages[1:]:
        pagina.close()


@pytest.fixture
def pagina(navegador):
    return navegador.contexto.new_page()


def test_bloquea_la_web_entera_y_deja_las_demas(app, navegador, pagina):
    assert app.edge.inprivate
    app.bloquear()
    navegador.webs.visitas.clear()
    for direccion in ("video.test", "www.video.test"):
        navegador.ir(pagina, navegador.url(direccion, "/a?b=1"))
        app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))
        app.esperar(lambda: pagina.title() == "Bloqueada")
        assert pagina.inner_text("h1") == "video.test"
        assert "Puedes descansar a las" in pagina.inner_text("#detalle")
        assert not pagina.is_visible("#abrir")
    pagina.goto(navegador.url("novideo.test"))
    assert pagina.title() == "web abierta"
    app.esperar(lambda: len(app.intentos) >= 2)
    app.qtbot.wait(200)  # por si alguno se contara dos veces
    assert app.intentos == ["video.test", "video.test"]
    # Ni siquiera se llega a pedir la página.
    assert set(navegador.webs.visitas) == {"novideo.test"}


def test_la_pestana_abierta_antes_deja_de_poder_usarse(app, navegador, pagina):
    pagina.goto(navegador.url("video.test", "/antes"))
    otra = navegador.contexto.new_page()
    otra.goto(navegador.url("otra.test"))
    app.bloquear()
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))
    assert otra.title() == "web abierta"
    assert app.intentos == []  # ya estaba abierta: no es un intento


def test_en_el_descanso_se_puede_volver_a_la_misma_pagina(app, navegador, pagina):
    app.bloquear("extra")
    navegador.ir(pagina, navegador.url("video.test", "/clase?t=90"))
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))
    app.poner(Bloqueo())
    app.esperar(lambda: pagina.is_visible("#abrir"))
    assert pagina.title() == "Ya puedes entrar"
    pagina.click("#abrir")
    app.esperar(lambda: navegador.esta_en(pagina, "/clase?t=90"))
    assert pagina.url == navegador.url("video.test", "/clase?t=90")
    assert pagina.title() == "web abierta"
    # Se acaba el descanso con la web abierta.
    app.bloquear("entre_bloques")
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))
    app.esperar(lambda: pagina.inner_text("#detalle") == "Se acabó el descanso.")


def test_bloquea_las_webs_que_se_sirven_de_su_copia_guardada(app, navegador, pagina):
    pagina.goto(navegador.url("guardada.test"))
    pagina.evaluate(
        "async () => { await navigator.serviceWorker.register('/sw.js');"
        " await navigator.serviceWorker.ready; }"
    )
    app.esperar(lambda: pagina.evaluate("() => Boolean(navigator.serviceWorker.controller)"))
    pagina.reload()
    assert pagina.title() == "copia guardada"
    pagina.goto("about:blank")
    app.bloquear()
    navegador.ir(pagina, navegador.url("guardada.test"))
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))


def test_un_video_incrustado_en_otra_web_funciona(app, navegador, pagina):
    app.bloquear()
    pagina.goto(navegador.url("campus.test", "/incrustado"))
    app.esperar(lambda: len(pagina.frames) == 2 and pagina.frames[1].title() == "web abierta")
    assert app.intentos == []


def test_bloquea_en_inprivate(app, navegador):
    abrir = "async (url) => (await chrome.windows.create({ incognito: true, url })).tabs[0].id"
    leer = "async (id) => { const t = await chrome.tabs.get(id); return [t.status, t.title]; }"
    libre = navegador.en_extension(abrir, navegador.url("video.test"))
    app.esperar(lambda: navegador.en_extension(leer, libre) == ["complete", "web abierta"])
    app.bloquear()
    app.esperar(lambda: navegador.en_extension(leer, libre)[1] != "web abierta")
    nueva = navegador.en_extension(abrir, navegador.url("video.test"))
    app.esperar(lambda: navegador.en_extension(leer, nueva)[0] == "complete")
    assert navegador.en_extension(leer, nueva)[1] != "web abierta"
    app.esperar(lambda: len(app.intentos) >= 1)
    app.qtbot.wait(200)
    assert app.intentos == ["video.test"]
    for pestana in (libre, nueva):
        navegador.en_extension("(id) => chrome.tabs.remove(id)", pestana)


def test_sin_noticias_de_la_aplicacion_el_bloqueo_caduca(app, navegador, pagina):
    # El reloj de la aplicación va atrasado: su bloqueo de 10 minutos vence en 2 segundos.
    app.reloj.avanzar(timedelta(seconds=2) - CADUCA)
    app.bloquear()
    app.morir()
    navegador.ir(pagina, navegador.url("video.test"))
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))  # matarla no lo levanta al momento
    app.esperar_bloqueo(False)
    pagina.goto(navegador.url("video.test"))
    assert pagina.title() == "web abierta"
    app.reloj = RelojSimulado(datetime.now(UTC))
    app.abrir()


def test_al_reabrir_la_aplicacion_se_conecta_sola(app, navegador, pagina):
    app.bloquear()
    app.morir()
    app.abrir()
    app.esperar_bloqueo(False)  # sin sesión en marcha no hay nada que bloquear
    app.bloquear()
    navegador.ir(pagina, navegador.url("video.test"))
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))


def test_una_visita_cuenta_una_vez(app, navegador):
    """El navegador puede avisar al empezar a navegar, al mostrar la página o en los dos casos."""
    app.bloquear()
    avisar = "([aviso, datos]) => chrome.webNavigation[aviso].dispatch(datos)"
    una, otra = (
        {"tabId": pestana, "frameId": 0, "url": navegador.url("video.test")}
        for pestana in (900001, 900002)
    )
    for aviso, datos in (("onBeforeNavigate", una), ("onCommitted", una), ("onCommitted", otra)):
        navegador.en_extension(avisar, [aviso, datos])
    app.esperar(lambda: len(app.intentos) >= 2)
    app.qtbot.wait(200)
    assert app.intentos == ["video.test", "video.test"]


def test_si_el_puente_se_cierra_lo_vuelve_a_lanzar(app, navegador):
    app.bloquear()
    navegador.en_extension("() => { puerto.disconnect(); puerto = null; }")
    app.esperar(lambda: not app.edge.conectado)
    leer = "async () => (await chrome.alarms.get('conectar')).periodInMinutes"
    assert navegador.en_extension(leer) == 0.5
    # Se adelanta el siguiente intento para no esperar medio minuto.
    adelantar = "() => chrome.alarms.create('conectar', { when: 0, periodInMinutes: 0.5 })"
    navegador.en_extension(adelantar)
    app.esperar(lambda: app.edge.conectado)


def test_ningun_bloqueo_dura_mas_de_diez_minutos_sin_renovarse(app, navegador):
    app.reloj.avanzar(m(600))  # una hora disparatada no lo alarga
    app.bloquear()
    vence = navegador.en_extension(
        "async () => (await chrome.storage.session.get('estado')).estado.vence - Date.now()"
    )
    assert 0 < vence <= CADUCA / timedelta(milliseconds=1)


@pytest.mark.skipif(sys.platform == "win32", reason="Edge protege la lista de extensiones")
def test_al_reabrir_el_navegador_sigue_bloqueando(app, navegador):
    app.bloquear()
    navegador.contexto.new_page()
    navegador.reabrir()
    pagina = navegador.contexto.new_page()
    navegador.ir(pagina, navegador.url("video.test"))  # quizá antes de que se conecte
    app.esperar(lambda: navegador.esta_en(pagina, BLOQUEADA))
    assert app.edge.conectado and app.edge.inprivate
