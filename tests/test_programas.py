"""Qué programas se cierran, cuándo, y que nada se cierre sin avisar ni sin permiso."""

import sqlite3
from datetime import timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ayudas import m
from concentracion.datos.almacen import Almacen
from concentracion.datos.esquema import MIGRACIONES, migrar
from concentracion.dominio.motor import AccionNoPermitida, Estado
from concentracion.dominio.programas import Orden, Programa, Reglas, Vigilante, es_del_sistema
from concentracion.ui.aviso import AvisoCierre, juntar

DISCORD = Programa("discord.exe", "Discord")
STEAM = Programa("steam.exe", "Steam")
WORD = Programa("winword.exe", "Word")


def s(segundos):
    return timedelta(seconds=segundos)


# Qué se cierra


def test_lista_de_bloqueados_y_de_permitidos():
    bloqueados = Reglas(False, (DISCORD,))
    assert bloqueados.prohibe("discord.exe") and not bloqueados.prohibe("winword.exe")
    permitidos = Reglas(True, (WORD,))
    assert permitidos.prohibe("discord.exe") and not permitidos.prohibe("winword.exe")


@pytest.mark.parametrize("permitir", [False, True])
def test_una_lista_vacia_no_cierra_nada(permitir):
    assert not Reglas(permitir).prohibe("discord.exe")


def test_solo_se_fuerza_lo_marcado_y_nunca_con_la_lista_de_permitidos():
    lista = (Programa("discord.exe", "Discord", forzar=True), STEAM)
    assert Reglas(False, lista).forzados == {"discord.exe"}
    assert Reglas(True, lista).forzados == set()


@pytest.mark.parametrize(
    ("ruta", "del_sistema"),
    [
        ("", True),  # no se ha podido identificar
        (r"C:\Windows\explorer.exe", True),
        (r"c:\WINDOWS\System32\notepad.exe", True),
        (r"C:\Windows\SystemApps\Shell_cw5n1h2txyewy\StartMenu.exe", True),
        (r"C:\Program Files\Windows Defender\MSASCuiL.exe", True),
        (r"C:\ProgramData\Microsoft\Windows Defender\Platform\4.18\MsMpEng.exe", True),
        (r"C:\Program Files\Common Files\microsoft shared\ink\TabTip.exe", True),
        (r"C:\Program Files\WindowsApps\MicrosoftWindows.Client.WebExperience_1\W.exe", True),
        (r"C:\Program Files\WindowsApps\Microsoft.SecHealthUI_1000\SecHealthUI.exe", True),
        (r"C:\Program Files\WindowsApps\Microsoft.WindowsNotepad_11\Notepad.exe", False),
        (r"C:\Program Files\WindowsApps\SpotifyAB.SpotifyMusic_1\Spotify.exe", False),
        (r"C:\Users\ana\AppData\Local\Discord\app-1.0\Discord.exe", False),
        (r"C:\Windows Games\juego.exe", False),
        (r"D:\Windows\juego.exe", False),
    ],
)
def test_lo_que_es_de_windows_no_se_toca(ruta, del_sistema):
    assert es_del_sistema(ruta, r"C:\Windows") is del_sistema


# Cuándo


def ordenes(vigilante, segundo, *abiertos):
    return [(o.value, p.exe) for o, p in vigilante.revisar(s(segundo), abiertos)]


def test_diez_segundos_y_pide_el_cierre():
    v = Vigilante(Reglas(False, (DISCORD,)))
    assert ordenes(v, 0) == []
    assert ordenes(v, 1, DISCORD, WORD) == [("intento", "discord.exe")]
    assert v.por_cerrar(s(4)) == [(DISCORD, s(7))]
    assert ordenes(v, 10, DISCORD) == []
    assert ordenes(v, 11, DISCORD) == [("pedir", "discord.exe")]
    assert v.por_cerrar(s(11)) == []


def test_lo_que_ya_estaba_abierto_se_cierra_pero_no_es_un_intento():
    v = Vigilante(Reglas(False, (DISCORD,)))
    assert ordenes(v, 0, DISCORD) == []
    assert ordenes(v, 10, DISCORD) == [("pedir", "discord.exe")]


def test_si_no_se_cierra_no_se_mata_y_se_vuelve_a_pedir_con_aviso():
    """Está preguntando si guardar, o se ha pulsado «Cancelar»."""
    v = Vigilante(Reglas(False, (WORD,)))
    ordenes(v, 0, WORD)
    pedidos = [t for t in range(1, 200) if ordenes(v, t, WORD) == [("pedir", "winword.exe")]]
    assert pedidos == [10, 80, 150]  # un minuto después, otros diez segundos de aviso
    assert v.por_cerrar(s(199)) == []


def test_forzar_espera_otros_diez_segundos():
    v = Vigilante(Reglas(False, (Programa("discord.exe", "Discord", forzar=True),)))
    dadas = {t: o for t in range(60) if (o := ordenes(v, t, DISCORD))}
    assert dadas == {10: [("pedir", "discord.exe")], 20: [("forzar", "discord.exe")]}


def test_cerrarlo_y_volver_a_abrirlo_es_otro_intento():
    v = Vigilante(Reglas(False, (DISCORD,)))
    ordenes(v, 0)
    ordenes(v, 1, DISCORD)
    assert ordenes(v, 11, DISCORD) == [("pedir", "discord.exe")]
    assert ordenes(v, 12) == []
    assert ordenes(v, 13, DISCORD) == [("intento", "discord.exe")]
    assert v.por_cerrar(s(13)) == [(DISCORD, s(10))]


def test_cambiar_de_ventana_al_arrancar_no_da_mas_tiempo():
    v = Vigilante(Reglas(False, (DISCORD,)))
    ordenes(v, 0)
    ordenes(v, 1, DISCORD)
    assert ordenes(v, 3) == [] and v.por_cerrar(s(3)) == []
    assert ordenes(v, 4, DISCORD) == []
    assert v.por_cerrar(s(4)) == [(DISCORD, s(7))]


def test_si_windows_no_deja_se_dice_una_vez_y_se_sigue_probando_sin_avisar():
    v = Vigilante(Reglas(False, (DISCORD,)))
    ordenes(v, 0, DISCORD)
    assert ordenes(v, 10, DISCORD) == [("pedir", "discord.exe")]
    assert v.no_se_deja("discord.exe")
    assert not v.no_se_deja("discord.exe")
    assert ordenes(v, 69, DISCORD) == []
    assert ordenes(v, 70, DISCORD) == [("pedir", "discord.exe")]
    assert v.por_cerrar(s(70)) == []


exes = st.sampled_from(["a.exe", "b.exe", "c.exe"])
listas = st.dictionaries(exes, st.booleans())
momentos = st.lists(st.tuples(st.integers(1, 15), st.sets(exes)), max_size=60)


@given(st.booleans(), listas, momentos)
def test_nunca_se_cierra_sin_avisar_diez_segundos(permitir, lista, pasos):
    reglas = Reglas(permitir, tuple(Programa(e, e, f) for e, f in lista.items()))
    v = Vigilante(reglas)
    ahora, avisados, pedidos = 0, {}, {}
    for lapso, abiertos in pasos:
        ahora += lapso
        dadas = v.revisar(s(ahora), [Programa(e, e) for e in sorted(abiertos)])
        for orden, programa in dadas:
            exe = programa.exe
            assert exe in abiertos and reglas.prohibe(exe)
            if orden is Orden.PEDIR:
                assert ahora - avisados.pop(exe) >= 10
                pedidos[exe] = ahora
            elif orden is Orden.FORZAR:
                assert lista[exe] and not permitir
                assert ahora - pedidos.pop(exe) >= 10
        a_la_vista = {p.exe for p, _ in v.por_cerrar(s(ahora))}
        for exe in a_la_vista:
            avisados.setdefault(exe, ahora)


# Con la aplicación entera


@pytest.fixture
def con_discord(banco):
    banco.control.poner_programa(DISCORD)
    return banco


def test_aviso_en_menos_de_dos_segundos_y_cierre_a_los_diez(con_discord):
    banco, aviso = con_discord, con_discord.ventana.aviso
    banco.empezar()
    banco.segundos(5)
    banco.sistema.abrir_programa("Discord")
    banco.segundos(1.5)
    assert aviso.isVisible()
    assert aviso.programas.text() == "Discord" and aviso.rotulo.text() == "SE CIERRA EN"
    assert aviso.segundos.text() in ("9", "10")
    banco.segundos(8)
    assert banco.sistema.pedidos == [] and "Discord" in banco.sistema.programas
    banco.segundos(2.5)
    assert banco.sistema.pedidos == ["discord.exe"]
    assert not aviso.isVisible()
    banco.segundos(120)
    assert banco.sistema.pedidos == ["discord.exe"] and banco.sistema.forzados == []


def test_el_aviso_no_quita_el_teclado(con_discord):
    aviso = con_discord.ventana.aviso
    assert aviso.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert aviso.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert aviso.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_el_aviso_crece_para_que_quepan_los_nombres(qtbot):
    aviso = AvisoCierre()
    qtbot.addWidget(aviso)
    altos = []
    for cuantos in (1, 4, 1):
        largos = [Programa(f"{i}.exe", f"Programa de nombre largo {i}") for i in range(cuantos)]
        aviso.poner([(p, s(9.2)) for p in largos])
        QApplication.processEvents()
        nombres = aviso.programas
        assert nombres.height() == nombres.heightForWidth(nombres.width())
        assert aviso.segundos.text() == "10"
        altos.append(aviso.height())
    assert altos[0] == altos[2] < altos[1]


def test_un_documento_sin_guardar_no_se_pierde(banco):
    banco.control.poner_programa(WORD)
    banco.sistema.programas = {"WinWord": "pregunta"}
    banco.empezar()
    banco.segundos(200)
    assert banco.sistema.pedidos == ["winword.exe"] * 3
    assert banco.sistema.forzados == [] and "WinWord" in banco.sistema.programas


def test_forzar_alcanza_al_que_se_esconde(banco):
    banco.sistema.abrir_programa("Discord", "se esconde")
    banco.control.poner_programa(DISCORD)
    banco.empezar()
    banco.segundos(60)
    assert banco.sistema.escondidos and banco.sistema.forzados == []
    banco.terminar_y_guardar()

    banco.sistema.abrir_programa("Discord", "se esconde")
    banco.control.poner_programa(Programa("discord.exe", "Discord", forzar=True))
    banco.empezar()
    banco.segundos(15)
    assert banco.sistema.escondidos and banco.sistema.forzados == []
    banco.segundos(10)
    assert banco.sistema.forzados == ["discord.exe"] and not banco.sistema.escondidos


def test_el_descanso_libera_y_al_volver_se_cierra(con_discord):
    banco, marcha = con_discord, con_discord.ventana.marcha
    banco.empezar()
    banco.pasar(m(25))
    assert banco.control.motor.estado is Estado.EXTRA
    banco.sistema.abrir_programa("Discord")
    banco.segundos(3)
    assert banco.ventana.aviso.isVisible()  # en el tiempo extra también
    marcha.hacer_principal()
    assert not banco.ventana.aviso.isVisible()
    banco.segundos(60)
    assert banco.sistema.pedidos == []
    banco.pasar(m(4))
    banco.segundos(1)  # los 3 segundos de tiempo extra alargan un poco el descanso
    assert banco.control.motor.estado is Estado.ENTRE_BLOQUES
    banco.segundos(3)
    assert banco.ventana.aviso.isVisible() and banco.sistema.pedidos == []
    # Ni empezar el bloque ni suspender el PC vuelven a contar desde el principio.
    marcha.hacer_principal()
    banco.segundos(4)
    banco.sistema.se_suspende.emit()
    banco.segundos(5)
    assert banco.sistema.pedidos == ["discord.exe"]


def test_terminar_quita_el_aviso(con_discord):
    banco = con_discord
    banco.sistema.abrir_programa("Discord")
    banco.empezar()
    assert banco.ventana.aviso.isVisible()
    banco.ventana.marcha.boton_terminar.click()
    assert not banco.ventana.aviso.isVisible()
    banco.reloj.avanzar(s(30))
    banco.ventana.hide()  # esconder o enseñar la ventana también sincroniza
    assert banco.sistema.pedidos == []


def test_salir_con_la_ventana_escondida_quita_el_aviso(con_discord):
    banco = con_discord
    banco.sistema.abrir_programa("Discord")
    banco.empezar()
    banco.ventana.hide()
    assert banco.ventana.aviso.isVisible()
    banco.ventana._acabar()
    assert not banco.ventana.aviso.isVisible()


def test_solo_permitidos(banco):
    banco.control.solo_permitidos = True
    banco.control.poner_programa(WORD)
    banco.sistema.programas = {"WinWord": "cierra", "Discord": "cierra", "Steam": "cierra"}
    banco.empezar()
    assert banco.ventana.aviso.programas.text() == "Discord y Steam"
    assert banco.ventana.aviso.rotulo.text() == "SE CIERRAN EN"
    banco.segundos(12)
    assert banco.sistema.programas == {"WinWord": "cierra"}


def test_abierto_como_administrador(con_discord, monkeypatch):
    banco, globos = con_discord, []
    monkeypatch.setattr(banco.ventana, "_globo", lambda *textos: globos.append(textos))
    banco.sistema.abrir_programa("Discord", "no se deja")
    banco.empezar()
    banco.segundos(200)
    assert globos == [("No puedo cerrar Discord", "Está abierto como administrador. Ciérralo tú.")]


@pytest.mark.parametrize(
    "al_cerrar, avisos, queda", [("no se deja", 0, False), ("ni a la fuerza", 1, True)]
)
def test_como_administrador_y_a_la_fuerza(banco, monkeypatch, al_cerrar, avisos, queda):
    """Pedir el cierre falla, pero forzarlo puede ir bien: hasta entonces no se dice nada."""
    globos = []
    monkeypatch.setattr(banco.ventana, "_globo", lambda *textos: globos.append(textos))
    banco.control.poner_programa(Programa("discord.exe", "Discord", forzar=True))
    banco.sistema.abrir_programa("Discord", al_cerrar)
    banco.empezar()
    banco.segundos(15)
    assert globos == [] and "Discord" in banco.sistema.programas
    banco.segundos(185)
    assert len(globos) == avisos
    assert ("Discord" in banco.sistema.programas) == queda


def test_sin_programas_ni_se_mira(banco, monkeypatch):
    monkeypatch.setattr(banco.sistema, "programas_abiertos", lambda _: pytest.fail("Ha mirado"))
    banco.empezar()
    banco.segundos(5)
    assert not banco.ventana.marcha.programas.isVisible()


def test_los_intentos_se_cuentan_con_las_webs(con_discord):
    banco, v = con_discord, con_discord.ventana
    banco.control.poner_web("camión.es")
    banco.sistema.abrir_programa("Discord")  # ya estaba abierto: no es un intento
    banco.empezar()
    banco.segundos(15)
    for _ in range(2):
        banco.sistema.abrir_programa("Discord")
        banco.segundos(15)
    banco.edge.intento.emit("xn--camin-3ta.es")
    v.marcha.boton_terminar.click()
    assert v.cierre.intentos.text() == "Intentos bloqueados: Discord 2 · camión.es 1"
    v.cierre.boton_guardar.click()
    v.abrir_diario()
    assert v.diario.intentos() == [("Discord", "2"), ("camión.es", "1")]


# Pantallas


def textos(flujo):
    return [flujo.itemAt(i).widget().text() for i in range(flujo.count())]


def lineas(pantalla):
    caja = pantalla.lineas
    return [
        [caja.itemAt(i).widget().layout().itemAt(j).widget() for j in range(n)]
        for i in range(caja.count())
        for n in [caja.itemAt(i).widget().layout().count()]
    ]


def abrir_programas(banco):
    banco.ventana.abrir_ajustes()
    banco.ventana.ajustes.programas.emit()
    assert banco.pantalla is banco.ventana.programas
    return banco.ventana.programas


def test_elegir_programas(banco):
    banco.sistema.programas = {"Discord": "cierra", "Chrome": "cierra"}
    banco.sistema.instalados = [Programa("chrome.exe", "Chrome"), Programa("opera.exe", "Opera")]
    p = abrir_programas(banco)
    assert lineas(p) == [] and not p.nota_forzar.isVisible()
    assert textos(p.abiertos) == ["+ Chrome", "+ Discord"]
    assert textos(p.navegadores) == ["+ Opera"]  # Chrome ya está arriba
    p.abiertos.itemAt(1).widget().click()
    p.navegadores.itemAt(0).widget().click()
    assert textos(p.abiertos) == ["+ Chrome"]
    assert not p.zona_navegadores.isVisible()
    [(nombre, forzar, _), (_, _, quitar)] = lineas(p)
    assert nombre.text() == "Discord" and p.nota_forzar.isVisible()
    assert not forzar.isChecked()  # desactivado al principio
    forzar.click()
    assert banco.control.reglas.forzados == {"discord.exe"}
    assert lineas(p)[0][1].isChecked()
    quitar.click()
    assert [x.exe for x in banco.control.programas] == ["discord.exe"]
    p.volver.emit()
    assert banco.ventana.ajustes.valores["programas"].text() == "1 bloqueado"


def test_lo_que_se_abre_aparece_sin_volver_a_entrar(banco):
    p = abrir_programas(banco)
    assert p._reloj.isActive()
    banco.sistema.abrir_programa("Steam")
    p.mirar()
    assert textos(p.abiertos) == ["+ Steam"]
    ficha = p.abiertos.itemAt(0).widget()
    p.mirar()
    assert p.abiertos.itemAt(0).widget() is ficha  # sin cambios no se rehace
    p.volver.emit()
    assert not p._reloj.isActive()


def test_cada_modo_tiene_su_lista(banco):
    banco.sistema.programas = {"Discord": "cierra"}
    banco.sistema.instalados = [Programa("opera.exe", "Opera")]
    banco.control.poner_programa(STEAM)
    p = abrir_programas(banco)
    assert p.zona_navegadores.isVisible()
    p.modos[True].click()
    assert not p.zona_navegadores.isVisible()  # con esta lista ya se cierran
    assert p.modos[True].isChecked() and not p.modos[False].isChecked()
    assert lineas(p) == [] and "no se cierra nada" in p.explicacion.text()
    p.abiertos.itemAt(0).widget().click()
    assert [len(x) for x in lineas(p)] == [2]  # aquí no hay nada que forzar
    p.modos[False].click()
    assert [x[0].text() for x in lineas(p)] == ["Steam"]
    p.modos[False].click()  # pulsar el que ya está no lo desmarca
    assert p.modos[False].isChecked()


@pytest.mark.parametrize(
    ("permitir", "cuantos", "ajustes", "inicio", "marcha"),
    [
        (False, 1, "1 bloqueado", "Al empezar se cierra 1 programa", "1 programa bloqueado"),
        (False, 2, "2 bloqueados", "Al empezar se cierran 2 programas", "2 programas bloqueados"),
        (True, 1, "Solo 1", "Al empezar se cierra todo menos 1 programa", None),
        (True, 2, "Solo 2", "Al empezar se cierra todo menos 2 programas", None),
        (True, 0, "Ninguno", "", ""),
    ],
)
def test_se_dice_lo_que_va_a_pasar(banco, permitir, cuantos, ajustes, inicio, marcha):
    banco.control.solo_permitidos = permitir
    for programa in (DISCORD, STEAM)[:cuantos]:
        banco.control.poner_programa(programa)
    v = banco.ventana
    v.abrir_ajustes()
    assert v.ajustes.valores["programas"].text() == ajustes
    v.volver()
    assert v.inicio.programas.text() == inicio
    assert v.inicio.programas.isVisible() == bool(inicio)
    banco.empezar()
    if marcha is None:
        marcha = inicio.replace("Al empezar se cierra todo", "Todo cerrado")
    assert v.marcha.programas.text() == marcha
    banco.pasar(m(25))
    v.marcha.principal.click()
    assert v.marcha.programas.text() == ""


def test_juntar():
    assert juntar(["A"]) == "A"
    assert juntar(["A", "B", "C"]) == "A, B y C"
    assert juntar(["A", "B", "C", "D"]) == "A, B, C y D"
    assert juntar(["A", "B", "C", "D", "E"]) == "A, B, C y 2 más"


# Datos


def test_las_listas_no_se_cambian_con_el_temporizador_en_marcha(con_discord):
    banco = con_discord
    banco.empezar()
    for _ in range(2):
        with pytest.raises(AccionNoPermitida):
            banco.control.quitar_programa("discord.exe")
        with pytest.raises(AccionNoPermitida):
            banco.control.poner_programa(STEAM)
        with pytest.raises(AccionNoPermitida):
            banco.control.solo_permitidos = True
        banco.pasar(m(25))
        banco.ventana.marcha.hacer_principal()  # tampoco en el descanso
    assert banco.control.reglas == Reglas(False, (DISCORD,))


def test_actualizar_desde_la_fase_2_conserva_los_datos(tmp_path):
    con = sqlite3.connect(tmp_path / "antigua.db")
    migrar(con, MIGRACIONES[:3])
    con.execute("INSERT INTO web (dominio) VALUES ('x.com')")
    con.commit()
    con.close()
    almacen = Almacen(tmp_path / "antigua.db")
    assert almacen.webs() == ["x.com"]
    assert almacen.programas("bloquear") == []
    almacen.guardar_programas("bloquear", [Programa("a.exe", "Á & B", True)])
    almacen.cerrar()
    almacen = Almacen(tmp_path / "antigua.db")
    assert almacen.programas("bloquear") == [Programa("a.exe", "Á & B", True)]
    assert almacen.programas("permitir") == []
    almacen.cerrar()
