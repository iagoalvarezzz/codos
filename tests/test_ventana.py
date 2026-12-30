from datetime import UTC, date, datetime, timedelta

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ayudas import m
from banco import Banco
from concentracion.control import Control
from concentracion.datos.almacen import Resultado
from concentracion.dominio.motor import AccionNoPermitida, Estado
from concentracion.dominio.plan import Config
from concentracion.dominio.tramos import total_estudio
from concentracion.ui.estilo import AMARILLO, TINTA
from concentracion.ui.textos import dia_corto, largo, leer_minutos, reloj, semana_corta
from concentracion.ui.ventana import Ventana


def fichas(inicio):
    """Asignaturas a la vista y cuál está elegida. La última pieza es el «+»."""
    piezas = [inicio.fichas.itemAt(i).widget() for i in range(inicio.fichas.count())]
    nombres = [p.accessibleName() for p in piezas[:-1]]
    return nombres, [p.accessibleName() for p in piezas if p.isChecked()]


def test_volver_antes_guarda_el_descanso_y_se_ve(banco):
    marcha = banco.ventana.marcha
    banco.empezar("Física", "Tema 3", 120)
    banco.pasar(m(50))
    assert marcha.principal.text() == "Descansar 10 min"
    marcha.principal.click()
    banco.pasar(timedelta(minutes=5, seconds=50))
    marcha.principal.click()  # «Volver ya» con 4 min 10 s por delante
    assert (marcha.estado.text(), marcha.contador.text()) == ("BLOQUE 2", "25:00")
    assert marcha.principal.text() == "Descansar 5 min"
    banco.pasar(m(25))
    assert marcha.principal.text() == "Descansar 10 min"  # 5 que tocan + 5 guardados


def test_lo_guardado_se_puede_gastar_a_mitad_de_bloque(banco):
    v, marcha = banco.ventana, banco.ventana.marcha
    banco.control.poner_web("youtube.com")
    banco.empezar()
    assert not marcha.principal.isVisible()  # sin minutos guardados no hay botón
    banco.pasar(m(25))
    marcha.principal.click()
    banco.pasar(m(2))
    marcha.principal.click()
    banco.pasar(m(10))
    assert (marcha.estado.text(), marcha.contador.text()) == ("BLOQUE 2", "15:00")
    assert marcha.principal.text() == v.accion_principal.text() == "Descansar 3 min"
    assert v.accion_principal.isVisible()
    assert banco.edge.bloqueo.activo
    marcha.principal.click()
    assert (marcha.estado.text(), marcha.contador.text()) == ("DESCANSO", "03:00")
    assert not banco.edge.bloqueo.activo
    banco.pasar(m(3))
    assert banco.edge.bloqueo.activo  # al acabarse, vuelve todo sin pulsar nada
    assert (marcha.estado.text(), marcha.contador.text()) == ("VUELVE AL BLOQUE", "15:00")
    marcha.principal.click()
    assert (marcha.estado.text(), marcha.contador.text()) == ("BLOQUE 2", "15:00")
    assert not marcha.principal.isVisible() and not v.accion_principal.isVisible()


def test_un_doble_clic_en_volver_ya_no_vuelve_a_descansar(banco):
    """En el mismo sitio sale «Descansar» si han sobrado minutos."""
    v, marcha = banco.ventana, banco.ventana.marcha
    banco.empezar()
    banco.pasar(m(25))
    marcha.principal.click()
    banco.pasar(m(2))
    # A través de la ventana, como el ratón: pulsar, soltar, doble clic y soltar.
    izquierdo, sin_teclas = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    sitio = marcha.principal.mapTo(v, marcha.principal.rect().center())
    QTest.mouseDClick(v.windowHandle(), izquierdo, sin_teclas, sitio)
    assert marcha.estado.text() == "BLOQUE 2"
    assert marcha.principal.text() == "Descansar 3 min"
    QTest.mouseClick(v.windowHandle(), izquierdo, sin_teclas, sitio)
    assert marcha.estado.text() == "DESCANSO"


def test_sesion_completa_con_recorte(banco):
    v, marcha, cierre = banco.ventana, banco.ventana.marcha, banco.ventana.cierre
    assert not v.inicio.boton_empezar.isEnabled()
    banco.empezar("Física", "Tema 3", 120)
    assert banco.pantalla is marcha
    assert (marcha.asignatura.text(), marcha.objetivo.text()) == ("Física", "Tema 3")
    assert marcha.estado.text() == "BLOQUE 1"
    assert not marcha.principal.isVisible()
    banco.pasar(m(25))
    assert marcha.detalle.text() == "Descansa cuando quieras"
    banco.pasar(m(25))
    assert marcha.contador.text() == "25:00"
    assert marcha.principal.text() == "Descansar 10 min"
    marcha.principal.click()
    banco.pasar(m(10))
    assert (marcha.estado.text(), marcha.principal.text()) == ("SIGUIENTE BLOQUE", "Seguir")
    marcha.principal.click()
    banco.pasar(m(5))
    assert marcha.contador.text() == "20:00"
    banco.sistema.se_suspende.emit()
    banco.pasar(m(5))
    assert (marcha.estado.text(), marcha.contador.text()) == ("EN PAUSA", "05:00")
    marcha.principal.click()
    banco.pasar(m(5))
    marcha.boton_terminar.click()
    assert cierre.total.text() == "1 h"
    cierre.pasos.mas.click()
    cierre.pasos.mas.click()
    assert cierre.total.text() == "50 min"
    cierre.respuestas[Resultado.A_MEDIAS].click()
    # 50 + 10 de estudio, menos 10.
    assert banco.pantalla is v.inicio
    assert v.inicio.boton_diario.text() == "Diario · hoy 50 min"
    assert total_estudio(banco.almacen.tramos(1)) == m(50)
    fila = banco.almacen._con.execute("SELECT resultado FROM sesion").fetchone()
    assert fila[0] == Resultado.A_MEDIAS


def test_negro_solo_mientras_se_estudia(banco):
    marcha = banco.ventana.marcha

    def fondo():
        return marcha.grab().toImage().pixelColor(3, 3).name().upper()

    banco.empezar()
    assert fondo() == TINTA
    banco.pasar(m(26))
    assert fondo() == TINTA
    marcha.principal.click()
    assert fondo() == AMARILLO
    banco.pasar(m(6))
    assert banco.control.motor.estado is Estado.ENTRE_BLOQUES
    assert fondo() == AMARILLO
    marcha.principal.click()
    assert fondo() == TINTA
    banco.sistema.se_suspende.emit()
    assert fondo() == AMARILLO


def test_llegar_al_objetivo_avisa_y_deja_seguir(banco, qtbot):
    marcha = banco.ventana.marcha
    banco.empezar(minutos=30)
    banco.pasar(m(29))
    with qtbot.waitSignal(marcha.avisado):
        banco.pasar(m(1))
    assert marcha.detalle.text() == "Has llegado a 30 min"
    banco.pasar(m(30))
    assert banco.control.motor.estado is Estado.EXTRA
    assert marcha.progreso.text() == "Llevas 1 h de 30 min"


def test_avisa_cada_media_hora_de_tiempo_extra(banco, monkeypatch):
    pitidos = []
    monkeypatch.setattr(QApplication, "beep", lambda: pitidos.append(1))
    banco.empezar()
    banco.pasar(m(25))
    assert len(pitidos) == 1
    banco.pasar(m(29))
    assert len(pitidos) == 1
    banco.pasar(m(1))
    assert len(pitidos) == 2
    assert banco.ventana.marcha.detalle.text() == "55 min sin descansar"
    banco.pasar(m(30))
    assert len(pitidos) == 3


def test_cerrar_la_ventana_en_el_cierre_respeta_el_recorte(banco):
    banco.empezar()
    banco.pasar(m(12))
    banco.ventana.marcha.boton_terminar.click()
    banco.ventana.cierre.pasos.mas.click()
    assert banco.ventana.close()
    assert total_estudio(banco.almacen.tramos(1)) == m(7)
    assert banco.almacen.cerrar_interrumpidas() == []


def test_salir_con_sesion_en_marcha_pregunta(banco, monkeypatch):
    banco.empezar()
    banco.pasar(m(3))
    monkeypatch.setattr(Ventana, "_confirmar_salida", lambda _: False)
    assert not banco.ventana.close()
    assert banco.control.en_marcha
    monkeypatch.setattr(Ventana, "_confirmar_salida", lambda _: True)
    assert banco.ventana.close()
    assert total_estudio(banco.almacen.tramos(1)) == m(3)


def test_reabrir_tras_un_cierre_brusco(qtbot, tmp_path):
    roto = Banco(qtbot, tmp_path / "prueba.db")
    roto.empezar("Química")
    roto.pasar(m(7))
    nuevo = Banco(qtbot, tmp_path / "prueba.db")
    inicio = nuevo.ventana.inicio
    assert inicio.aviso.isVisible()
    assert inicio.aviso.text().startswith("La sesión de Química se cortó.")
    assert inicio.boton_diario.text() == "Diario · hoy 7 min"
    roto.almacen.cerrar()
    nuevo.almacen.cerrar()


def test_recuerda_horas_y_asignatura_al_volver_a_abrir(banco, qtbot):
    banco.empezar("Física", minutos=240)
    banco.terminar_y_guardar()
    banco.reloj.avanzar(m(1))
    banco.empezar("Química", minutos=90)
    banco.terminar_y_guardar()
    otra = Ventana(Control(banco.almacen, banco.reloj))
    qtbot.addWidget(otra)
    assert otra.inicio.horas.text() == "1 h 30 min"
    assert fichas(otra.inicio) == (["Química", "Física"], ["Química"])


def test_el_plan_se_ve_antes_de_empezar(banco):
    inicio = banco.ventana.inicio
    banco.horas(240)
    # 10 bloques, 7 descansos de 5 y 2 de 15: 305 min desde las 12:00 UTC.
    fin = (datetime(2027, 1, 13, 12, 0, tzinfo=UTC) + m(305)).astimezone()
    assert inicio.previsto.text() == f"Terminas a las {fin:%H:%M}"
    assert inicio.descansos.text() == "10 bloques · 9 descansos, 1 h 5 min en total"
    banco.horas(0)
    assert inicio.horas.text() == "Libre"


def test_escribir_el_tiempo_a_mano(banco, qtbot):
    inicio = banco.ventana.inicio
    banco.asignatura("Física")
    inicio._crear()
    inicio.horas.setFocus()
    qtbot.wait(5)
    qtbot.keyClicks(inicio.horas, "47")
    # Se ve el reparto antes de confirmar: 25 + 5 de descanso + 22.
    assert inicio.descansos.text() == "2 bloques · 1 descanso de 5 min"
    assert inicio.previsto.text().endswith(":52")
    qtbot.keyClick(inicio.horas, Qt.Key.Key_Return)
    assert inicio.horas.text() == "47 min"
    inicio.pasos.mas.click()
    assert inicio.horas.text() == "1 h"
    banco.escribir(qtbot, "47mins")
    inicio.pasos.menos.click()
    assert inicio.horas.text() == "30 min"
    banco.escribir(qtbot, "47")
    inicio.boton_empezar.click()
    banco.ventana.temporizador.stop()
    marcha = banco.ventana.marcha
    assert marcha.progreso.text().startswith("Llevas 0 min de 47 min")
    banco.pasar(m(25))
    marcha.principal.click()
    banco.pasar(m(5))
    assert marcha.contador.text() == "22:00"


def test_un_tiempo_que_no_se_entiende_no_se_usa(banco, qtbot):
    inicio = banco.ventana.inicio
    banco.asignatura("Física")
    inicio._crear()
    banco.horas(90)
    banco.escribir(qtbot, "abc")
    assert inicio.previsto.text() == "Escribe 47, 1:30 o 2 h"
    assert not inicio.boton_empezar.isEnabled()
    qtbot.keyClick(inicio.horas, Qt.Key.Key_Return)
    assert inicio.horas.text() == "1 h 30 min"
    assert inicio.boton_empezar.isEnabled()
    banco.escribir(qtbot, "99 h")
    qtbot.keyClick(inicio.horas, Qt.Key.Key_Return)
    assert inicio.horas.text() == "12 h"


def test_quitar_una_asignatura_conserva_lo_estudiado(banco):
    inicio = banco.ventana.inicio
    banco.empezar("I&D <b>")
    banco.pasar(m(10))
    banco.terminar_y_guardar()
    banco.asignatura("Física")
    inicio._crear()
    assert fichas(inicio)[1] == ["Física"]
    inicio.quitar("I&D <b>")
    assert fichas(inicio) == (["Física"], ["Física"])
    banco.ventana.abrir_diario()
    assert banco.ventana.diario.lineas() == [("I&D <b>", "10 min")]


def test_mirar_los_ajustes_no_borra_lo_escrito(banco):
    inicio = banco.ventana.inicio
    for nombre in ("Física", "Química"):
        banco.asignatura(nombre)
        inicio._crear()
    inicio._elegir("Física")
    inicio.objetivo.setText("Tema 3")
    inicio.ajustes.emit()
    assert banco.pantalla is banco.ventana.ajustes
    banco.ventana.ajustes.volver.emit()
    assert inicio.objetivo.text() == "Tema 3"
    assert fichas(inicio)[1] == ["Física"]


def test_el_diario_filtra_por_dia(banco, qtbot):
    v = banco.ventana
    banco.empezar("Física")
    banco.pasar(m(20))
    banco.terminar_y_guardar()
    banco.reloj.avanzar(m(24 * 60))
    banco.empezar("Química")
    banco.pasar(m(15))
    banco.terminar_y_guardar()
    v.inicio.boton_diario.click()
    diario = v.diario
    assert (diario.titulo.text(), diario.total.text()) == ("ESTA SEMANA", "35 min")
    assert diario.lineas() == [("Física", "20 min"), ("Química", "15 min")]
    # El 13 de enero de 2027 es miércoles: tercera columna.
    punto = diario.barras.rect().center()
    punto.setX(round(diario.barras.width() * 2.5 / 7))
    qtbot.mouseClick(diario.barras, Qt.MouseButton.LeftButton, pos=punto)
    assert (diario.titulo.text(), diario.total.text()) == ("MIÉRCOLES 13 ENE", "20 min")
    assert diario.lineas() == [("Física", "20 min")]
    qtbot.mouseClick(diario.barras, Qt.MouseButton.LeftButton, pos=punto)
    assert diario.titulo.text() == "ESTA SEMANA"


def test_el_diario_enseña_semanas_anteriores(banco):
    # Miércoles 13, semana vacía en medio y miércoles 27 de enero.
    banco.empezar("Física")
    banco.pasar(m(20))
    banco.terminar_y_guardar()
    banco.reloj.avanzar(timedelta(days=14))
    banco.empezar("Química")
    banco.pasar(m(15))
    banco.terminar_y_guardar()
    banco.ventana.abrir_diario()
    diario = banco.ventana.diario
    assert (diario.titulo.text(), diario.total.text()) == ("ESTA SEMANA", "15 min")
    assert not diario.semanas.mas.isEnabled()
    diario.semanas.menos.click()
    assert (diario.titulo.text(), diario.total.text()) == ("SEMANA PASADA", "0 min")
    assert diario.lineas() == []
    diario.semanas.menos.click()
    assert (diario.titulo.text(), diario.total.text()) == ("11 A 17 ENE", "20 min")
    assert diario.lineas() == [("Física", "20 min")]
    diario.barras.elegir(2)
    assert diario.titulo.text() == "MIÉRCOLES 13 ENE"
    # No hay nada antes, así que no se puede retroceder más.
    assert not diario.semanas.menos.isEnabled()
    banco.ventana.volver()
    banco.ventana.abrir_diario()
    assert diario.titulo.text() == "ESTA SEMANA"


def test_los_ajustes_se_guardan_al_tocarlos_y_no_cambian_en_marcha(banco):
    ajustes = banco.ventana.ajustes
    for _ in range(5):
        ajustes.pasos["bloque"].mas.click()
    ajustes.pasos["bloques_por_ciclo"].menos.click()
    assert ajustes.valores["bloque"].text() == "50 min"
    leida = Control(banco.almacen, banco.reloj).config
    assert leida == Config(bloque=m(50), bloques_por_ciclo=3)
    banco.empezar()
    with pytest.raises(AccionNoPermitida):
        banco.control.cambiar_config(Config())


def test_el_descanso_largo_cuenta_bloques_de_sesiones_del_mismo_dia(banco):
    for _ in range(3):
        banco.empezar()
        banco.pasar(m(25))
        banco.terminar_y_guardar()
    banco.empezar("Química")
    banco.pasar(m(25))
    assert banco.ventana.marcha.principal.text() == "Descansar 15 min"
    # Tras una parada de 15 minutos entre sesiones la cuenta empieza de cero.
    banco.terminar_y_guardar()
    banco.reloj.avanzar(m(15))
    banco.horas(47)
    assert banco.ventana.inicio.descansos.text() == "2 bloques · 1 descanso de 5 min"


def test_con_muchas_asignaturas_se_puede_empezar_igual(banco, qtbot):
    inicio = banco.ventana.inicio
    for i in range(20):
        banco.asignatura(f"Asignatura número {i}")
        inicio._crear()
        # Sin cambiar el tamaño de la ventana: la lista tiene que crecer sola.
        qtbot.wait(5)
        ultima = inicio.fichas.itemAt(inicio.fichas.count() - 1).widget()
        assert ultima.geometry().bottom() < inicio.objetivo.geometry().top()
    banco.ventana.resize(banco.ventana.minimumSize())
    qtbot.wait(5)
    assert inicio.boton_empezar.height() == 64
    assert inicio.boton_diario.geometry().bottom() < inicio.height()


def test_textos():
    assert reloj(timedelta(seconds=59.2), hacia_arriba=True) == "01:00"
    assert reloj(timedelta(seconds=59.2)) == "00:59"
    assert reloj(m(62)) == "1:02:00"
    assert [largo(m(x)) for x in (0, 45, 60, 135)] == ["0 min", "45 min", "1 h", "2 h 15 min"]
    assert dia_corto(date(2027, 1, 16)) == "Sábado 16 ene"


@pytest.mark.parametrize(
    ("escrito", "minutos"),
    [
        ("47", 47), ("47 min", 47), ("47mins", 47), (" 90 Minutos ", 90), ("1:30", 90),
        ("0:05", 5), ("1h30", 90), ("1 h 30 min", 90), ("1,5 h", 90), ("2h", 120),
        ("1 hora 5", 65), ("0", 0), ("Libre", 0),
        ("", None), ("abc", None), ("1:75", None), ("-5", None), ("4 7", None), ("h", None),
    ],
)  # fmt: skip
def test_leer_minutos(escrito, minutos):
    assert leer_minutos(escrito) == minutos


def test_nombre_de_la_semana():
    hoy = date(2027, 1, 13)
    lunes = date(2027, 1, 11)
    nombres = [semana_corta(lunes - timedelta(weeks=n), hoy) for n in (0, 1, 2, 3, 52)]
    assert nombres == [
        "Esta semana", "Semana pasada", "28 dic a 3 ene", "21 a 27 dic", "12 a 18 ene 2026",
    ]  # fmt: skip
