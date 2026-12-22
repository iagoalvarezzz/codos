import csv
from datetime import UTC, date, datetime, timedelta

import pytest
from PySide6.QtWidgets import QFileDialog

from ayudas import m
from concentracion.datos.exportar import exportar
from concentracion.ui.diario import lo_que_falta


def leer(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo, delimiter=";"))


def minutos(fila):
    return float(fila["Minutos"].replace(",", "."))


def estudiar(banco, asignatura, duracion, recorte=0):
    banco.empezar(asignatura)
    banco.pasar(duracion)
    banco.ventana.marcha.boton_terminar.click()
    for _ in range(recorte // 5):
        banco.ventana.cierre.pasos.mas.click()
    banco.ventana.cierre.boton_guardar.click()


@pytest.fixture
def exportado(banco, tmp_path, monkeypatch):
    """Exporta desde el Diario y devuelve las líneas."""

    def exportar():
        ruta = tmp_path / "estudio.csv"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(ruta), ""))
        banco.ventana.diario.boton_exportar.click()
        return leer(ruta)

    return exportar


def test_el_csv_suma_lo_mismo_que_el_panel(banco, exportado):
    """Tres semanas con descansos, recortes y una sesión que cruza la medianoche."""
    diario = banco.ventana.diario
    for dia in range(18):
        estudiar(banco, "Física", m(31.4 + dia), recorte=5 * (dia % 3))
        banco.reloj.avanzar(timedelta(hours=11, minutes=5))
        estudiar(banco, "Dibujo; técnico", m(33.7))
        banco.reloj.avanzar(timedelta(hours=13) - m(70 + dia))
    banco.ventana.abrir_diario()
    lineas = exportado()
    assert diario.exportado.text() == "Guardado en estudio.csv"

    semanas = -banco.control.semanas_anteriores()
    assert semanas <= -2
    vistos = 0
    for semana in range(semanas, 1):
        diario.semanas.poner(semana)
        diario._leer()
        for i, dia in enumerate(diario._dias):
            diario.barras.seleccion = i
            diario._pintar(i)
            del_dia = [f for f in lineas if f["Fecha"] == dia.isoformat()]
            vistos += len(del_dia)
            assert {f["Asignatura"] for f in del_dia} == set(diario._semana.get(dia, {}))
            for fila in del_dia:
                panel = diario._semana[dia][fila["Asignatura"]]
                assert minutos(fila) == pytest.approx(panel.total_seconds() / 60, abs=0.005)
    assert vistos == len(lineas)
    # Y el total, contra lo que se ha estudiado de verdad.
    esperado = sum(31.4 + dia - 5 * (dia % 3) + 33.7 for dia in range(18))
    assert sum(map(minutos, lineas)) == pytest.approx(esperado, abs=0.005 * len(lineas))


def test_formato_para_excel_en_espanol(tmp_path):
    ruta = tmp_path / "a.csv"
    exportar(
        ruta,
        {
            date(2027, 1, 14): {"TFG": m(90)},
            date(2027, 1, 13): {"Física": timedelta(minutes=31, seconds=25), "Álgebra": m(5)},
        },
    )
    assert ruta.read_bytes().decode("utf-8") == (
        "\ufeffFecha;Asignatura;Minutos\r\n"
        "2027-01-13;Física;31,42\r\n"
        "2027-01-13;Álgebra;5,00\r\n"
        "2027-01-14;TFG;90,00\r\n"
    )


def test_exportar_se_puede_cancelar_y_dice_si_falla(banco, tmp_path, monkeypatch):
    diario = banco.ventana.diario
    banco.ventana.abrir_diario()
    assert not diario.boton_exportar.isVisible()  # aún no hay nada que exportar
    banco.ventana.volver()
    estudiar(banco, "Física", m(10))
    banco.ventana.abrir_diario()
    assert diario.boton_exportar.isVisible()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: ("", ""))
    diario.boton_exportar.click()
    assert not diario.exportado.isVisible()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_: (str(tmp_path), ""))
    diario.boton_exportar.click()
    assert diario.exportado.text().startswith("No se ha podido guardar")
    assert diario.exportado.isVisible()


@pytest.mark.parametrize(
    ("estudiado", "horas", "texto"),
    [
        (m(0), 0, ""),
        (m(0), 20, "De 20 h. Te faltan 20 h"),
        (m(750), 20, "De 20 h. Te faltan 7 h 30 min"),
        (m(1199.6), 20, "Objetivo de 20 h cumplido"),
        (m(1300), 20, "Objetivo de 20 h cumplido"),
    ],
)
def test_lo_que_falta(estudiado, horas, texto):
    assert lo_que_falta(estudiado, horas) == texto


def test_objetivo_de_la_semana_en_el_diario(banco):
    diario, ajustes = banco.ventana.diario, banco.ventana.ajustes
    estudiar(banco, "Física", m(40))
    banco.ventana.abrir_diario()
    assert not diario.meta.isVisible()
    banco.reloj.avanzar(timedelta(days=7))
    estudiar(banco, "Física", m(30))
    banco.ventana.abrir_ajustes()
    assert ajustes.valores["horas"].text() == "Ninguno"
    for _ in range(2):
        ajustes.pasos["horas"].mas.click()
    assert ajustes.valores["horas"].text() == "2 h"
    banco.ventana.abrir_diario()
    assert diario.meta.text() == "De 2 h. Te faltan 1 h 30 min"
    # El de las semanas pasadas pudo ser otro, así que no se juzgan.
    diario.semanas.menos.click()
    assert diario.total.text() == "40 min"
    assert diario.meta.text() == ""


def test_el_descanso_invita_a_levantarse(banco):
    marcha = banco.ventana.marcha
    banco.empezar()
    assert not marcha.invitacion.isVisible()
    vistas = []
    for _ in range(3):
        banco.pasar(m(25))
        marcha.principal.click()
        assert marcha.invitacion.isVisible()
        vistas.append(marcha.invitacion.text())
        marcha.principal.click()
        assert not marcha.invitacion.isVisible()
        marcha.principal.click()
    assert all(v.startswith("Levántate") for v in vistas)
    assert len(set(vistas)) == 3


def test_el_historial_llega_hasta_hoy(banco):
    estudiar(banco, "Física", m(25))
    assert banco.reloj.ahora().utc > datetime(2027, 1, 13, 12, 0, tzinfo=UTC)
    assert banco.control.historial() == {date(2027, 1, 13): {"Física": m(25)}}
