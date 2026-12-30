from datetime import timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ayudas import m
from concentracion.dominio.estricto import FRASE, Salida
from concentracion.dominio.motor import AccionNoPermitida, Estado
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import total_estudio
from concentracion.ui.ventana import Ventana


@pytest.fixture
def estricto(banco):
    banco.control.estricto = True
    return banco


@given(st.floats(0, 200), st.sampled_from([FRASE, "", "quiero", FRASE + " ya"]))
def test_hacen_falta_la_espera_y_la_frase(segundos, escrito):
    reloj = RelojSimulado()
    salida = Salida(reloj.ahora())
    reloj.avanzar(timedelta(seconds=segundos))
    pasada = timedelta(seconds=segundos) >= timedelta(seconds=60)
    assert salida.permite(escrito, reloj.ahora()) == (pasada and escrito == FRASE)


@pytest.mark.parametrize(
    "escrito", ["quiero dejar de estudiar", "  QUIERO  dejar de estudiar. ", FRASE]
)
def test_no_hay_que_escribirla_al_milimetro(escrito):
    reloj = RelojSimulado()
    salida = Salida(reloj.ahora())
    assert salida.permite(escrito, reloj.avanzar(timedelta(seconds=60)))


def test_adelantar_la_hora_de_windows_no_acorta_la_espera():
    reloj = RelojSimulado()
    salida = Salida(reloj.ahora())
    reloj.cambiar_hora(timedelta(hours=1))
    assert salida.falta(reloj.ahora()) == timedelta(seconds=60)


def test_salir_exige_la_espera_y_la_frase(estricto):
    ventana = estricto.ventana
    salida = ventana.salida
    estricto.empezar(minutos=120)
    estricto.pasar(m(10))
    ventana.marcha.boton_terminar.click()
    assert estricto.pantalla is salida
    assert salida.contador.text() == "01:00"
    assert ventana.focusWidget() is salida.campo  # se puede escribir sin pulsar nada
    salida.campo.setText(FRASE)
    estricto.segundos(59)
    assert not salida.boton_terminar.isEnabled()
    salida.campo.returnPressed.emit()
    assert estricto.pantalla is salida
    salida.campo.clear()
    estricto.segundos(1)
    assert salida.contador.text() == "00:00"
    assert not salida.boton_terminar.isEnabled()
    salida.campo.setText(FRASE)
    salida.boton_terminar.click()
    assert estricto.pantalla is ventana.cierre
    ventana.cierre.boton_guardar.click()
    # El minuto de espera también se ha estudiado: el tiempo no se para hasta salir.
    assert total_estudio(estricto.almacen.tramos(1)) == m(11)


def test_seguir_estudiando_y_volver_a_pedirlo_empieza_de_cero(estricto):
    ventana, salida = estricto.ventana, estricto.ventana.salida
    estricto.empezar(minutos=120)
    estricto.pedir_salida()
    salida.boton_seguir.click()
    assert estricto.pantalla is ventana.marcha
    assert estricto.control.motor.estado is Estado.BLOQUE
    ventana.marcha.boton_terminar.click()
    assert salida.contador.text() == "01:00"
    assert not salida.campo.text()
    assert not salida.boton_terminar.isEnabled()


@pytest.mark.parametrize(
    ("estado", "minutos"), [("pausa", 120), ("pausa", 0), ("descanso", 120), ("entre_bloques", 120)]
)
def test_suspender_o_descansar_no_lo_salta(estricto, estado, minutos):
    marcha = estricto.ventana.marcha
    estricto.empezar(minutos=minutos)
    estricto.pasar(m(5))
    if estado == "pausa":
        estricto.sistema.se_suspende.emit()
    else:
        estricto.pasar(m(20))
        marcha.principal.click()
    if estado == "entre_bloques":
        estricto.pasar(m(5))
    assert estricto.control.motor.estado.value == estado
    marcha.boton_terminar.click()
    assert estricto.pantalla is estricto.ventana.salida


@pytest.mark.parametrize("se_cumple", [False, True])
def test_descansar_a_mitad_de_bloque_no_lo_salta(estricto, se_cumple):
    marcha = estricto.ventana.marcha
    estricto.empezar()  # sin horas previstas, solo cuesta salir a mitad de bloque
    estricto.pasar(m(25))
    for _ in range(2):  # descansar y volver ya
        marcha.principal.click()
    assert estricto.control.cuesta_salir
    estricto.pasar(m(5))
    marcha.principal.click()
    if se_cumple:
        estricto.pasar(m(5))
        assert estricto.control.motor.estado is Estado.ENTRE_BLOQUES
    assert estricto.control.motor.a_medias
    marcha.boton_terminar.click()
    assert estricto.pantalla is estricto.ventana.salida


@pytest.mark.parametrize(("minutos", "estudio"), [(47, 47), (0, 25)])
def test_a_tiempo_se_termina_sin_mas(estricto, minutos, estudio):
    """Con horas previstas, al cumplirlas. Sin ellas, al acabar el bloque."""
    marcha = estricto.ventana.marcha
    estricto.empezar(minutos=minutos)
    while estricto.control.motor.estudiado(estricto.reloj.ahora()) < m(estudio):
        assert estricto.control.cuesta_salir
        if estricto.control.motor.estado in (Estado.EXTRA, Estado.ENTRE_BLOQUES):
            marcha.principal.click()
        estricto.pasar(m(1))
    marcha.boton_terminar.click()
    assert estricto.pantalla is estricto.ventana.cierre


def test_si_se_cumple_mientras_espera_ya_no_hace_falta(estricto):
    estricto.empezar()
    estricto.pasar(m(24.5))
    estricto.ventana.marcha.boton_terminar.click()
    estricto.segundos(29)
    assert estricto.pantalla is estricto.ventana.salida
    estricto.segundos(1)
    assert estricto.pantalla is estricto.ventana.marcha
    estricto.ventana.marcha.boton_terminar.click()
    assert estricto.pantalla is estricto.ventana.cierre


def test_salir_del_todo_tambien_cuesta(estricto, monkeypatch):
    ventana = estricto.ventana
    monkeypatch.setattr(Ventana, "_confirmar_salida", lambda _: pytest.fail("No debe preguntar"))
    estricto.empezar(minutos=120)
    estricto.pasar(m(5))
    ventana._pedir_salir()
    assert estricto.pantalla is ventana.salida
    estricto.segundos(40)
    # Insistir no reinicia la cuenta ni la salta.
    ventana._pedir_salir()
    assert ventana.salida.contador.text() == "00:20"
    ventana.hay_bandeja = False
    assert not ventana.close()
    assert estricto.control.en_marcha


def test_la_salida_de_emergencia_sigue_disponible(estricto):
    """Matar la aplicación o apagar el PC: se conserva lo estudiado y no queda nada cerrándose."""
    estricto.control.poner_web("x.com")
    estricto.empezar(minutos=120)
    estricto.pasar(m(7))
    estricto.control.guardar()  # lo mismo que al apagar Windows
    estricto.soltar()
    assert total_estudio(estricto.almacen.tramos(1)) == m(7)
    assert len(estricto.almacen.cerrar_interrumpidas()) == 1
    assert estricto.control.bloqueo().webs == ()


def test_negro_mientras_cuenta_y_amarillo_en_pausa(estricto):
    from concentracion.ui.estilo import TINTA

    salida = estricto.ventana.salida
    estricto.empezar(minutos=120)
    estricto.ventana.marcha.boton_terminar.click()
    assert f"background: {TINTA}" in salida.styleSheet().split("}")[0]
    salida.boton_seguir.click()
    estricto.sistema.se_suspende.emit()
    estricto.ventana.marcha.boton_terminar.click()
    assert f"background: {TINTA}" not in salida.styleSheet().split("}")[0]


def test_se_activa_en_ajustes_y_no_se_quita_en_marcha(banco):
    ajustes = banco.ventana.ajustes
    banco.ventana.abrir_ajustes()
    assert not banco.control.estricto
    ajustes.estricto.click()
    assert banco.control.estricto
    assert ajustes.valores["estricto"].text() == "Sí"
    banco.ventana.volver()
    banco.empezar()
    with pytest.raises(AccionNoPermitida):
        banco.control.estricto = False
    assert banco.control.cuesta_salir


def test_sin_modo_estricto_nada_cambia(banco):
    banco.empezar(minutos=120)
    banco.pasar(m(3))
    assert not banco.control.cuesta_salir
    banco.ventana.marcha.boton_terminar.click()
    assert banco.pantalla is banco.ventana.cierre
