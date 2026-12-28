"""Qué se bloquea, cuándo, y cómo se elige y se cuenta."""

import json
import sqlite3
import tomllib
from datetime import timedelta
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from ayudas import m
from banco import Banco
from concentracion import NOMBRE
from concentracion.datos.almacen import Almacen
from concentracion.datos.esquema import MIGRACIONES, migrar
from concentracion.dominio.bloqueo import Bloqueo, leer_web, mostrar_web
from concentracion.dominio.motor import AccionNoPermitida, Estado
from concentracion.edge import EXTENSION, ORIGEN, PUENTE
from concentracion.edge.instalar import copiar_extension, escribir_manifiesto, version


@pytest.mark.parametrize(
    ("escrito", "web"),
    [
        ("youtube.com", "youtube.com"),
        (" https://www.YouTube.com/watch?v=1#t ", "youtube.com"),
        ("m.youtube.com/shorts", "m.youtube.com"),
        ("http://x.com:8080", "x.com"),
        ("marca.com.", "marca.com"),
        ("elpais.com.es", "elpais.com.es"),
        ("camión.es", "xn--camin-3ta.es"),
        ("www.es", "www.es"),
        ("youtube", None),
        ("", None),
        ("you tube.com", None),
        ("com.es", None),
        ("co.uk", None),
        ("127.0.0.1", None),
        ("localhost", None),
        ("-a.com", None),
        ("a..com", None),
        ("edge://settings", None),
        ("http://[::1", None),
    ],
)
def test_leer_web(escrito, web):
    assert leer_web(escrito) == web


def test_mostrar_web():
    assert mostrar_web("xn--camin-3ta.es") == "camión.es"
    assert mostrar_web("x.com") == "x.com"


# Cuándo


@pytest.fixture
def con_webs(banco):
    banco.control.poner_web("youtube.com")
    banco.control.poner_web("x.com")
    banco.edge.conectar()
    return banco


def pide(banco):
    b = banco.edge.bloqueo
    return b.rotulo if b.activo else None


def test_bloquea_al_estudiar_y_no_en_el_descanso(con_webs):
    banco, marcha = con_webs, con_webs.ventana.marcha
    assert pide(banco) is None
    banco.empezar()
    fin = banco.reloj.ahora().utc + m(25)
    assert banco.edge.bloqueo == Bloqueo(True, ("x.com", "youtube.com"), "bloque", fin)
    banco.pasar(m(25))
    assert pide(banco) == "extra"
    assert banco.edge.bloqueo.hasta is None
    banco.sistema.se_suspende.emit()
    assert pide(banco) == "pausa"
    banco.pasar(m(90))
    assert pide(banco) == "pausa"  # al volver, sigue bloqueando hasta que se reanude
    marcha.hacer_principal()
    marcha.hacer_principal()
    assert banco.control.motor.estado is Estado.DESCANSO
    assert pide(banco) is None
    banco.sistema.se_suspende.emit()
    assert banco.control.motor.estado is Estado.DESCANSO  # el descanso no se congela
    marcha.hacer_principal()
    assert pide(banco) == "entre_bloques"
    marcha.hacer_principal()
    assert pide(banco) == "bloque"
    banco.ventana.marcha.boton_terminar.click()
    assert pide(banco) is None


def test_al_acabar_el_descanso_se_vuelve_a_bloquear_sin_pulsar_nada(con_webs):
    banco = con_webs
    banco.empezar()
    banco.pasar(m(25))
    banco.ventana.marcha.hacer_principal()
    banco.pasar(m(4))
    assert pide(banco) is None
    banco.pasar(m(1))
    assert pide(banco) == "entre_bloques"
    banco.pasar(m(60))
    assert pide(banco) == "entre_bloques"


def test_al_suspender_el_pc_sigue_bloqueando_la_pausa(con_webs):
    con_webs.empezar()
    con_webs.pasar(m(5))
    con_webs.sistema.se_suspende.emit()
    assert pide(con_webs) == "pausa"


def test_salir_levanta_el_bloqueo(qtbot, con_webs, monkeypatch):
    con_webs.empezar()
    cerrado = []
    monkeypatch.setattr(con_webs.edge, "cerrar", lambda: cerrado.append(True))
    con_webs.ventana._acabar()
    assert cerrado == [True]


def test_sin_webs_no_se_pide_nada(banco):
    banco.empezar()
    assert banco.edge.bloqueo == Bloqueo()
    assert not banco.ventana.marcha.webs.isVisible()


def test_la_lista_no_se_cambia_con_el_temporizador_en_marcha(con_webs):
    banco = con_webs
    banco.empezar()
    for _ in range(2):
        with pytest.raises(AccionNoPermitida):
            banco.control.quitar_web("x.com")
        with pytest.raises(AccionNoPermitida):
            banco.control.poner_web("reddit.com")
        banco.pasar(m(25))
        banco.ventana.marcha.hacer_principal()  # tampoco en el descanso
    assert banco.control.webs == ["x.com", "youtube.com"]
    banco.terminar_y_guardar()
    banco.control.quitar_web("x.com")
    assert banco.control.webs == ["youtube.com"]


# Pantallas


def textos(flujo):
    return [flujo.itemAt(i).widget().text() for i in range(flujo.count())]


def abrir_webs(banco):
    banco.ventana.abrir_ajustes()
    banco.ventana.ajustes.webs.emit()
    assert banco.pantalla is banco.ventana.webs
    return banco.ventana.webs


def test_elegir_webs(banco, qtbot):
    webs = abrir_webs(banco)
    assert textos(webs.fichas) == []
    webs.sugerencias.itemAt(0).widget().click()
    assert "+ youtube.com" not in textos(webs.sugerencias)
    qtbot.keyClicks(webs.nueva, "https://www.Marca.com/futbol")
    qtbot.keyClick(webs.nueva, Qt.Key.Key_Return)
    assert textos(webs.fichas) == ["marca.com  ×", "youtube.com  ×"]
    assert webs.nueva.text() == ""
    qtbot.keyClicks(webs.nueva, "marca")
    qtbot.keyClick(webs.nueva, Qt.Key.Key_Return)
    assert webs.problema.isVisible() and webs.nueva.text() == "marca"
    webs.fichas.itemAt(0).widget().click()
    assert banco.control.webs == ["youtube.com"]
    webs.volver.emit()
    assert banco.ventana.ajustes.valores["webs"].text() == "1 web"


def test_conectar_con_edge(banco, qtbot):
    for web in ("a.com", "b.com", "c.com", "d.com", "e.com", "f.com", "g.com", "h.com") * 2:
        banco.control.poner_web("larguisima-para-llenar-la-pantalla-" + web)
    webs = abrir_webs(banco)
    assert webs.pasos.visibleRegion().isEmpty()
    assert webs.conexion.text() == "Sin conectar"
    assert not webs.pasos.isVisible()
    webs.conectar.click()
    assert banco.sistema.edge_preparado == 1
    assert webs.pasos.isVisible()
    # Los pasos se ven enteros sin tener que buscarlos.
    qtbot.waitUntil(
        lambda: webs.pasos.visibleRegion().boundingRect().height() == webs.pasos.height(),
        timeout=1000,
    )
    webs._copiar(webs.carpeta)
    assert QGuiApplication.clipboard().text().replace("\\", "/") == "C:/extension"
    banco.edge.conectar(inprivate=False)
    assert webs.conexion.text() == "Conectado"
    assert not webs.pasos.isVisible() and not webs.conectar.isVisible()
    assert "Permitir en InPrivate" in webs.aviso.text()
    banco.edge.conectar()
    assert not webs.aviso.isVisible()


def test_si_no_se_puede_preparar_la_conexion_lo_dice(banco, monkeypatch):
    def negar():
        raise PermissionError(13, "Acceso denegado")

    monkeypatch.setattr(banco.sistema, "conectar_edge", negar)
    webs = abrir_webs(banco)
    webs.conectar.click()
    assert webs.aviso.text() == "No se ha podido preparar la conexión: Acceso denegado"
    assert webs.conectar.isVisible() and not webs.pasos.isVisible()
    assert not banco.control.preferencia("edge")


def test_dice_si_se_esta_bloqueando_de_verdad(banco):
    inicio, marcha = banco.ventana.inicio, banco.ventana.marcha
    assert not inicio.webs.isVisible()
    banco.control.poner_web("x.com")
    banco.ventana.volver()
    assert inicio.webs.text() == "Edge sin conectar: no se bloquea ninguna web"
    banco.edge.conectar()
    assert inicio.webs.text() == "Al empezar se bloquea 1 web"
    banco.empezar()
    assert marcha.webs.text() == "1 web bloqueada"
    banco.edge.conectar(inprivate=False)
    assert marcha.webs.text() == "1 web bloqueada, salvo en InPrivate"
    banco.edge.conectar(conectado=False)
    assert marcha.webs.text() == "Edge sin conectar: no se bloquea ninguna web"
    banco.pasar(m(25))
    marcha.principal.click()
    assert marcha.webs.text() == ""


# Intentos


def test_intentos_en_el_cierre_y_en_el_diario(con_webs):
    banco, v = con_webs, con_webs.ventana
    banco.edge.intento.emit("x.com")  # sin sesión no cuenta
    banco.empezar()
    for web in ("youtube.com", "x.com", "youtube.com"):
        banco.pasar(m(1))
        banco.edge.intento.emit(web)
    v.marcha.boton_terminar.click()
    assert v.cierre.intentos.text() == "Intentos bloqueados: youtube.com 2 · x.com 1"
    v.cierre.boton_guardar.click()

    banco.reloj.avanzar(timedelta(days=1))
    banco.empezar()
    banco.edge.intento.emit("x.com")
    banco.edge.intento.emit("x.com")
    banco.pasar(m(1))
    banco.terminar_y_guardar()
    v.abrir_diario()
    assert v.diario.intentos() == [("x.com", "3"), ("youtube.com", "2")]
    v.diario.barras.elegir(2)  # miércoles, el primer día
    assert v.diario.intentos() == [("youtube.com", "2"), ("x.com", "1")]
    banco.empezar()
    banco.pasar(m(1))
    v.marcha.boton_terminar.click()
    assert not v.cierre.intentos.isVisible()


# Datos y archivos


def test_la_lista_se_conserva_al_reabrir(qtbot, tmp_path):
    banco = Banco(qtbot, tmp_path / "prueba.db")
    banco.control.poner_web("x.com")
    banco.almacen.cerrar()
    almacen = Almacen(tmp_path / "prueba.db")
    assert almacen.webs() == ["x.com"]
    almacen.cerrar()


def test_actualizar_desde_la_fase_1_conserva_los_datos(tmp_path):
    con = sqlite3.connect(tmp_path / "antigua.db")
    migrar(con, MIGRACIONES[:2])
    con.execute("INSERT INTO nota (hora, texto) VALUES (0, 'Comprar cuerdas')")
    con.commit()
    con.close()
    almacen = Almacen(tmp_path / "antigua.db")
    assert [n.texto for n in almacen.notas_pendientes()] == ["Comprar cuerdas"]
    assert almacen.webs() == []
    almacen.cerrar()


def test_archivos_para_edge(tmp_path):
    import base64
    import hashlib

    extension = copiar_extension(tmp_path)
    copiar_extension(tmp_path)  # se repite en cada arranque
    manifiesto = json.loads((extension / "manifest.json").read_text(encoding="utf-8"))
    # Con la misma versión en los dos sitios, la aplicación sabe cuándo hay que recargarla.
    proyecto = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert manifiesto["version"] == version() == tomllib.loads(proyecto)["project"]["version"]
    assert manifiesto["name"] == NOMBRE
    # El identificador que Edge calcula con la clave es el que se deja entrar en el puente.
    resumen = hashlib.sha256(base64.b64decode(manifiesto["key"])).hexdigest()[:32]
    assert "".join(chr(ord("a") + int(c, 16)) for c in resumen) == EXTENSION
    for nombre in ("fondo.js", "bloqueada.html", "icono.png", "unbounded_black.ttf"):
        assert (extension / nombre).exists()
    # La extensión no puede leer ni cambiar el contenido de las páginas.
    assert "host_permissions" not in manifiesto and "content_scripts" not in manifiesto
    ruta = escribir_manifiesto(tmp_path, tmp_path / "Codos.exe")
    contenido = json.loads(ruta.read_text(encoding="utf-8"))
    assert contenido["name"] == PUENTE and contenido["allowed_origins"] == [ORIGEN]
