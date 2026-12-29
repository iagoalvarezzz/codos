"""Volver antes del descanso guarda lo que faltaba, en minutos enteros, para el siguiente."""

from datetime import timedelta

import pytest

from ayudas import correr, m
from concentracion.dominio.motor import Estado, Motor, minutos_hacia_arriba
from concentracion.dominio.plan import Config, TipoPaso
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import TipoTramo, total_estudio


def s(segundos):
    return timedelta(seconds=segundos)


@pytest.fixture
def reloj():
    return RelojSimulado()


def hasta_el_descanso(motor, reloj, extra):
    """Un bloque de 25 min y `extra` de tiempo extra; luego «Descansar»."""
    if motor.estado is Estado.PREPARADO or motor.estado is Estado.ENTRE_BLOQUES:
        motor.empezar(reloj.ahora())
    correr(motor, reloj, m(25))
    correr(motor, reloj, extra)
    motor.descansar(reloj.ahora())


@pytest.mark.parametrize(
    ("sobra", "guardado"),
    [(s(250), m(5)), (m(3), m(3)), (s(1), m(1)), (s(0), m(0)), (s(-5), m(0))],
)
def test_redondea_hacia_arriba_al_minuto(sobra, guardado):
    assert minutos_hacia_arriba(sobra) == guardado


def test_volver_antes_guarda_lo_que_faltaba_y_lo_suma_al_siguiente(reloj):
    motor = Motor()
    hasta_el_descanso(motor, reloj, m(25))  # 50 min trabajados: tocan 10
    assert motor.duracion_descanso == m(10)
    correr(motor, reloj, s(5 * 60 + 50))
    motor.terminar_descanso(reloj.ahora())  # faltaban 4 min 10 s
    assert motor.estado is Estado.ENTRE_BLOQUES
    assert motor.descanso_guardado == m(5)

    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(25))  # 25 min: tocan 5, más los 5 guardados
    assert motor.descanso_que_toca(reloj.ahora()) == m(10)
    motor.descansar(reloj.ahora())
    assert motor.duracion_descanso == m(10)
    assert motor.descanso_guardado == m(0)


def test_lo_guardado_que_no_se_usa_sigue_guardado(reloj):
    motor = Motor()
    hasta_el_descanso(motor, reloj, m(25))
    correr(motor, reloj, m(5))
    motor.terminar_descanso(reloj.ahora())
    assert motor.descanso_guardado == m(5)

    hasta_el_descanso(motor, reloj, m(0))  # 5 + 5 guardados
    correr(motor, reloj, m(2))
    motor.terminar_descanso(reloj.ahora())
    assert motor.descanso_guardado == m(8)


def test_el_descanso_entero_no_guarda_nada(reloj):
    motor = Motor()
    hasta_el_descanso(motor, reloj, m(25))
    correr(motor, reloj, m(10))
    assert motor.estado is Estado.ENTRE_BLOQUES
    motor.terminar_descanso(reloj.ahora())
    assert motor.descanso_guardado == m(0)


def test_lo_guardado_no_cuenta_como_estudio_ni_como_descanso_hecho(reloj):
    motor = Motor()
    hasta_el_descanso(motor, reloj, m(25))
    correr(motor, reloj, m(4))
    motor.terminar_descanso(reloj.ahora())
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(25))
    motor.salir(reloj.ahora())
    descansos = [t.duracion for t in motor.tramos if t.tipo is TipoTramo.DESCANSO]
    assert descansos == [m(4)]
    assert total_estudio(motor.tramos) == m(75)


def test_con_descanso_largo_tambien_se_suma(reloj):
    motor = Motor(Config(bloques_por_ciclo=2))
    hasta_el_descanso(motor, reloj, m(0))  # 5
    correr(motor, reloj, m(1))
    motor.terminar_descanso(reloj.ahora())  # guarda 4
    hasta_el_descanso(motor, reloj, m(0))  # el largo: 15 + 4
    assert motor.duracion_descanso == m(19)


def test_la_hora_de_terminar_cuenta_lo_guardado(reloj):
    motor = Motor(objetivo=m(100))
    hasta_el_descanso(motor, reloj, m(25))
    correr(motor, reloj, m(2))
    motor.terminar_descanso(reloj.ahora())
    pasos = motor.proyeccion(reloj.ahora())
    primero = next(p for p in pasos if p.tipo is TipoPaso.DESCANSO)
    sin_guardar = Motor(objetivo=m(50)).proyeccion(reloj.ahora())
    base = next(p for p in sin_guardar if p.tipo is TipoPaso.DESCANSO).duracion
    assert primero.duracion == base + m(8)
