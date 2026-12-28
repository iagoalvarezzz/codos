from datetime import UTC, datetime, timedelta

from ayudas import correr, m
from concentracion.dominio.inactividad import Ausencia, DetectorInactividad
from concentracion.dominio.motor import Motor
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import TipoTramo, descartar, estudio_entre, total_estudio

NOCHE = datetime(2027, 1, 11, 21, 50, tzinfo=UTC)


def test_temporizador_olvidado_toda_la_noche():
    """Se va a las 23:00 y vuelve a las 8:00: mover el ratón no debe borrar la ausencia."""
    reloj = RelojSimulado(NOCHE)
    motor, detector = Motor(), DetectorInactividad()
    motor.empezar(reloj.ahora())
    ultima_entrada = reloj.ahora().utc
    for minuto in range(1, 611):
        correr(motor, reloj, m(1), paso=timedelta(seconds=20))
        ahora = reloj.ahora().utc
        if minuto <= 70 or minuto >= 610:
            ultima_entrada = ahora
        detector.observar(ahora, ahora - ultima_entrada)
    motor.salir(reloj.ahora())
    assert total_estudio(motor.tramos) == m(610)

    (ausencia,) = detector.ausencias(reloj.ahora().utc)
    assert ausencia == Ausencia(NOCHE + m(70), NOCHE + m(610))
    assert estudio_entre(motor.tramos, ausencia.desde, ausencia.hasta) == m(540)
    recortados = descartar(motor.tramos, ausencia.desde, ausencia.hasta)
    assert total_estudio(recortados) == m(70)


def test_ausencias_cortas_no_se_sugieren_y_la_que_sigue_abierta_si():
    detector = DetectorInactividad()
    detector.observar(NOCHE, m(0))
    detector.observar(NOCHE + m(29), m(29))
    detector.observar(NOCHE + m(29), m(0))
    assert detector.ausencias(NOCHE + m(29)) == []
    assert detector.ausencias(NOCHE + m(60)) == [Ausencia(NOCHE + m(29), NOCHE + m(60))]


def test_descartar_en_medio_conserva_todo_lo_demas():
    reloj = RelojSimulado(NOCHE)
    motor = Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(20))
    motor.suspender(reloj.ahora())
    correr(motor, reloj, m(10))
    motor.reanudar(reloj.ahora())
    correr(motor, reloj, m(15))
    motor.salir(reloj.ahora())
    # Bloque 0-20, pausa 20-30, bloque 30-35, extra 35-45. Se descarta 15-40.
    recortados = descartar(motor.tramos, NOCHE + m(15), NOCHE + m(40))
    assert [(t.tipo.value, t.original, t.duracion / m(1)) for t in recortados] == [
        ("bloque", None, 15),
        ("descartado", TipoTramo.BLOQUE, 5),
        ("pausa", None, 10),
        ("descartado", TipoTramo.BLOQUE, 5),
        ("descartado", TipoTramo.EXTRA, 5),
        ("extra", None, 5),
    ]
    assert recortados[0].inicio == motor.tramos[0].inicio
    assert recortados[-1].fin == motor.tramos[-1].fin
