import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from ayudas import correr, m
from concentracion.datos.almacen import Almacen, Resultado
from concentracion.datos.esquema import MIGRACIONES, EsquemaMasNuevo, migrar
from concentracion.dominio.motor import Motor
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import descartar_final, total_estudio

INICIO = datetime(2027, 1, 11, 9, 0, 0, 123457, tzinfo=UTC)


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "concentracion.db"


@pytest.fixture
def almacen(ruta):
    almacen = Almacen(ruta)
    yield almacen
    almacen.cerrar()


def test_asignatura_no_se_duplica_por_mayusculas_ni_espacios(almacen):
    a = almacen.asignatura("Ética  aplicada ")
    assert a.nombre == "Ética aplicada"
    assert almacen.asignatura("ética aplicada") == a
    assert almacen.asignaturas() == [a]
    with pytest.raises(ValueError):
        almacen.asignatura("  ")


def test_ida_y_vuelta_exacta_con_recorte(almacen):
    reloj, motor = RelojSimulado(INICIO), Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(20))
    motor.suspender(reloj.ahora())
    correr(motor, reloj, m(3))
    motor.reanudar(reloj.ahora())
    correr(motor, reloj, m(15))
    motor.salir(reloj.ahora())
    # Estudio: 20 + 5 de bloque y 10 de extra. Se quitan los últimos 17.
    tramos = descartar_final(motor.tramos, m(17))
    assert total_estudio(tramos) == m(18)
    sesion = almacen.abrir_sesion(almacen.asignatura("Física").id, "Tema 3", m(60), INICIO)
    almacen.cerrar_sesion(sesion, tramos, reloj.ahora().utc, Resultado.CONSEGUIDO)
    assert almacen.tramos(sesion) == tramos
    assert almacen.cerrar_interrumpidas() == []


def test_cierre_brusco_pierde_como_mucho_lo_posterior_al_ultimo_guardado(ruta):
    almacen, reloj, motor = Almacen(ruta), RelojSimulado(INICIO), Motor()
    sesion = almacen.abrir_sesion(almacen.asignatura("Física").id, "", None, INICIO)
    motor.empezar(reloj.ahora())
    for segundo in range(1, 10 * 60 + 15):
        correr(motor, reloj, timedelta(seconds=1))
        if segundo % 15 == 0:
            almacen.guardar_tramos(sesion, motor.tramos_hasta(reloj.ahora()))
    # Sin cerrar nada: otra conexión ve lo mismo que vería la app al reabrir.
    reabierto = Almacen(ruta)
    (interrumpida,) = reabierto.cerrar_interrumpidas()
    assert interrumpida.asignatura == "Física"
    assert interrumpida.fin == INICIO + m(10)
    assert total_estudio(reabierto.tramos(sesion)) == m(10)
    assert reabierto.cerrar_interrumpidas() == []
    reabierto.cerrar()
    almacen.cerrar()


def test_tramos_entre_recorta_al_intervalo(almacen):
    reloj, motor = RelojSimulado(INICIO), Motor()
    motor.empezar(reloj.ahora())
    correr(motor, reloj, m(20))
    sesion = almacen.abrir_sesion(almacen.asignatura("Física").id, "", None, INICIO)
    almacen.guardar_tramos(sesion, motor.tramos_hasta(reloj.ahora()))
    ((nombre, tramo),) = almacen.tramos_entre(INICIO + m(5), INICIO + m(12))
    assert (nombre, tramo.duracion) == ("Física", m(7))
    assert almacen.tramos_entre(INICIO + m(20), INICIO + m(60)) == []


def test_ajustes(almacen):
    assert almacen.ajuste("bloque") is None
    almacen.guardar_ajustes({"bloque": "25"})
    almacen.guardar_ajustes({"bloque": "50"})
    assert almacen.ajuste("bloque") == "50"


def test_migracion_fallida_no_deja_nada_a_medias(ruta):
    con = sqlite3.connect(ruta)
    migrar(con)
    rota = [*MIGRACIONES, "CREATE TABLE nueva (id INTEGER); SELECT * FROM no_existe;"]
    with pytest.raises(sqlite3.Error):
        migrar(con, rota)
    assert con.execute("PRAGMA user_version").fetchone() == (len(MIGRACIONES),)
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'nueva'").fetchall()
    con.close()


def test_rechaza_una_base_de_datos_mas_nueva(ruta):
    con = sqlite3.connect(ruta)
    con.execute(f"PRAGMA user_version = {len(MIGRACIONES) + 1}")
    con.close()
    with pytest.raises(EsquemaMasNuevo):
        Almacen(ruta)
