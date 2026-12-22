import sqlite3
from datetime import timedelta

import pytest
from PySide6.QtWidgets import QMenu, QScrollArea

from ayudas import m
from banco import Banco
from concentracion.datos.almacen import Almacen
from concentracion.datos.esquema import MIGRACIONES, migrar
from concentracion.dominio.motor import AccionNoPermitida
from concentracion.dominio.plan import Config
from concentracion.dominio.programas import Programa

DISCORD = Programa("discord.exe", "Discord")
WORD = Programa("word.exe", "Word")


@pytest.fixture
def con_perfil(banco):
    """Física usa el general. La práctica musical tiene bloques de 45 min y otras listas."""
    control = banco.control
    for nombre in ("Física", "Práctica musical"):
        control.nueva_asignatura(nombre)
    control.poner_web("x.com")
    control.poner_programa(DISCORD)
    ajustes = banco.ventana.ajustes
    banco.ventana.abrir_ajustes()
    ajustes.crear_perfil("Práctica musical")
    for _ in range(4):
        ajustes.pasos["bloque"].mas.click()
    control.quitar_web("x.com")
    control.poner_web("youtube.com")
    control.solo_permitidos = True
    control.poner_programa(WORD)
    banco.ventana.volver()
    return banco


def en_uso(banco):
    motor, bloqueo = banco.control.motor, banco.control.bloqueo()
    reglas = banco.control.reglas_ahora()
    return motor.duracion_bloque, bloqueo.webs, reglas.permitir, list(reglas.programas)


def test_cambiar_de_perfil_cambia_listas_y_duraciones(con_perfil):
    con_perfil.empezar("Física")
    assert en_uso(con_perfil) == (m(25), ("x.com",), False, [DISCORD])
    con_perfil.terminar_y_guardar()
    con_perfil.empezar("Práctica musical")
    assert en_uso(con_perfil) == (m(45), ("youtube.com",), True, [WORD])
    con_perfil.terminar_y_guardar()
    con_perfil.empezar("Física")
    assert en_uso(con_perfil) == (m(25), ("x.com",), False, [DISCORD])


def test_la_sesion_usa_el_de_su_asignatura_aunque_se_estuviera_mirando_otro(con_perfil):
    con_perfil.control.elegir_perfil()
    con_perfil.control.iniciar("Práctica musical", "", None)
    assert en_uso(con_perfil) == (m(45), ("youtube.com",), True, [WORD])


def test_al_elegir_asignatura_se_ve_lo_que_va_a_pasar(con_perfil):
    inicio = con_perfil.ventana.inicio
    con_perfil.edge.conectar()
    con_perfil.horas(120)
    inicio._elegir("Física")
    assert inicio.descansos.text().startswith("5 bloques")
    assert inicio.programas.text() == "Al empezar se cierra 1 programa"
    inicio._elegir("Práctica musical")
    assert inicio.descansos.text().startswith("3 bloques")
    assert inicio.programas.text() == "Al empezar se cierra todo menos 1 programa"


def test_crear_un_perfil_desde_el_menu(banco):
    ventana, ajustes = banco.ventana, banco.ventana.ajustes
    for nombre in ("Física", "I+D & TFG", "Práctica musical"):
        banco.control.nueva_asignatura(nombre)
    ventana.inicio.mostrar()
    ventana.abrir_ajustes()
    ajustes.crear_perfil("Física")
    ajustes.otra.click()
    menu = ajustes.findChildren(QMenu)[-1]
    assert [a.text() for a in menu.actions()] == ["I+D && TFG", "Práctica musical"]
    menu.actions()[0].trigger()
    menu.close()
    assert banco.control.perfil == "I+D & TFG"
    assert ajustes.valores["perfil"].text() == "I+D & TFG"
    assert banco.control.perfiles() == ["Física", "I+D & TFG"]


def test_un_perfil_nuevo_empieza_como_el_general(banco):
    control = banco.control
    control.nueva_asignatura("TFG")
    control.cambiar_config(Config(bloque=m(50), bloques_por_ciclo=3))
    control.poner_web("x.com")
    control.poner_programa(Programa("discord.exe", "Discord", forzar=True))
    control.solo_permitidos = True
    control.poner_programa(WORD)
    antes = control.config, control.webs, control.reglas
    control.crear_perfil("TFG")
    assert control.perfil == "TFG"
    assert (control.config, control.webs, control.reglas) == antes
    control.solo_permitidos = False
    assert control.programas == [Programa("discord.exe", "Discord", forzar=True)]
    # Lo que cambie desde ahora en uno no pasa al otro.
    control.quitar_web("x.com")
    control.quitar_programa("discord.exe")
    control.cambiar_config(Config())
    control.elegir_perfil()
    assert (control.config, control.webs, control.reglas) == antes
    control.solo_permitidos = False
    assert control.programas == [Programa("discord.exe", "Discord", forzar=True)]


def test_quitar_el_perfil_vuelve_al_general(con_perfil):
    ventana, control = con_perfil.ventana, con_perfil.control
    ventana.inicio._elegir("Práctica musical")
    ventana.abrir_ajustes()
    assert ventana.ajustes.valores["bloque"].text() == "45 min"
    ventana.ajustes.quitar.click()
    assert ventana.ajustes.valores["bloque"].text() == "25 min"
    assert control.perfiles() == []
    with pytest.raises(ValueError, match="general"):
        control.quitar_perfil()
    con_perfil.empezar("Práctica musical")
    assert en_uso(con_perfil) == (m(25), ("x.com",), False, [DISCORD])
    con_perfil.terminar_y_guardar()
    # Volver a crearlo recupera el que tenía: quitarlo sin querer no pierde las listas.
    control.crear_perfil("Práctica musical")
    con_perfil.empezar("Práctica musical")
    assert en_uso(con_perfil) == (m(45), ("youtube.com",), True, [WORD])


def test_los_perfiles_se_conservan_al_reabrir(qtbot, con_perfil, tmp_path):
    con_perfil.almacen.cerrar()
    otro = Banco(qtbot, tmp_path / "prueba.db")
    assert otro.control.perfiles() == ["Práctica musical"]
    otro.empezar("Práctica musical")
    assert en_uso(otro) == (m(45), ("youtube.com",), True, [WORD])


def test_quitar_la_asignatura_esconde_su_perfil_y_al_volver_lo_recupera(con_perfil):
    control, inicio = con_perfil.control, con_perfil.ventana.inicio
    inicio._elegir("Práctica musical")
    inicio.quitar("Práctica musical")
    assert control.perfiles() == []
    assert control.config == Config()
    con_perfil.asignatura("práctica musical")
    inicio._crear()
    assert control.perfil == "Práctica musical"
    assert control.config.bloque == m(45)


def test_ajustes_de_un_perfil(con_perfil):
    ventana, ajustes = con_perfil.ventana, con_perfil.ventana.ajustes

    def fichas():
        piezas = [ajustes.para.itemAt(i).widget() for i in range(ajustes.para.count())]
        return {p.text(): p for p in piezas}

    ventana.inicio._elegir("Física")
    ventana.abrir_ajustes()
    assert list(fichas()) == ["General", "Práctica musical", "+"]
    assert fichas()["General"].isChecked()
    assert ajustes.estricto.isVisible()
    assert not ajustes.quitar.isVisible()
    fichas()["Práctica musical"].click()
    assert ajustes.valores["bloque"].text() == "45 min"
    assert ajustes.valores["webs"].text() == "1 web"
    # Lo que vale para todas no se cambia desde una sola.
    assert not ajustes.estricto.isVisible()
    assert not ajustes.pasos["horas"].isVisible()
    assert ajustes.quitar.isVisible()
    ajustes.webs.emit()
    assert ventana.webs.para.text() == "Solo para Práctica musical"
    assert ventana.webs.para.isVisible()
    ventana.webs.volver.emit()
    assert ajustes.valores["bloque"].text() == "45 min"
    ajustes.programas.emit()
    assert ventana.programas.para.isVisible()
    ventana.programas.volver.emit()
    fichas()["General"].click()
    ajustes.webs.emit()
    assert not ventana.webs.para.isVisible()


@pytest.mark.parametrize(("cuantas", "se_ven"), [(0, False), (1, False), (2, True)])
def test_los_perfiles_no_se_ven_hasta_que_sirven(banco, cuantas, se_ven):
    for i in range(cuantas):
        banco.control.nueva_asignatura(f"Asignatura {i}")
    banco.ventana.abrir_ajustes()
    assert banco.ventana.ajustes.zona_para.isVisible() is se_ven


def test_los_ajustes_de_diario_caben_sin_desplazar(con_perfil, qtbot):
    con_perfil.ventana.abrir_ajustes()
    qtbot.wait(5)
    zona = con_perfil.ventana.ajustes.findChild(QScrollArea)
    assert zona.verticalScrollBar().maximum() == 0


@pytest.mark.parametrize("todo", [False, True])
def test_los_ajustes_caben_a_lo_ancho(con_perfil, qtbot, todo):
    ventana, ajustes = con_perfil.ventana, con_perfil.ventana.ajustes
    ventana.resize(ventana.minimumSize())
    ventana.abrir_ajustes()
    largo = "Fundamentos de instrumentación electrónica y sus aplicaciones"
    con_perfil.control.nueva_asignatura(largo)
    ajustes.crear_perfil(largo)
    ajustes._elegir_perfil("")
    for estricto in (False, True):
        con_perfil.control.estricto = estricto
        ajustes._pintar()
        ajustes._ver_mas(todo)
        qtbot.wait(5)
        zona = ajustes.findChild(QScrollArea)
        assert zona.widget().minimumSizeHint().width() <= zona.viewport().width()


def test_lo_que_se_usa_menos_queda_detras_de_un_boton(banco):
    banco.ventana.abrir_ajustes()
    ajustes = banco.ventana.ajustes
    largo = ajustes.pasos["descanso_largo"]
    assert ajustes.pasos["bloque"].isVisible()
    assert not largo.isVisible()
    assert not ajustes.arranque.isVisible()
    ajustes.mas.click()
    assert largo.isVisible()
    assert ajustes.arranque.isVisible()
    ajustes.mas.click()
    assert not largo.isVisible()


def test_los_perfiles_no_se_tocan_con_el_temporizador_en_marcha(con_perfil):
    control = con_perfil.control
    con_perfil.empezar("Física")
    for intento in (
        lambda: control.elegir_perfil("Práctica musical"),
        lambda: control.crear_perfil("Física"),
        control.quitar_perfil,
    ):
        with pytest.raises(AccionNoPermitida):
            intento()
    assert control.perfiles() == ["Práctica musical"]


def test_actualizar_desde_la_fase_3_conserva_los_datos(tmp_path):
    ruta = tmp_path / "antigua.db"
    con = sqlite3.connect(ruta)
    migrar(con, MIGRACIONES[:4])
    con.executescript("""
        INSERT INTO ajuste (clave, valor)
            VALUES ('bloque', '3000'), ('programas', 'permitir'), ('atajo_nota', 'Ctrl+Alt+N');
        INSERT INTO web (dominio) VALUES ('x.com'), ('reddit.com');
        INSERT INTO programa (lista, exe, nombre, forzar)
            VALUES ('bloquear', 'discord.exe', 'Discord', 1), ('permitir', 'word.exe', 'Word', 0);
        INSERT INTO asignatura (nombre, clave) VALUES ('Física', 'física');
        INSERT INTO sesion (asignatura_id, inicio) VALUES (1, 0);
        INSERT INTO tramo (sesion_id, orden, bloque, tipo, inicio, fin)
            VALUES (1, 0, 1, 'bloque', 0, 1500000000);
    """)
    con.commit()
    con.close()
    almacen = Almacen(ruta)
    assert almacen.ajuste("bloque") == "3000"
    assert almacen.ajuste("programas") == "permitir"
    assert almacen.ajuste("atajo_nota") is None
    assert almacen.webs() == ["reddit.com", "x.com"]
    assert almacen.programas("bloquear") == [Programa("discord.exe", "Discord", True)]
    assert almacen.programas("permitir") == [WORD]
    assert almacen.perfiles() == []
    assert [t.duracion for t in almacen.tramos(1)] == [timedelta(minutes=25)]
    almacen.cerrar()
