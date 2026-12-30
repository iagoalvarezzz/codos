"""Une el motor con el almacén. No sabe nada de la interfaz."""

from collections import Counter
from collections.abc import Callable, Collection, Iterable
from contextlib import suppress
from datetime import date, datetime, timedelta

from .ajustes import DE_PERFIL, MODO_PROGRAMAS, guardar_config, leer_config
from .datos.almacen import EPOCA, GENERAL, Almacen, Nota, Resultado
from .dominio.bloqueo import Bloqueo, leer_web, mostrar_web
from .dominio.inactividad import UMBRAL, Ausencia, DetectorInactividad
from .dominio.informes import dia_de, inicio_del_dia, totales
from .dominio.motor import AccionNoPermitida, Aviso, Estado, Motor
from .dominio.plan import Config
from .dominio.programas import Orden, Programa, Reglas, Vigilante
from .dominio.reloj import Instante, Reloj
from .dominio.tramos import Tramo, descartar, descartar_final, estudio_entre, total_estudio

GUARDAR_CADA = timedelta(seconds=15)
MIRAR_CADA = timedelta(seconds=1)
# Cómo viene el mini contador: un dibujo aleatorio, no la espiral, con fondo y sin el tiempo.
MINI = {"mini_dibujo": True, "mini_relleno": True, "mini_reloj": False}


def _legible(tipo: str, destino: str) -> str:
    return mostrar_web(destino) if tipo == "web" else destino


class Control:
    def __init__(
        self,
        almacen: Almacen,
        reloj: Reloj,
        sin_entrada: Callable[[], timedelta | None] = lambda: None,
    ) -> None:
        """`sin_entrada` dice cuánto hace que no se toca el teclado ni el ratón."""
        self._almacen = almacen
        self._reloj = reloj
        self._sin_entrada = sin_entrada
        self._detector = DetectorInactividad()
        # Asignatura de la que son los ajustes que se están usando. Vacía si son los generales.
        self.perfil = ""
        self._perfil = GENERAL
        self.config = leer_config(almacen)
        self.motor: Motor | None = None
        self.asignatura = ""
        self.objetivo = ""
        self._sesion_id = 0
        self._webs_sesion: tuple[str, ...] = ()
        self._reglas_sesion = Reglas()
        self._vigilante: Vigilante | None = None
        self._mirado = timedelta(0)
        self._guardado: tuple[Estado, timedelta] | None = None
        self._ciclo: tuple[datetime, int] | None = None

    @property
    def en_marcha(self) -> bool:
        return self.motor is not None

    def ahora(self) -> Instante:
        return self._reloj.ahora()

    def cambiar_config(self, config: Config) -> None:
        self._exigir_parado()
        guardar_config(self._almacen, config, self._perfil)
        self.config = config

    def preferencia(self, clave: str, inicial: str = "") -> str:
        valor = self._almacen.ajuste(clave)
        return inicial if valor is None else valor

    def guardar_preferencia(self, clave: str, valor: str) -> None:
        self._almacen.guardar_ajustes({clave: valor})

    # Ajustes propios de una asignatura

    def perfiles(self) -> list[str]:
        """Las asignaturas que tienen los suyos."""
        return self._almacen.perfiles()

    def elegir_perfil(self, asignatura: str = "") -> None:
        """Desde aquí, la configuración y las listas son las suyas o, si no tiene, las generales."""
        self._exigir_parado()
        self._perfil = self._almacen.perfil(asignatura)
        self.perfil = "" if self._perfil == GENERAL else asignatura
        self.config = leer_config(self._almacen, self._perfil)

    def crear_perfil(self, asignatura: str) -> None:
        self._exigir_parado()
        self._almacen.crear_perfil(asignatura, DE_PERFIL)
        self.elegir_perfil(asignatura)

    def quitar_perfil(self) -> None:
        """La asignatura vuelve a usar los ajustes generales."""
        self._exigir_parado()
        self._almacen.quitar_perfil(self._perfil)
        self.elegir_perfil()

    @property
    def figura_mini(self) -> str:
        """La que lleva el mini contador: «dibujo», «espiral» o ninguna si no se quiere ver."""
        if self.preferencia("mini", "1") == "0":
            return ""
        return "dibujo" if self.del_mini("mini_dibujo") else "espiral"

    def cambiar_figura_mini(self) -> None:
        """La siguiente: dibujo, espiral y ninguna."""
        figura = self.figura_mini
        self.guardar_preferencia("mini", "0" if figura == "espiral" else "1")
        if figura != "espiral":
            self.guardar_preferencia("mini_dibujo", "0" if figura else "1")

    def del_mini(self, clave: str) -> bool:
        return self.preferencia(clave, "1" if MINI[clave] else "0") == "1"

    def alternar_del_mini(self, clave: str) -> None:
        self.guardar_preferencia(clave, "0" if self.del_mini(clave) else "1")

    # Modo estricto y objetivo de la semana

    @property
    def estricto(self) -> bool:
        return self.preferencia("estricto") == "1"

    @estricto.setter
    def estricto(self, valor: bool) -> None:
        self._exigir_parado()
        self.guardar_preferencia("estricto", "1" if valor else "0")

    @property
    def cuesta_salir(self) -> bool:
        return self.en_marcha and self.estricto and self.motor.antes_de_tiempo(self.ahora())

    @property
    def horas_semana(self) -> int:
        """Las que se quieren estudiar cada semana. 0 si no hay objetivo."""
        return int(self.preferencia("horas_semana", "0"))

    @horas_semana.setter
    def horas_semana(self, valor: int) -> None:
        self.guardar_preferencia("horas_semana", str(valor))

    # Asignaturas y horas

    def asignaturas(self) -> list[str]:
        return [a.nombre for a in self._almacen.asignaturas()]

    def nueva_asignatura(self, nombre: str) -> str:
        return self._almacen.asignatura(nombre).nombre

    def quitar_asignatura(self, nombre: str) -> None:
        self._almacen.archivar_asignatura(nombre)

    @property
    def previsto(self) -> timedelta | None:
        """Las horas elegidas la última vez. None es estudiar sin límite."""
        minutos = int(self._almacen.ajuste("previsto_min") or 120)
        return timedelta(minutes=minutos) if minutos > 0 else None

    @previsto.setter
    def previsto(self, valor: timedelta | None) -> None:
        # -1 y no 0, para no confundirlo con un ajuste que nunca se guardó.
        minutos = -1 if valor is None else round(valor.total_seconds() / 60)
        self._almacen.guardar_ajustes({"previsto_min": str(minutos)})

    def ciclo_inicial(self) -> int:
        """Bloques de la sesión anterior que ya cuentan para el descanso largo.

        Si desde entonces ha pasado lo que dura ese descanso, ya se ha descansado.
        """
        if self._ciclo is None:
            return 0
        fin, bloques = self._ciclo
        ahora = self.ahora().utc
        seguido = ahora - fin < self.config.descanso_largo and dia_de(ahora) == dia_de(fin)
        return bloques if seguido else 0

    def iniciar(self, asignatura: str, objetivo: str, previsto: timedelta | None) -> None:
        if self.en_marcha:
            raise AccionNoPermitida("Ya hay una sesión en marcha")
        ficha = self._almacen.asignatura(asignatura)
        self.elegir_perfil(ficha.nombre)
        motor = Motor(self.config, previsto, self.ciclo_inicial())
        ahora = self.ahora()
        self._sesion_id = self._almacen.abrir_sesion(ficha.id, objetivo, previsto, ahora.utc)
        motor.empezar(ahora)
        self._detector = DetectorInactividad()
        self._observar(ahora)
        self.motor, self.asignatura, self.objetivo = motor, ficha.nombre, objetivo.strip()
        self._webs_sesion, self._reglas_sesion = tuple(self.webs), self.reglas
        self._guardado = (motor.estado, ahora.mono)

    def actualizar(self) -> list[Aviso]:
        ahora = self.ahora()
        self._observar(ahora)
        avisos = self.motor.actualizar(ahora)
        self._guardar_si_toca(ahora)
        return avisos

    def accion(self, nombre: str) -> list[Aviso]:
        """Ejecuta «empezar», «descansar», «volver», «reanudar» o «suspender».

        Si el estado cambió justo antes del clic, la acción se ignora.
        """
        ahora = self.ahora()
        avisos = self.motor.actualizar(ahora)
        with suppress(AccionNoPermitida):
            avisos += getattr(self.motor, nombre)(ahora)
        self._guardar_si_toca(ahora)
        return avisos

    def terminar(self) -> timedelta:
        """Para el tiempo y devuelve el estudio total, aún sin recortar."""
        ahora = self.ahora()
        if self.motor.estado is not Estado.CERRADA:
            self.motor.salir(ahora)
            self._almacen.guardar_tramos(self._sesion_id, self.motor.tramos)
        return total_estudio(self.motor.tramos)

    def ausencias(self) -> list[tuple[Ausencia, timedelta]]:
        """Ratos sin tocar el PC que han contado como estudio, y cuánto han contado."""
        ratos = self._detector.ausencias(self.ahora().utc)
        pares = [(a, estudio_entre(self.motor.tramos, a.desde, a.hasta)) for a in ratos]
        return [(a, estudio) for a, estudio in pares if estudio >= UMBRAL]

    def archivar(
        self,
        recorte: timedelta,
        resultado: Resultado | None,
        descontadas: Iterable[Ausencia] = (),
    ) -> None:
        """Guarda la sesión ya terminada y deja el temporizador parado."""
        self.terminar()
        tramos = self.motor.tramos
        for ausencia in descontadas:
            tramos = descartar(tramos, ausencia.desde, ausencia.hasta)
        tramos = descartar_final(tramos, recorte)
        fin = self.ahora().utc
        self._almacen.cerrar_sesion(self._sesion_id, tramos, fin, resultado)
        self._ciclo = (fin, self.motor.ciclo)
        self.motor = None

    def _lunes(self, momento: datetime) -> date:
        dia = dia_de(momento)
        return dia - timedelta(days=dia.weekday())

    def semanas_anteriores(self) -> int:
        """Cuántas semanas atrás empieza el registro."""
        primero = self._almacen.primer_estudio()
        if primero is None:
            return 0
        return max((self._lunes(self.ahora().utc) - self._lunes(primero)).days // 7, 0)

    def _limites(self, atras: int) -> tuple[datetime, datetime]:
        lunes = self._lunes(self.ahora().utc) - timedelta(weeks=atras)
        return inicio_del_dia(lunes), inicio_del_dia(lunes + timedelta(days=7))

    def semana(self, atras: int = 0) -> tuple[list[date], dict[date, dict[str, timedelta]]]:
        """Los siete días de una semana, de lunes a domingo, y su estudio. 0 es la actual."""
        desde, hasta = self._limites(atras)
        dias = [dia_de(desde) + timedelta(days=i) for i in range(7)]
        tramos: list[tuple[str, Tramo]] = self._almacen.tramos_entre(desde, hasta)
        return dias, totales(tramos)

    def historial(self) -> dict[date, dict[str, timedelta]]:
        """Todo el estudio registrado, por día y asignatura."""
        fin = self.ahora().utc + timedelta(days=1)
        return totales(self._almacen.tramos_entre(EPOCA, fin))

    def hoy(self) -> date:
        return dia_de(self.ahora().utc)

    # Webs bloqueadas

    @property
    def webs(self) -> list[str]:
        return self._almacen.webs(self._perfil)

    def poner_web(self, escrito: str) -> str | None:
        """La añade a la lista y devuelve su forma corta. None si no es una web."""
        web = leer_web(escrito)
        if web is not None:
            self._cambiar_webs({*self.webs, web})
        return web

    def quitar_web(self, web: str) -> None:
        self._cambiar_webs({*self.webs} - {web})

    def _cambiar_webs(self, webs: set[str]) -> None:
        self._exigir_parado()
        self._almacen.guardar_webs(sorted(webs), self._perfil)

    def bloqueo(self) -> Bloqueo:
        """Lo que hay que bloquear en este momento."""
        motor = self.motor
        if motor is None or not motor.bloquea or not self._webs_sesion:
            return Bloqueo()
        ahora = self.ahora()
        en_bloque = motor.estado is Estado.BLOQUE
        hasta = ahora.utc + motor.contador(ahora) if en_bloque else None
        return Bloqueo(True, self._webs_sesion, motor.estado.value, hasta)

    def registrar_intento(self, web: str) -> None:
        if self.motor is not None and self.motor.bloquea:
            self._almacen.anotar_intento(self._sesion_id, self.ahora().utc, "web", web)

    # Programas bloqueados

    @property
    def solo_permitidos(self) -> bool:
        """Hay dos listas, la de bloqueados y la de permitidos, y solo se usa una."""
        return self._almacen.ajuste(MODO_PROGRAMAS, self._perfil) == "permitir"

    @solo_permitidos.setter
    def solo_permitidos(self, valor: bool) -> None:
        self._exigir_parado()
        modo = "permitir" if valor else "bloquear"
        self._almacen.guardar_ajustes({MODO_PROGRAMAS: modo}, self._perfil)

    @property
    def _lista(self) -> str:
        return "permitir" if self.solo_permitidos else "bloquear"

    @property
    def programas(self) -> list[Programa]:
        return self._almacen.programas(self._lista, self._perfil)

    @property
    def reglas(self) -> Reglas:
        return Reglas(self.solo_permitidos, tuple(self.programas))

    def poner_programa(self, programa: Programa) -> None:
        """Lo añade a la lista o cambia si se fuerza su cierre."""
        otros = [p for p in self.programas if p.exe != programa.exe]
        self._cambiar_programas([*otros, programa])

    def quitar_programa(self, exe: str) -> None:
        self._cambiar_programas([p for p in self.programas if p.exe != exe])

    def _cambiar_programas(self, programas: list[Programa]) -> None:
        self._exigir_parado()
        self._almacen.guardar_programas(self._lista, programas, self._perfil)

    def reglas_ahora(self) -> Reglas:
        """Las de esta sesión. Mientras dura el descanso no se cierra nada."""
        bloquea = self.motor is not None and self.motor.bloquea
        return self._reglas_sesion if bloquea else Reglas()

    def vigilar(
        self, abiertos: Callable[[Collection[str]], Iterable[Programa]]
    ) -> list[tuple[Orden, Programa]]:
        """Qué programas hay que cerrar ya. Se puede llamar a menudo: mira una vez por segundo.

        `abiertos` recibe los que se buscan aunque no tengan ninguna ventana a la vista.
        """
        reglas, mono = self.reglas_ahora(), self.ahora().mono
        if not reglas.programas:
            self._vigilante = None
            return []
        if self._vigilante is None:
            self._vigilante = Vigilante(reglas)
        elif mono - self._mirado < MIRAR_CADA:
            return []
        self._mirado = mono
        ordenes = self._vigilante.revisar(mono, abiertos(reglas.forzados))
        for orden, programa in ordenes:
            if orden is Orden.INTENTO:
                hora = self.ahora().utc
                self._almacen.anotar_intento(self._sesion_id, hora, "programa", programa.nombre)
        return [par for par in ordenes if par[0] is not Orden.INTENTO]

    def por_cerrar(self) -> list[tuple[Programa, timedelta]]:
        return self._vigilante.por_cerrar(self.ahora().mono) if self._vigilante else []

    def no_se_deja(self, exe: str) -> bool:
        """Windows no deja cerrarlo. Dice si hay que contarlo, que es solo la primera vez."""
        return self._vigilante is not None and self._vigilante.no_se_deja(exe)

    # Intentos

    def intentos_sesion(self) -> Counter[str]:
        """Veces que se ha intentado abrir cada web o programa."""
        return Counter(_legible(*par) for par in self._almacen.intentos(self._sesion_id))

    def intentos_semana(self, atras: int = 0) -> dict[date, Counter[str]]:
        """Lo mismo que `intentos_sesion`, por día."""
        desde, hasta = self._limites(atras)
        dias: dict[date, Counter[str]] = {}
        for momento, tipo, destino in self._almacen.intentos_entre(desde, hasta):
            dias.setdefault(dia_de(momento), Counter())[_legible(tipo, destino)] += 1
        return dias

    # Notas

    def anotar(self, texto: str) -> None:
        if texto := " ".join(texto.split()):
            sesion = self._sesion_id if self.en_marcha else None
            self._almacen.anotar(texto, self.ahora().utc, sesion)

    def notas(self) -> list[Nota]:
        return self._almacen.notas_pendientes()

    def marcar_vista(self, nota: Nota) -> None:
        self._almacen.marcar_vista(nota.id)

    def guardar(self) -> None:
        """Guarda ya lo que lleva la sesión, sin esperar a los 15 segundos."""
        if self.en_marcha and self.motor.estado is not Estado.CERRADA:
            ahora = self.ahora()
            self._almacen.guardar_tramos(self._sesion_id, self.motor.tramos_hasta(ahora))
            self._guardado = (self.motor.estado, ahora.mono)

    # Interno

    def _exigir_parado(self) -> None:
        if self.en_marcha:
            raise AccionNoPermitida("Esto solo se cambia con el temporizador parado")

    def _observar(self, ahora: Instante) -> None:
        if (sin_entrada := self._sin_entrada()) is not None:
            self._detector.observar(ahora.utc, sin_entrada)

    def _guardar_si_toca(self, ahora: Instante) -> None:
        estado, cuando = self._guardado
        if self.motor.estado is not estado or ahora.mono - cuando >= GUARDAR_CADA:
            self.guardar()
