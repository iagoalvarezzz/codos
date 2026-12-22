from datetime import UTC, datetime, timedelta

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from ayudas import m
from concentracion.control import Control
from concentracion.datos.almacen import Almacen, Resultado
from concentracion.dominio.motor import AccionNoPermitida, Estado
from concentracion.dominio.plan import Config
from concentracion.dominio.reloj import RelojSimulado
from concentracion.dominio.tramos import total_estudio
from concentracion.ui.dialogos import DialogoAjustes, DialogoCierre
from concentracion.ui.textos import largo, reloj
from concentracion.ui.ventana import Ventana


class Banco:
    """Ventana real con reloj simulado: `pasar` hace lo que haría el temporizador."""

    def __init__(self, qtbot, ruta):
        self.reloj = RelojSimulado(datetime(2027, 1, 13, 12, 0, tzinfo=UTC))
        self.almacen = Almacen(ruta)
        self.control = Control(self.almacen, self.reloj)
        self.ventana = Ventana(self.control, self.almacen.cerrar_interrumpidas())
        qtbot.addWidget(self.ventana, before_close_func=lambda _: self.soltar())
        self.ventana.show()

    def soltar(self):
        """Para que cerrar la ventana al acabar la prueba no pregunte nada."""
        self.control.motor = None

    def empezar(self, asignatura="Física", objetivo="", horas=0.0):
        self.ventana.asignatura.setCurrentText(asignatura)
        self.ventana.objetivo.setText(objetivo)
        self.ventana.horas.setValue(horas)
        self.ventana.boton_empezar.click()
        self.ventana.temporizador.stop()  # el tiempo lo lleva la prueba

    def pasar(self, lapso: timedelta):
        while lapso > timedelta(0):
            paso = min(lapso, timedelta(seconds=20))
            self.reloj.avanzar(paso)
            self.ventana.latido()
            lapso -= paso


@pytest.fixture
def banco(qtbot, tmp_path):
    banco = Banco(qtbot, tmp_path / "prueba.db")
    yield banco
    banco.almacen.cerrar()


def responder_cierre(monkeypatch, recorte=0, resultado=None, aceptar=True):
    def exec_(dialogo):
        dialogo.recorte_min.setValue(recorte)
        if resultado:
            dialogo.opciones[resultado].setChecked(True)
        dialogo.accept() if aceptar else dialogo.reject()
        return dialogo.result()

    monkeypatch.setattr(DialogoCierre, "exec", exec_)


def test_sesion_completa_con_recorte(banco, monkeypatch):
    v = banco.ventana
    assert not v.boton_empezar.isEnabled()
    banco.empezar("Física", "Tema 3", 2)
    assert v.titulo.text() == "Física: Tema 3"
    assert not v.boton_principal.isVisible()
    banco.pasar(m(25))
    assert v.aviso.text().startswith("Bloque cumplido")
    banco.pasar(m(25))
    assert v.contador.text() == "+25:00"
    assert v.boton_principal.text() == "Descansar 10 min"
    v.boton_principal.click()
    banco.pasar(m(10))
    assert v.boton_principal.text() == "Empezar bloque de 25 min"
    v.boton_principal.click()
    banco.pasar(m(5))
    assert v.contador.text() == "20:00"
    v.boton_pausar.click()
    banco.pasar(m(5))
    assert v.estado.text() == "En pausa"
    v.boton_principal.click()
    banco.pasar(m(5))
    responder_cierre(monkeypatch, recorte=8, resultado=Resultado.A_MEDIAS)
    v.boton_terminar.click()
    # 50 + 10 de estudio, menos 8.
    assert v.total_hoy.text() == "Hoy: 52 min"
    assert v.paginas.currentIndex() == 0
    assert total_estudio(banco.almacen.tramos(1)) == m(52)


def test_llegar_al_objetivo_avisa_y_deja_seguir(banco):
    banco.empezar(horas=0.5)
    banco.pasar(m(30))
    assert banco.ventana.aviso.text().startswith("Has llegado a 30 min")
    banco.pasar(m(30))
    assert banco.control.motor.estado is Estado.EXTRA
    assert banco.ventana.aviso.text() == "Sigue contando: 30 min de tiempo extra."


def test_cerrar_el_dialogo_con_la_x_guarda_la_sesion_entera(banco, monkeypatch):
    banco.empezar()
    banco.pasar(m(12))
    responder_cierre(monkeypatch, recorte=5, aceptar=False)
    banco.ventana.boton_terminar.click()
    assert banco.ventana.total_hoy.text() == "Hoy: 12 min"
    assert banco.almacen.cerrar_interrumpidas() == []


def test_salir_con_sesion_en_marcha_pregunta(banco, monkeypatch):
    banco.empezar()
    banco.pasar(m(3))
    no, si = QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *_: no)
    assert not banco.ventana.close()
    assert banco.control.en_marcha
    monkeypatch.setattr(QMessageBox, "question", lambda *_: si)
    responder_cierre(monkeypatch)
    assert banco.ventana.close()
    assert total_estudio(banco.almacen.tramos(1)) == m(3)


def test_reabrir_tras_un_cierre_brusco(qtbot, tmp_path):
    roto = Banco(qtbot, tmp_path / "prueba.db")
    roto.empezar("Química")
    roto.pasar(m(7))
    nuevo = Banco(qtbot, tmp_path / "prueba.db")
    assert nuevo.ventana.recuperada.isVisible()
    assert "Química" in nuevo.ventana.recuperada.text()
    assert nuevo.ventana.total_hoy.text() == "Hoy: 7 min"
    roto.almacen.cerrar()
    nuevo.almacen.cerrar()


def test_los_ajustes_se_guardan_y_no_cambian_en_marcha(banco, qtbot):
    dialogo = DialogoAjustes(banco.control.config)
    qtbot.addWidget(dialogo)
    dialogo.cajas["bloque"].setValue(50)
    dialogo.ciclo.setValue(3)
    banco.control.cambiar_config(dialogo.config())
    leida = Control(banco.almacen, banco.reloj).config
    assert leida == Config(bloque=m(50), bloques_por_ciclo=3)
    banco.empezar()
    with pytest.raises(AccionNoPermitida):
        banco.control.cambiar_config(Config())


def test_el_descanso_largo_cuenta_bloques_de_sesiones_del_mismo_dia(banco, monkeypatch):
    responder_cierre(monkeypatch)
    for _ in range(3):
        banco.empezar()
        banco.pasar(m(25))
        banco.ventana.boton_terminar.click()
    banco.empezar("Química")
    banco.pasar(m(25))
    assert banco.ventana.boton_principal.text() == "Descansar 15 min"


def test_el_dialogo_de_cierre_acepta_y_calcula(qtbot):
    dialogo = DialogoCierre(m(90), "Tema 3")
    qtbot.addWidget(dialogo)
    dialogo.recorte_min.setValue(30)
    assert dialogo.resumen.text() == "Estudio: 1 h"
    dialogo.opciones[Resultado.CONSEGUIDO].setChecked(True)
    dialogo.accept()
    assert (dialogo.result(), dialogo.recorte, dialogo.resultado) == (
        QDialog.DialogCode.Accepted,
        m(30),
        Resultado.CONSEGUIDO,
    )


def test_textos():
    assert reloj(timedelta(seconds=59.2), hacia_arriba=True) == "01:00"
    assert reloj(timedelta(seconds=59.2)) == "00:59"
    assert reloj(m(62)) == "1:02:00"
    assert [largo(m(x)) for x in (0, 45, 60, 135)] == ["0 min", "45 min", "1 h", "2 h 15 min"]
