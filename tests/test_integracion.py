"""Bandeja, mini contador, notas, suspensión y ausencias, con un Windows simulado."""

from datetime import timedelta

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication, QWidget

from ayudas import m
from banco import Banco, SistemaFalso
from concentracion.dominio.motor import Estado
from concentracion.dominio.tramos import TipoTramo, total_estudio
from concentracion.ui.mini import CENTRO, DEPRISA_MS, DESPACIO_MS, EXTREMO
from concentracion.ui.ventana import Ventana


@pytest.fixture
def con_bandeja(banco):
    """Con la espiral. El dibujo, que es como viene, tiene sus pruebas en test_dibujo.py."""
    banco.ventana.hay_bandeja = True
    banco.ventana.ajustes.otra_figura.click()
    return banco


def estado(banco):
    return banco.control.motor.estado


# Notas


def test_nota_rapida_y_verla_en_el_descanso(banco, qtbot):
    marcha, nota = banco.ventana.marcha, banco.ventana.nota
    banco.empezar()
    marcha.nota.emit()
    assert nota.isVisible()
    qtbot.keyClicks(nota.campo, "Mirar  el correo")
    qtbot.keyClick(nota.campo, Qt.Key.Key_Return)
    assert not nota.isVisible()
    assert banco.sistema.activada == 77  # vuelve al programa de antes
    assert estado(banco) is Estado.BLOQUE
    marcha.nota.emit()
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
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=en_las_cifras(v.mini))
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


IZQUIERDO = Qt.MouseButton.LeftButton


def en_las_cifras(mini):
    lado = -1 if mini.a_la_izquierda else 1
    return CENTRO + QPoint(lado * 80, 0)


def arrastrar(qtbot, mini, hasta, desde=CENTRO):
    """Lleva hasta ahí el centro del punto, cogiéndolo por `desde`."""
    qtbot.mousePress(mini, IZQUIERDO, pos=desde)
    qtbot.mouseMove(mini, desde + hasta - mini.centro)
    qtbot.mouseRelease(mini, IZQUIERDO, pos=desde)


def a_la_vista(mini):
    """Lo que se ve, en coordenadas de la pantalla."""
    return mini._forma(0.0 if mini.plegado else 1.0).toRect().translated(mini.pos())


def test_arrastrar_el_mini_recuerda_el_sitio_y_no_abre(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    v.close()
    arrastrar(qtbot, v.mini, QPoint(300, 130), desde=en_las_cifras(v.mini))
    assert not v.isVisible() and not v.mini.plegado
    assert v.mini.centro == QPoint(300, 130)
    banco.soltar()
    otra = Ventana(banco.control, sistema=SistemaFalso())
    qtbot.addWidget(otra)
    assert otra.mini.centro == QPoint(300, 130)
    # Si ese monitor ya no está, vuelve a la pantalla principal.
    otra.mini.colocar(QPoint(90_000, 90_000))
    assert QApplication.primaryScreen().geometry().contains(a_la_vista(otra.mini))


@pytest.mark.parametrize("y", [0, 400, 800])
@pytest.mark.parametrize("x", [0, 100, 400, 700, 800])
def test_el_punto_no_se_mueve_al_desplegar_ni_al_plegar(con_bandeja, qtbot, x, y):
    banco, v = con_bandeja, con_bandeja.ventana
    pantalla = QApplication.primaryScreen().geometry()
    assert pantalla.size() == QSize(800, 800)
    banco.empezar()
    v.close()
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
    assert v.mini.plegado
    arrastrar(qtbot, v.mini, QPoint(x, y))
    punto = v.mini.centro
    assert (punto - QPoint(x, y)).manhattanLength() <= 2 * EXTREMO + 2  # solo si iba al borde
    for plegado in (False, True, False, True):
        qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
        assert v.mini.plegado is plegado
        assert v.mini.centro == punto
        assert pantalla.contains(a_la_vista(v.mini))
    assert not v.isVisible()


def test_se_despliega_hacia_donde_cabe_y_no_cambia_de_lado_sin_motivo(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    v.close()
    lados = []
    for x in (400, 60, 400, 760, 400):
        qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
        arrastrar(qtbot, v.mini, QPoint(x, 300))
        qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
        lados.append(v.mini.a_la_izquierda)
    assert lados == [True, False, False, True, True]


def test_desplegado_no_se_sale_al_arrastrarlo(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    pantalla = QApplication.primaryScreen().geometry()
    banco.empezar()
    v.close()
    for esquina in (QPoint(-50, -50), QPoint(900, -50), QPoint(-50, 900), QPoint(900, 900)):
        arrastrar(qtbot, v.mini, esquina)
        assert pantalla.contains(a_la_vista(v.mini))


def test_el_sitio_guardado_con_la_version_anterior_se_conserva(con_bandeja, qtbot):
    control = con_bandeja.control
    control.guardar_preferencia("mini_sitio", "400,300")  # la esquina del contador de antes
    control.guardar_preferencia("mini_punto", "1")
    otra = Ventana(control, sistema=SistemaFalso())
    qtbot.addWidget(otra)
    assert otra.mini.plegado
    assert otra.mini.centro == QPoint(533, 315)  # donde estaba el punto


def test_el_mini_sale_al_quedar_la_ventana_detras_de_otra(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    segundo = timedelta(seconds=1)
    otra = QWidget()
    qtbot.addWidget(otra)
    otra.show()
    otra.activateWindow()
    qtbot.waitUntil(lambda: not v.isActiveWindow())
    banco.sistema.encima = True
    v.volver()
    assert not v.mini.isVisible()  # sin sesión no hay nada que enseñar

    v.abrir()
    qtbot.waitUntil(v.isActiveWindow)
    banco.empezar("Física")
    banco.pasar(segundo)
    assert not v.mini.isVisible()
    otra.activateWindow()
    qtbot.waitUntil(lambda: not v.isActiveWindow())
    banco.pasar(segundo)
    assert v.mini.isVisible() and v.isVisible()
    # Lo que se mira es el sitio del tiempo.
    contador = v.marcha.contador
    zona = QRect(contador.mapTo(v, QPoint()), contador.size())
    assert len(banco.sistema.mirados) == 5
    assert all(zona.contains(punto) for punto in banco.sistema.mirados)

    # Al lado, con el tiempo a la vista, sobra.
    banco.sistema.encima = False
    banco.pasar(segundo)
    assert not v.mini.isVisible()
    banco.sistema.encima = True
    banco.pasar(segundo)
    assert v.mini.isVisible()
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=en_las_cifras(v.mini))
    qtbot.waitUntil(v.isActiveWindow)
    assert not v.mini.isVisible()  # en el acto, sin esperar al siguiente segundo


def test_el_mini_se_pliega_en_un_punto_y_vuelve(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar("Física")
    v.close()
    qtbot.mouseMove(v.mini, CENTRO)
    assert v.mini.toolTip() == "Minimizar"
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
    assert v.mini.plegado and v.mini.isVisible() and not v.isVisible()
    qtbot.waitUntil(lambda: v.mini._abierto == 0)
    # Donde estaban las cifras ya no hay nada que pulsar.
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=en_las_cifras(v.mini))
    assert v.mini.plegado and not v.isVisible()
    banco.pasar(m(5))
    assert v.mini.isVisible() and v.mini.toolTip() == "Bloque 1, 20:00"
    banco.soltar()
    otra = Ventana(banco.control, sistema=SistemaFalso())
    qtbot.addWidget(otra)
    assert otra.mini.plegado
    qtbot.mouseClick(v.mini, IZQUIERDO, pos=CENTRO)
    assert not v.mini.plegado and not v.isVisible()
    qtbot.waitUntil(lambda: v.mini._abierto == 1)
    assert v.mini.toolTip() == ""
    assert banco.control.preferencia("mini_punto") == "0"


def test_la_espiral_crece_con_el_bloque_y_se_deshace_en_el_descanso(con_bandeja):
    banco, v = con_bandeja, con_bandeja.ventana
    espiral = v.mini.figura
    banco.empezar()
    v.close()
    assert espiral.parte == 0 and not espiral.sin_fin
    banco.pasar(m(5))
    assert espiral.parte == pytest.approx(0.2)
    banco.sistema.se_suspende.emit()
    banco.pasar(m(30))
    assert espiral.parte == pytest.approx(0.2) and not espiral.sin_fin  # en pausa no avanza
    v.marcha.hacer_principal()
    banco.pasar(m(20))
    assert espiral.parte == 1 and espiral.sin_fin  # completa, y sigue
    banco.sistema.se_suspende.emit()
    banco.pasar(m(1))
    assert espiral.parte == 1 and not espiral.sin_fin
    v.marcha.hacer_principal()
    banco.pasar(m(10))
    assert espiral.sin_fin
    v.marcha.hacer_principal()
    assert espiral.parte == 1 and not espiral.sin_fin
    banco.pasar(m(3.5))
    assert espiral.parte == pytest.approx(0.5)
    banco.pasar(m(4))
    assert estado(banco) is Estado.ENTRE_BLOQUES and espiral.parte == 0


def test_la_espiral_solo_se_mueve_a_la_vista(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    assert not v.mini._pulso.isActive()
    v.close()
    assert v.mini._pulso.isActive()
    qtbot.wait(250)
    assert v.mini._pulso.interval() == DESPACIO_MS  # solo late
    banco.pasar(m(25))
    qtbot.waitUntil(lambda: v.mini._pulso.interval() == DEPRISA_MS)
    v.abrir()
    assert not v.mini._pulso.isActive()


def test_el_menos_sale_al_pasar_por_encima(con_bandeja, qtbot):
    banco, v = con_bandeja, con_bandeja.ventana
    banco.empezar()
    v.close()
    v.mini._animacion.stop()
    sin_raton = v.mini.grab().toImage()
    qtbot.mouseMove(v.mini, en_las_cifras(v.mini))
    assert v.mini.grab().toImage() == sin_raton
    qtbot.mouseMove(v.mini, CENTRO)
    assert v.mini.grab().toImage() != sin_raton
    QApplication.sendEvent(v.mini, QEvent(QEvent.Type.Leave))
    assert v.mini.grab().toImage() == sin_raton
    # Al entrar de golpe, sin ningún movimiento después.
    sitio = QPointF(CENTRO)
    QApplication.sendEvent(v.mini, QEnterEvent(sitio, sitio, sitio))
    assert v.mini.grab().toImage() != sin_raton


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
        fijas = ("Abrir", "Nota rápida", "Mini contador", "Salir")
        acciones = [a for a in v.menu.actions() if a.isVisible() and not a.isSeparator()]
        return [a.text() for a in acciones if a.text() not in fijas]

    assert opciones() == []
    banco.empezar()
    assert opciones() == []  # a mitad de bloque no se para
    banco.pasar(m(25))
    assert opciones() == ["Descansar 5 min"]
    banco.sistema.se_suspende.emit()
    assert opciones() == ["Reanudar"]
    v.accion_principal.trigger()
    v.accion_principal.trigger()
    assert opciones() == ["Volver ya"]
    banco.pasar(m(5))
    assert opciones() == ["Seguir"]


# Energía


def test_mantiene_despierto_el_pc_solo_cuando_hace_falta(banco):
    banco.empezar()
    assert banco.sistema.despierto
    banco.sistema.se_suspende.emit()
    assert not banco.sistema.despierto
    banco.ventana.marcha.principal.click()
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


def test_al_actualizar_no_se_pierde_una_sesion(banco, qtbot):
    v = banco.ventana
    banco.empezar()
    banco.pasar(m(10))
    with qtbot.assertNotEmitted(v.salir):
        banco.sistema.cerrar.emit()
        v.terminar()  # en la pantalla de cierre tampoco está guardada
        banco.sistema.cerrar.emit()
    assert v.cierre.isVisible()
    v.guardar(None)
    with qtbot.waitSignal(v.salir):
        banco.sistema.cerrar.emit()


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
    banco.sistema.se_suspende.emit()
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
