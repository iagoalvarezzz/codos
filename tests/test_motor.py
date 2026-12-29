from contextlib import suppress
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ayudas import correr, m
from concentracion.dominio.motor import AccionNoPermitida, Aviso, Estado, Motor
from concentracion.dominio.plan import Config
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import TipoTramo, total_estudio


@pytest.fixture
def reloj():
    return RelojSimulado()


def resumen(motor):
    return [(t.tipo.value, t.duracion / m(1)) for t in motor.tramos]


def test_bloque_de_un_minuto_pasa_a_extra_y_no_descansa_solo(reloj):
    motor = Motor(Config(bloque=m(1)))
    motor.empezar(reloj.ahora())
    assert correr(motor, reloj, m(1)) == [Aviso.FIN_BLOQUE]
    assert motor.estado is Estado.EXTRA
    correr(motor, reloj, m(300))
    assert motor.estado is Estado.EXTRA
    motor.descansar(reloj.ahora())
    assert motor.estado is Estado.DESCANSO
    assert resumen(motor) == [("bloque", 1), ("extra", 300)]


def test_jornada_de_resultado_conocido(reloj):
    """25 de bloque con 5 de pausa en medio, 12 de extra, descanso y otro bloque."""
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(10))
    motor.suspender(reloj.ahora())
    correr(motor, reloj, m(5))
    motor.reanudar(reloj.ahora())
    correr(motor, reloj, m(27))
    motor.descansar(reloj.ahora())
    assert motor.duracion_descanso == m(37) / 5
    correr(motor, reloj, m(10))
    assert motor.estado is Estado.ENTRE_BLOQUES
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(8))
    motor.salir(reloj.ahora())
    assert resumen(motor) == [
        ("bloque", 10),
        ("pausa", 5),
        ("bloque", 15),
        ("extra", 12),
        ("descanso", 7.4),
        ("bloque", 8),
    ]
    assert total_estudio(motor.tramos) == m(45)


def test_descanso_largo_tras_cuatro_bloques(reloj):
    motor = Motor()
    descansos = []
    for _ in range(5):
        motor.empezar(reloj.ahora())
        correr(motor, reloj, m(25))
        motor.descansar(reloj.ahora())
        descansos.append(motor.duracion_descanso / m(1))
        correr(motor, reloj, motor.duracion_descanso)  # entero: volver antes lo guardaría
    assert descansos == [5, 5, 5, 15, 5]


def test_avisa_cada_30_minutos_de_extra(reloj):
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(25))
    assert correr(motor, reloj, m(29)) == []
    assert correr(motor, reloj, m(1)) == [Aviso.SIGUE_EN_MARCHA]
    motor.suspender(reloj.ahora())
    assert correr(motor, reloj, m(60)) == []
    motor.reanudar(reloj.ahora())
    assert correr(motor, reloj, m(65)) == [Aviso.SIGUE_EN_MARCHA] * 2


def test_no_se_puede_descansar_antes_de_cumplir_el_bloque(reloj):
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(24))
    with pytest.raises(AccionNoPermitida):
        motor.descansar(reloj.ahora())


# Objetivo de horas


def test_objetivo_siguiendo_el_plan(reloj):
    motor = Motor(objetivo=m(240))
    inicio = reloj.ahora().utc
    assert motor.fin_estimado(reloj.ahora()) == inicio + m(240 + 7 * 5 + 2 * 15)
    avisos = []
    while Aviso.OBJETIVO_CUMPLIDO not in avisos:
        motor.empezar(reloj.ahora())
        avisos += correr(motor, reloj, motor.duracion_bloque)
        if Aviso.OBJETIVO_CUMPLIDO in avisos:
            break
        motor.descansar(reloj.ahora())
        correr(motor, reloj, motor.duracion_descanso)
    assert motor.estudiado(reloj.ahora()) == m(240)
    assert reloj.ahora().utc == inicio + m(240 + 7 * 5 + 2 * 15)
    assert motor.bloque == 10


def test_retrasar_el_descanso_recalcula_el_resto(reloj):
    motor = Motor(objetivo=m(120))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(50))
    motor.descansar(reloj.ahora())
    assert motor.duracion_descanso == m(10)
    assert motor.restante(reloj.ahora()) == m(70)
    correr(motor, reloj, m(10))
    pasos = [p.duracion / m(1) for p in motor.proyeccion(reloj.ahora())]
    assert pasos == [25, 5, 25, 5, 20]


def test_el_objetivo_no_corta_la_sesion(reloj):
    motor = Motor(objetivo=m(25))
    motor.empezar(reloj.ahora())
    avisos = correr(motor, reloj, m(25))
    assert avisos == [Aviso.FIN_BLOQUE, Aviso.OBJETIVO_CUMPLIDO]
    assert correr(motor, reloj, m(20)) == []
    assert motor.estado is Estado.EXTRA
    assert motor.proyeccion(reloj.ahora()) == []


def test_con_poco_por_delante_propone_terminar_sin_descanso(reloj):
    motor = Motor(objetivo=m(60))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(50))
    assert [(p.tipo.value, p.duracion / m(1)) for p in motor.proyeccion(reloj.ahora())] == [
        ("estudio", 10)
    ]


def test_ampliar_el_objetivo_a_mitad(reloj):
    motor = Motor(objetivo=m(25))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(25))
    motor.cambiar_objetivo(m(60))
    assert motor.restante(reloj.ahora()) == m(35)
    motor.descansar(reloj.ahora())
    correr(motor, reloj, m(5))
    motor.empezar(reloj.ahora())
    assert motor.duracion_bloque == m(35)


def test_la_hora_de_fin_no_se_mueve_si_se_sigue_el_plan(reloj):
    motor = Motor(objetivo=m(180))
    previsto = motor.fin_estimado(reloj.ahora())
    while motor.restante(reloj.ahora()) > m(0):
        motor.empezar(reloj.ahora())
        while motor.estado is Estado.BLOQUE:
            assert motor.fin_estimado(reloj.ahora()) == previsto
            correr(motor, reloj, m(1))
        if motor.restante(reloj.ahora()) > m(0):
            motor.descansar(reloj.ahora())
            while motor.estado is Estado.DESCANSO:
                assert motor.fin_estimado(reloj.ahora()) == previsto
                correr(motor, reloj, timedelta(seconds=20))
    assert reloj.ahora().utc == previsto


# Suspensión y cambios de hora


@pytest.mark.parametrize("mono_cuenta", [True, False])
@pytest.mark.parametrize("con_aviso", [True, False])
def test_suspender_diez_minutos_no_suma(reloj, mono_cuenta, con_aviso):
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(10))
    if con_aviso:
        assert motor.suspender(reloj.ahora()) == [Aviso.PAUSA_POR_SUSPENSION]
    avisos = motor.actualizar(reloj.suspender(m(10), mono_cuenta))
    assert avisos == ([] if con_aviso else [Aviso.PAUSA_POR_SUSPENSION])
    assert motor.estado is Estado.PAUSA
    motor.reanudar(reloj.ahora())
    correr(motor, reloj, m(15))
    motor.salir(reloj.ahora())
    assert resumen(motor) == [("bloque", 10), ("pausa", 10), ("bloque", 15)]


@pytest.mark.parametrize("mono_cuenta", [True, False])
def test_el_descanso_corre_con_el_pc_suspendido(reloj, mono_cuenta):
    motor = Motor(Config(bloque=m(1)))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(1))
    motor.descansar(reloj.ahora())
    motor.suspender(reloj.ahora())
    assert motor.actualizar(reloj.suspender(m(60), mono_cuenta)) == [Aviso.FIN_DESCANSO]
    assert resumen(motor) == [("bloque", 1), ("descanso", 5)]


def test_atrasar_la_hora_del_sistema_no_altera_la_duracion(reloj):
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(10))
    reloj.cambiar_hora(m(-60))
    correr(motor, reloj, m(10))
    motor.salir(reloj.ahora())
    assert total_estudio(motor.tramos) == m(20)


def test_un_ajuste_pequeno_hacia_delante_no_suma_estudio(reloj):
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(10))
    reloj.cambiar_hora(timedelta(seconds=20))
    correr(motor, reloj, m(10))
    motor.salir(reloj.ahora())
    assert total_estudio(motor.tramos) == m(20)


def test_atrasar_la_hora_entre_bloques_no_solapa_tramos(reloj):
    motor = Motor(Config(bloque=m(1)))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(1))
    motor.descansar(reloj.ahora())
    correr(motor, reloj, m(5))
    reloj.cambiar_hora(m(-60))
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(1))
    motor.salir(reloj.ahora())
    assert motor.tramos[-1].inicio == motor.tramos[-2].fin


# Secuencias aleatorias

ACCIONES = ["empezar", "descansar", "terminar_descanso", "reanudar", "suspender"]


@settings(max_examples=400, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.one_of(st.integers(1, 30), st.integers(31, 20_000)),
            st.one_of(st.none(), st.sampled_from(ACCIONES)),
        ),
        max_size=150,
    ),
    st.one_of(st.none(), st.integers(1, 60)),
)
def test_secuencias_aleatorias(pasos, objetivo):
    """El total se compara con una cuenta aparte que no mira los tramos."""
    reloj = RelojSimulado(datetime(2027, 3, 27, 22, 0, tzinfo=UTC))
    config = Config(bloque=m(2), descanso=m(1), descanso_largo=m(3), bloque_minimo=m(1))
    motor = Motor(config, objetivo=m(objetivo) if objetivo else None)
    esperado = timedelta(0)
    for segundos, accion in pasos:
        lapso = timedelta(seconds=segundos)
        if motor.estado in (Estado.BLOQUE, Estado.EXTRA) and lapso <= config.salto_maximo:
            esperado += lapso
        ahora = reloj.avanzar(lapso)
        motor.actualizar(ahora)
        if accion:
            with suppress(AccionNoPermitida):
                getattr(motor, accion)(ahora)
        assert motor.estudiado(ahora) == esperado
    motor.salir(reloj.ahora())
    assert total_estudio(motor.tramos) == esperado
    for antes, despues in zip(motor.tramos, motor.tramos[1:], strict=False):
        assert antes.inicio < antes.fin <= despues.inicio
        if antes.fin < despues.inicio:  # solo hay huecos entre un descanso y un bloque
            assert despues.tipo is TipoTramo.BLOQUE
            assert despues.bloque in (antes.bloque, antes.bloque + 1)  # el mismo, si quedó a medias
