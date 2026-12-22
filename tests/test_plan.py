import pytest

from ayudas import m
from concentracion.dominio.plan import (
    Config,
    TipoPaso,
    duracion_bloque,
    duracion_descanso,
    planificar,
)

C = Config()


@pytest.mark.parametrize(
    ("trabajado", "largo", "esperado"),
    [
        (25, False, 5),
        (50, False, 10),
        (90, False, 18),
        (120, False, 20),
        (5, False, 5),
        (25, True, 15),
        (90, True, 18),
        (120, True, 20),
    ],
)
def test_descanso(trabajado, largo, esperado):
    assert duracion_descanso(C, m(trabajado), largo) == m(esperado)


@pytest.mark.parametrize(
    ("restante", "esperado"),
    [(240, 25), (40, 25), (39, 39), (30, 30), (15, 15), (3, 3), (0, 25), (None, 25)],
)
def test_bloque_absorbe_los_restos_cortos(restante, esperado):
    assert duracion_bloque(C, None if restante is None else m(restante)) == m(esperado)


def test_cuatro_horas():
    pasos = [(p.tipo.value[0], p.duracion / m(1)) for p in planificar(C, m(240))]
    e, d = "e", "d"
    assert pasos == [
        (e, 25), (d, 5), (e, 25), (d, 5), (e, 25), (d, 5), (e, 25), (d, 15),
        (e, 25), (d, 5), (e, 25), (d, 5), (e, 25), (d, 5), (e, 25), (d, 15),
        (e, 25), (d, 5), (e, 15),
    ]  # fmt: skip


@pytest.mark.parametrize("total", [1, 14, 25, 39, 40, 60, 61.5, 120, 333, 600])
def test_el_plan_suma_lo_pedido_y_no_acaba_en_descanso(total):
    pasos = planificar(C, m(total))
    estudio = [p.duracion for p in pasos if p.tipo is TipoPaso.ESTUDIO]
    assert sum(estudio, m(0)) == m(total)
    assert pasos[-1].tipo is TipoPaso.ESTUDIO


def test_configuracion_invalida():
    with pytest.raises(ValueError):
        Config(bloque=m(0))
