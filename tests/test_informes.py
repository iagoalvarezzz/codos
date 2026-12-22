from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from ayudas import m
from concentracion.dominio.informes import dia_de, totales
from concentracion.dominio.tramos import TipoTramo, Tramo

MADRID = ZoneInfo("Europe/Madrid")


def tramo(inicio, fin, tipo=TipoTramo.BLOQUE):
    a = datetime.fromisoformat(inicio).replace(tzinfo=MADRID).astimezone(UTC)
    b = datetime.fromisoformat(fin).replace(tzinfo=MADRID).astimezone(UTC)
    return Tramo(tipo, a, b, 1)


def test_reparte_la_medianoche_y_solo_cuenta_estudio():
    tramos = [
        ("Física", tramo("2027-01-11 23:30", "2027-01-12 00:20")),
        ("Física", tramo("2027-01-12 00:20", "2027-01-12 00:30", TipoTramo.PAUSA)),
        ("Química", tramo("2027-01-12 10:00", "2027-01-12 10:25")),
        ("Física", tramo("2027-01-12 11:00", "2027-01-12 11:10", TipoTramo.EXTRA)),
    ]
    assert totales(tramos, MADRID) == {
        date(2027, 1, 11): {"Física": m(30)},
        date(2027, 1, 12): {"Física": m(30), "Química": m(25)},
    }


def test_hora_de_cambio_de_dia_a_las_cuatro():
    tramos = [("Física", tramo("2027-01-12 03:00", "2027-01-12 05:00"))]
    assert totales(tramos, MADRID, hora_cambio=4) == {
        date(2027, 1, 11): {"Física": m(60)},
        date(2027, 1, 12): {"Física": m(60)},
    }


@pytest.mark.parametrize(
    ("inicio", "fin", "horas"),
    [
        ("2027-03-28 00:00", "2027-03-29 00:00", 23),
        ("2027-10-31 00:00", "2027-11-01 00:00", 25),
    ],
)
def test_los_dias_de_cambio_de_hora_duran_23_y_25_horas(inicio, fin, horas):
    dia = date.fromisoformat(inicio[:10])
    assert totales([("Física", tramo(inicio, fin))], MADRID) == {dia: {"Física": m(60 * horas)}}


def test_dia_de_usa_la_hora_local():
    assert dia_de(datetime(2027, 1, 11, 23, 30, tzinfo=UTC), MADRID) == date(2027, 1, 12)
