"""Bandeja, mini contador, atajos, notas, suspensión y ausencias, con un Windows simulado."""

from datetime import timedelta

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication

from ayudas import m
from banco import Banco, SistemaFalso
from concentracion.dominio.motor import Estado
from concentracion.dominio.tramos import TipoTramo, total_estudio
from concentracion.ui.ventana import Ventana


@pytest.fixture
def con_bandeja(banco):
    banco.ventana.hay_bandeja = True
    return banco


def estado(banco):
    return banco.control.motor.estado


# Atajos


def test_los_atajos_mandan_sobre_la_sesion(banco):
    atajo = banco.sistema.atajo.emit
    assert banco.sistema.registrados["pausar"] == "Ctrl+Alt+P"
    atajo("pausar")  # sin sesión no hace nada malo
    banco.empezar()
    atajo("descansar")  # todavía no toca
    assert estado(banco) is Estado.BLOQUE
    atajo("pausar")
    assert estado(banco) is Estado.PAUSA
    atajo("pausar")
    assert estado(banco) is Estado.BLOQUE
    banco.pasar(m(25))
    atajo("descansar")
    assert estado(banco) is Estado.DESCANSO
    atajo("descansar")
    assert estado(banco) is Estado.ENTRE_BLOQUES
    atajo("descansar")
    assert estado(banco) is Estado.BLOQUE


def pulsar(qtbot, pieza, tecla, modificadores):
    pieza.click()
    qtbot.keyClick(pieza, tecla, modificadores)


def test_cambiar_un_atajo(banco, qtbot):
    ctrl, alt = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.AltModifier
    ajustes, sistema = banco.ventana.ajustes, banco.sistema
    banco.ventana._ir(ajustes)
    pieza = ajustes.atajos["pausar"]
    pieza.click()
    assert sistema.registrados == {}  # si no, saltaría el atajo en vez de leerse
    qtbot.keyClick(pieza, Qt.Key.Key_K)  # sin Ctrl ni Alt no vale
    assert ajustes.valores["pausar"].text() == "Ctrl+Alt+P"
    qtbot.keyClick(pieza, Qt.Key.Key_K, ctrl | alt)
    assert ajustes.valores["pausar"].text() == "Ctrl+Alt+K"
    assert sistema.registrados["pausar"] == "Ctrl+Alt+K"
    assert not ajustes.problema.isVisible()

    pulsar(qtbot, pieza, Qt.Key.Key_D, ctrl | alt)
    assert ajustes.problema.text() == "Ctrl+Alt+D ya es otro atajo."
    pulsar(qtbot, pieza, Qt.Key.Key_E, ctrl | alt)
    assert "escribe un carácter" in ajustes.problema.text()
    sistema.ocupadas = {"Ctrl+Alt+J"}
    pulsar(qtbot, pieza, Qt.Key.Key_J, ctrl | alt)
    assert ajustes.problema.text().startswith("Ctrl+Alt+J: lo usa otro programa")
    pulsar(qtbot, pieza, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    assert sistema.registrados["pausar"] == "Ctrl+Alt+J"
    pulsar(qtbot, pieza, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
    assert "pausar" not in sistema.registrados
    assert ajustes.valores["pausar"].text() == "Sin atajo"


def test_avisa_al_abrir_si_otro_programa_usa_un_atajo(banco, qtbot):
    sistema = SistemaFalso()
    sistema.ocupadas = {"Ctrl+Alt+N"}
    otra = Ventana(banco.control, sistema=sistema)
    qtbot.addWidget(otra)
    assert otra.inicio.aviso.text().startswith("Ctrl+Alt+N: lo usa otro programa")


# Notas


def test_nota_rapida_y_verla_en_el_descanso(banco, qtbot):
    marcha, nota = banco.ventana.marcha, banco.ventana.nota
    banco.empezar()
    banco.sistema.atajo.emit("nota")
    assert nota.isVisible()
    qtbot.keyClicks(nota.campo, "Mirar  el correo")
    qtbot.keyClick(nota.campo, Qt.Key.Key_Return)
    assert not nota.isVisible()
    assert banco.sistema.activada == 77  # vuelve al programa de antes
    assert estado(banco) is Estado.BLOQUE
    banco.sistema.atajo.emit("nota")
    qtbot.keyClicks(nota.campo, "Esto no")
    qtbot.keyClick(nota.campo, Qt.Key.Key_Escape)
    assert not marcha.notas.isVisible()
    banco.pasar(m(25))
    marcha.principal.click()
    assert marcha.notas.isVisible()
    pendientes = banco.control.notas()
    assert [n.texto for n in pendientes] == ["Mirar el correo"]
    marcha.notas._marcar(pendientes[0])
    assert banco.control.notas() == []


def test_una_nota_sin_ver_sigue_pendiente_en_otra_sesion(banco):
    banco.control.anotar("Sin sesión")
    banco.empezar()
    banco.control.anotar("Con sesión")
    banco.pasar(m(5))
    banco.terminar_y_guardar()
    banco.empezar()
    assert [n.texto for n in banco.control.notas()] == ["Sin sesión", "Con sesión"]


# Bandeja y mini contador


def test_la_x_esconde_la_ventana_y_sigue_contando(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar("Física")
    assert not v.mini.isVisible()
    with qtbot.assertNotEmitted(v.salir):
        assert not v.close()
    assert not v.isVisible()
    assert v.mini.isVisible()
    banco.pasar(m(5))
    assert v.bandeja.toolTip() == "Física: bloque 1, 20:00"
    qtbot.mouseClick(v.mini, Qt.MouseButton.LeftButton)
    assert v.isVisible()
    assert not v.mini.isVisible()


def test_la_x_sin_sesion_sale(con_bandeja, qtbot):
    with qtbot.waitSignal(con_bandeja.ventana.salir):
        assert con_bandeja.ventana.close()


def test_salir_desde_la_bandeja_pregunta_y_guarda(con_bandeja, qtbot, monkeypatch):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    banco.pasar(m(6))
    monkeypatch.setattr(Ventana, "_confirmar_salida", lambda _: False)
    with qtbot.assertNotEmitted(v.salir):
        v._pedir_salir()
    monkeypatch.setattr(Ventana, "_confirmar_salida", lambda _: True)
    with qtbot.waitSignal(v.salir):
        v._pedir_salir()
    assert total_estudio(banco.almacen.tramos(1)) == m(6)
    assert not banco.sistema.despierto
    assert banco.almacen.cerrar_interrumpidas() == []


def test_arrastrar_el_mini_recuerda_el_sitio_y_no_abre(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    v.close()
    v.mini.move(100, 100)
    boton = Qt.MouseButton.LeftButton
    qtbot.mousePress(v.mini, boton, pos=QPoint(10, 10))
    qtbot.mouseMove(v.mini, QPoint(60, 40))
    qtbot.mouseRelease(v.mini, boton, pos=QPoint(10, 10))
    assert not v.isVisible()
    assert v.mini.pos() == QPoint(150, 130)
    otra = Ventana(banco.control, sistema=SistemaFalso())
    qtbot.addWidget(otra, before_close_func=lambda _: banco.soltar())
    assert otra.mini.pos() == QPoint(150, 130)
    # Si ese monitor ya no está, vuelve a la pantalla principal.
    otra.mini.colocar(QPoint(90_000, 90_000))
    assert QApplication.primaryScreen().geometry().contains(otra.mini.geometry())


def test_el_mini_se_puede_quitar(con_bandeja):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    v.close()
    v.accion_mini.setChecked(False)
    assert not v.mini.isVisible()
    assert banco.control.preferencia("mini") == "0"


def test_el_menu_ofrece_lo_que_toca(banco):
    v = banco.ventana

    def opciones():
        acciones = (v.accion_principal, v.accion_pausa)
        return [a.text() for a in acciones if a.isVisible()]

    assert opciones() == []
    banco.empezar()
    assert opciones() == ["Pausar"]
    banco.pasar(m(25))
    assert opciones() == ["Descansar 5 min", "Pausar"]
    v.accion_pausa.trigger()
    assert opciones() == ["Reanudar"]
    v.accion_pausa.trigger()
    v.accion_principal.trigger()
    assert opciones() == ["Volver ya", "Pausar"]
    banco.pasar(m(5))
    assert opciones() == ["Seguir"]


# Energía


def test_mantiene_despierto_el_pc_solo_cuando_hace_falta(banco):
    banco.empezar()
    assert banco.sistema.despierto
    banco.sistema.atajo.emit("pausar")
    assert not banco.sistema.despierto
    banco.sistema.atajo.emit("pausar")
    banco.pasar(m(25))
    banco.pasar(m(119))
    assert banco.sistema.despierto
    # Dos horas de tiempo extra parecen un olvido: que Windows lo suspenda si quiere.
    banco.pasar(m(2))
    assert not banco.sistema.despierto
    banco.ventana.marcha.principal.click()
    assert banco.sistema.despierto
    banco.terminar_y_guardar()
    assert not banco.sistema.despierto


def test_suspender_pausa_en_el_acto_y_se_guarda(banco):
    banco.empezar()
    banco.pasar(m(10))
    banco.reloj.avanzar(timedelta(seconds=5))
    banco.sistema.se_suspende.emit()
    # Ya está en disco antes de que el PC se apague, con esos 5 segundos.
    assert total_estudio(banco.almacen.tramos(1)) == m(10) + timedelta(seconds=5)
    banco.reloj.suspender(m(120))
    banco.ventana.marcha.latido()
    assert estado(banco) is Estado.PAUSA
    assert banco.ventana.marcha.detalle.text() == "El PC se suspendió"
    banco.terminar_y_guardar()
    assert total_estudio(banco.almacen.tramos(1)) == m(10) + timedelta(seconds=5)


# Ausencias


def ausentarse(banco, minutos):
    """Pasa el tiempo sin que nadie toque el PC y luego vuelve a moverse el ratón."""
    for _ in range(minutos * 3):
        banco.sistema.quieto += timedelta(seconds=20)
        banco.pasar(timedelta(seconds=20))
    banco.sistema.quieto = timedelta(0)
    banco.ventana.marcha.latido()


def test_al_cerrar_ofrece_quitar_justo_la_ausencia(banco):
    cierre = banco.ventana.cierre
    banco.sistema.quieto = timedelta(0)
    banco.empezar()
    banco.pasar(m(20))
    ausentarse(banco, 35)
    banco.pasar(m(5))
    banco.ventana.marcha.boton_terminar.click()
    assert cierre.total.text() == "1 h"  # no se descuenta nada por su cuenta
    [(ausencia, _, pieza)] = cierre.ausencias
    assert ausencia.hasta - ausencia.desde == m(35)
    assert pieza.text() == "Quitar 35 min"
    pieza.click()
    assert cierre.total.text() == "25 min"
    cierre.pasos.mas.click()
    assert cierre.total.text() == "20 min"
    cierre.boton_guardar.click()
    tramos = banco.almacen.tramos(1)
    assert total_estudio(tramos) == m(20)
    quitado = [t.duracion for t in tramos if t.tipo is TipoTramo.DESCARTADO]
    assert sum(quitado, timedelta(0)) == m(40)


def test_quitar_la_ausencia_y_arrepentirse(banco):
    cierre = banco.ventana.cierre
    banco.sistema.quieto = timedelta(0)
    banco.empezar()
    ausentarse(banco, 40)
    banco.pasar(m(10))
    banco.ventana.marcha.boton_terminar.click()
    for _ in range(4):
        cierre.pasos.mas.click()
    [(_, _, pieza)] = cierre.ausencias
    pieza.click()
    # Quedaban 10 minutos: el recorte del final se ajusta a lo que hay.
    assert cierre.total.text() == "0 min"
    pieza.click()
    assert cierre.total.text() == "40 min"


def test_estudiar_sin_tocar_el_pc_menos_de_media_hora_no_pregunta(banco):
    banco.sistema.quieto = timedelta(0)
    banco.empezar()
    ausentarse(banco, 29)
    banco.ventana.marcha.boton_terminar.click()
    assert banco.ventana.cierre.ausencias == []


def test_una_ausencia_durante_la_pausa_no_cuenta(banco):
    banco.sistema.quieto = timedelta(0)
    banco.empezar()
    banco.pasar(m(5))
    banco.sistema.atajo.emit("pausar")
    ausentarse(banco, 60)
    banco.ventana.marcha.boton_terminar.click()
    assert banco.ventana.cierre.ausencias == []


# Arranque


def test_abrir_con_windows(banco):
    ajustes = banco.ventana.ajustes
    assert ajustes.valores["arranque"].text() == "No"
    ajustes.arranque.click()
    assert banco.sistema.arranque
    assert ajustes.valores["arranque"].text() == "Sí"
    ajustes.arranque.click()
    assert not banco.sistema.arranque


def test_apagar_windows_guarda_sin_preguntar(qtbot, tmp_path):
    banco = Banco(qtbot, tmp_path / "prueba.db")
    banco.empezar()
    banco.pasar(m(3))
    banco.reloj.avanzar(timedelta(seconds=8))
    banco.control.guardar()  # lo que se conecta al aviso de cierre de sesión
    assert total_estudio(banco.almacen.tramos(1)) == m(3) + timedelta(seconds=8)
    banco.almacen.cerrar()
