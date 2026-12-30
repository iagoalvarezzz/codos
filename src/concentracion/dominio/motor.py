"""Máquina de estados de una sesión.

El motor no consulta la hora: cada método recibe el instante actual y devuelve los avisos
que ese paso ha provocado. La interfaz lo actualiza cada segundo.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from .plan import (
    CERO,
    Config,
    Paso,
    TipoPaso,
    duracion_bloque,
    duracion_descanso,
    planificar,
)
from .reloj import Instante
from .tramos import ESTUDIO, TipoTramo, Tramo, total_estudio

MINUTO = timedelta(minutes=1)


def minutos_hacia_arriba(duracion: timedelta) -> timedelta:
    """Minutos enteros, redondeando hacia arriba: 4 min 10 s son 5 min."""
    if duracion <= CERO:
        return CERO
    return -(-duracion // MINUTO) * MINUTO


class Estado(StrEnum):
    PREPARADO = "preparado"
    BLOQUE = "bloque"
    EXTRA = "extra"
    DESCANSO = "descanso"
    ENTRE_BLOQUES = "entre_bloques"
    PAUSA = "pausa"
    CERRADA = "cerrada"


class Aviso(StrEnum):
    FIN_BLOQUE = "fin_bloque"
    FIN_DESCANSO = "fin_descanso"
    SIGUE_EN_MARCHA = "sigue_en_marcha"
    OBJETIVO_CUMPLIDO = "objetivo_cumplido"
    PAUSA_POR_SUSPENSION = "pausa_por_suspension"


class AccionNoPermitida(Exception):
    pass


@dataclass
class _Abierto:
    tipo: TipoTramo
    inicio: datetime
    desde: Instante


class Motor:
    def __init__(
        self,
        config: Config | None = None,
        objetivo: timedelta | None = None,
        ciclo: int = 0,
    ) -> None:
        """`ciclo` son los bloques cumplidos desde el último descanso largo."""
        self.config = config or Config()
        self.estado = Estado.PREPARADO
        self.tramos: list[Tramo] = []
        self.ciclo = ciclo
        self.bloque = 0
        self.duracion_bloque = self.config.bloque
        self.duracion_descanso = CERO
        self._abierto: _Abierto | None = None
        self._antes_de_pausa = Estado.PREPARADO
        self._ultima: Instante | None = None
        # Tiempo ya cerrado del bloque, del extra y del descanso en curso.
        self._acumulado = dict.fromkeys(TipoTramo, CERO)
        self._trabajado = CERO
        self._avisos_extra = 0
        # Minutos enteros que sobraron de los descansos al pulsar «Volver ya».
        self.descanso_guardado = CERO
        # Si el descanso en curso, o el que se acaba de cumplir, ha interrumpido un bloque.
        self.a_medias = False
        self.cambiar_objetivo(objetivo)

    # Consultas

    @property
    def bloquea(self) -> bool:
        """Desde que se empieza hasta que se termina, salvo mientras dura el descanso."""
        return self.estado not in (Estado.PREPARADO, Estado.DESCANSO, Estado.CERRADA)

    def estudiado(self, ahora: Instante) -> timedelta:
        return total_estudio(self.tramos) + self._estudio_abierto(ahora)

    def tramos_hasta(self, ahora: Instante) -> list[Tramo]:
        """Los tramos cerrados y el que está en curso, cortado en este instante."""
        abierto, duracion = self._abierto, self._transcurrido(ahora)
        if abierto is None or duracion <= CERO:
            return list(self.tramos)
        en_curso = Tramo(abierto.tipo, abierto.inicio, abierto.inicio + duracion, self.bloque)
        return [*self.tramos, en_curso]

    def restante(self, ahora: Instante) -> timedelta | None:
        """Estudio que falta para el objetivo, o None si no hay objetivo."""
        if self.objetivo is None:
            return None
        return max(self.objetivo - self.estudiado(ahora), CERO)

    def antes_de_tiempo(self, ahora: Instante) -> bool:
        """Si terminar ahora deja a medias lo previsto o, sin horas previstas, el bloque."""
        if self.estado is Estado.CERRADA:
            return False
        if self.objetivo is not None:
            return self.estudiado(ahora) < self.objetivo
        estado = self._antes_de_pausa if self.estado is Estado.PAUSA else self.estado
        return estado is Estado.BLOQUE or self.a_medias

    def trabajado(self, ahora: Instante) -> timedelta:
        """Estudio desde el último descanso."""
        return self._trabajado + self._estudio_abierto(ahora)

    @property
    def puede_descansar(self) -> bool:
        """Con el bloque cumplido o, a mitad de uno, si hay minutos guardados."""
        return self.estado is Estado.EXTRA or (
            self.estado is Estado.BLOQUE and self.descanso_guardado > CERO
        )

    def descanso_que_toca(self, ahora: Instante) -> timedelta:
        """Lo que duraría el descanso si se pulsa «Descansar» ahora, con lo guardado."""
        if self.estado is Estado.BLOQUE:
            return self.descanso_guardado
        largo = self.ciclo >= self.config.bloques_por_ciclo
        return duracion_descanso(self.config, self.trabajado(ahora), largo) + self.descanso_guardado

    def contador(self, ahora: Instante) -> timedelta:
        """Lo que falta de bloque o descanso, o lo que va de extra o de pausa.

        Entre bloques, lo que durará el siguiente o lo que falta del interrumpido.
        """
        estado = self.estado
        if estado is Estado.ENTRE_BLOQUES and not self.a_medias:
            return duracion_bloque(self.config, self.restante(ahora))
        if estado in (Estado.BLOQUE, Estado.ENTRE_BLOQUES):
            return max(self.duracion_bloque - self._llevado(TipoTramo.BLOQUE, ahora), CERO)
        if estado is Estado.DESCANSO:
            return max(self.duracion_descanso - self._llevado(TipoTramo.DESCANSO, ahora), CERO)
        if estado is Estado.EXTRA:
            return self._llevado(TipoTramo.EXTRA, ahora)
        if estado is Estado.PAUSA:
            return self._transcurrido(ahora)
        return CERO

    def parte(self, ahora: Instante, desde_lo_hecho: bool = False) -> float:
        """Lo que se lleva de bloque o lo que queda de descanso, de 0 a 1.

        `desde_lo_hecho` cambia el descanso a mitad de bloque: no parte de 1, sino de lo que se
        llevaba.
        """
        estado = self._antes_de_pausa if self.estado is Estado.PAUSA else self.estado
        hecho = min(self._llevado(TipoTramo.BLOQUE, ahora) / self.duracion_bloque, 1.0)
        if estado is Estado.BLOQUE:
            return hecho
        if estado is Estado.DESCANSO:
            llevado = self._llevado(TipoTramo.DESCANSO, ahora)
            queda = max(1 - llevado / self.duracion_descanso, 0.0)
            return queda * hecho if desde_lo_hecho else queda
        return 1.0 if estado is Estado.EXTRA else 0.0

    def proyeccion(self, ahora: Instante) -> list[Paso]:
        """Pasos que faltan para el objetivo si se descansa cuando toca."""
        restante = self.restante(ahora)
        if restante is None or self.estado is Estado.CERRADA:
            return []
        estado = self._antes_de_pausa if self.estado is Estado.PAUSA else self.estado
        trabajado = self.trabajado(ahora)
        ciclo = self.ciclo
        pasos: list[Paso] = []

        if estado is Estado.DESCANSO:
            queda = self.duracion_descanso - self._llevado(TipoTramo.DESCANSO, ahora)
            pasos.append(Paso(TipoPaso.DESCANSO, max(queda, CERO)))
        en_bloque = estado is Estado.BLOQUE or self.a_medias
        if (en_bloque or estado is Estado.EXTRA) and restante > CERO:
            if en_bloque:
                queda = self.duracion_bloque - self._llevado(TipoTramo.BLOQUE, ahora)
                queda = min(queda, restante)
                ciclo += 1
            else:
                # Con muy poco por delante sale mejor terminar que descansar.
                queda = restante if restante < self.config.bloque_minimo else CERO
            if queda > CERO:
                pasos.append(Paso(TipoPaso.ESTUDIO, queda))
                restante -= queda
                trabajado += queda
            if restante > CERO:
                largo = ciclo >= self.config.bloques_por_ciclo
                descanso = duracion_descanso(self.config, trabajado, largo)
                pasos.append(Paso(TipoPaso.DESCANSO, descanso))
                ciclo = 0 if largo else ciclo
        pasos += planificar(self.config, restante, ciclo)
        if estado is not Estado.DESCANSO and self.descanso_guardado > CERO:
            # Lo guardado alarga el próximo descanso.
            for i, paso in enumerate(pasos):
                if paso.tipo is TipoPaso.DESCANSO:
                    pasos[i] = Paso(TipoPaso.DESCANSO, paso.duracion + self.descanso_guardado)
                    break
        return pasos

    def fin_estimado(self, ahora: Instante) -> datetime | None:
        if self.objetivo is None or self.estado is Estado.CERRADA:
            return None
        return ahora.utc + sum((p.duracion for p in self.proyeccion(ahora)), CERO)

    # Acciones

    def cambiar_objetivo(self, objetivo: timedelta | None) -> None:
        if objetivo is not None and objetivo <= CERO:
            raise ValueError("El objetivo debe ser mayor que cero")
        self.objetivo = objetivo
        self._objetivo_avisado = False

    def empezar(self, ahora: Instante) -> list[Aviso]:
        """Arranca el primer bloque o, tras un descanso, el siguiente o el que quedó a medias."""
        avisos = self.actualizar(ahora)
        self._exigir("empezar", Estado.PREPARADO, Estado.ENTRE_BLOQUES)
        if not self.a_medias:
            self.bloque += 1
            self.duracion_bloque = duracion_bloque(self.config, self.restante(ahora))
            self._acumulado = dict.fromkeys(TipoTramo, CERO)
            self._avisos_extra = 0
        self.a_medias = False
        inicio = max(ahora.utc, self.tramos[-1].fin) if self.tramos else ahora.utc
        self._abrir(Estado.BLOQUE, inicio, ahora)
        return avisos

    def descansar(self, ahora: Instante) -> list[Aviso]:
        """Al cumplir el bloque, el descanso ganado. A mitad de uno, solo los minutos guardados."""
        avisos = self.actualizar(ahora)
        if not self.puede_descansar:
            self._exigir("descansar", Estado.EXTRA)
        self.duracion_descanso = self.descanso_que_toca(ahora)
        self.descanso_guardado = CERO
        self.a_medias = self.estado is Estado.BLOQUE
        fin = self._cerrar(ahora)
        if not self.a_medias:
            # A medias no se toca: lo trabajado aún tiene que dar su propio descanso.
            if self.ciclo >= self.config.bloques_por_ciclo:
                self.ciclo = 0
            self._trabajado = CERO
        self._acumulado[TipoTramo.DESCANSO] = CERO
        self._abrir(Estado.DESCANSO, fin, ahora)
        return avisos

    def volver(self, ahora: Instante) -> list[Aviso]:
        """Corta el descanso y sigue estudiando. Si se cumple solo, espera a `empezar`."""
        avisos = self.actualizar(ahora)
        if self.estado is not Estado.ENTRE_BLOQUES:  # por si se ha cumplido justo antes del clic
            self._exigir("volver", Estado.DESCANSO)
            self._cerrar(ahora)
            # Volver antes de tiempo guarda lo que faltaba. A mitad de bloque, cada minuto
            # empezado se gasta: redondeando hacia arriba se podría descansar sin fin.
            sobra = self.duracion_descanso - self._acumulado[TipoTramo.DESCANSO]
            self.descanso_guardado = (
                sobra // MINUTO * MINUTO if self.a_medias else minutos_hacia_arriba(sobra)
            )
            self.estado = Estado.ENTRE_BLOQUES
        return avisos + self.empezar(ahora)

    def reanudar(self, ahora: Instante) -> list[Aviso]:
        avisos = self.actualizar(ahora)
        self._exigir("reanudar", Estado.PAUSA)
        fin = self._cerrar(ahora)
        self._abrir(self._antes_de_pausa, fin, ahora)
        return avisos

    def suspender(self, ahora: Instante) -> list[Aviso]:
        """Windows avisa de que va a suspenderse. El descanso sigue corriendo.

        Es la única forma de llegar a la pausa: no hay botón para parar a mitad de un bloque.
        """
        avisos = self.actualizar(ahora)
        if self.estado in (Estado.BLOQUE, Estado.EXTRA):
            self._pausar_en(ahora)
            avisos.append(Aviso.PAUSA_POR_SUSPENSION)
        return avisos

    def salir(self, ahora: Instante) -> list[Aviso]:
        avisos = self.actualizar(ahora)
        if self.estado is Estado.CERRADA:
            raise AccionNoPermitida("La sesión ya está cerrada")
        if self._abierto:
            self._cerrar(ahora)
        self.estado = Estado.CERRADA
        return avisos

    def actualizar(self, ahora: Instante) -> list[Aviso]:
        avisos: list[Aviso] = []
        ultima = self._ultima
        salto = ultima is not None and (
            max(ahora.mono - ultima.mono, ahora.utc - ultima.utc) > self.config.salto_maximo
        )
        if salto and self.estado in (Estado.BLOQUE, Estado.EXTRA):
            # No llegó el aviso de suspensión: el tramo acaba en la última señal.
            self._pausar_en(ultima)
            avisos.append(Aviso.PAUSA_POR_SUSPENSION)
        self._ultima = ahora

        if self.estado is Estado.BLOQUE and self._cumplido(self.duracion_bloque, ahora):
            self.ciclo += 1
            self._abrir(Estado.EXTRA, *self._cerrar_en_limite(self.duracion_bloque))
            avisos.append(Aviso.FIN_BLOQUE)
        elif self.estado is Estado.DESCANSO and self._cumplido(self.duracion_descanso, ahora):
            self._cerrar_en_limite(self.duracion_descanso)
            self.estado = Estado.ENTRE_BLOQUES
            avisos.append(Aviso.FIN_DESCANSO)

        if self.estado is Estado.EXTRA:
            tocan = self._llevado(TipoTramo.EXTRA, ahora) // self.config.aviso_extra_cada
            if tocan > self._avisos_extra:
                self._avisos_extra = tocan
                avisos.append(Aviso.SIGUE_EN_MARCHA)

        if (
            self.objetivo is not None
            and not self._objetivo_avisado
            and self.estudiado(ahora) >= self.objetivo
        ):
            self._objetivo_avisado = True
            avisos.append(Aviso.OBJETIVO_CUMPLIDO)
        return avisos

    # Interno

    def _exigir(self, accion: str, *estados: Estado) -> None:
        if self.estado not in estados:
            raise AccionNoPermitida(f"No se puede {accion} en estado «{self.estado}»")

    def _transcurrido(self, ahora: Instante) -> timedelta:
        """Duración del tramo abierto.

        El estudio se mide solo con el reloj monótono. Descansos y pausas usan el mayor de
        los dos relojes, para que corran también con el PC suspendido.
        """
        abierto = self._abierto
        if abierto is None:
            return CERO
        mono = max(ahora.mono - abierto.desde.mono, CERO)
        if abierto.tipo in ESTUDIO:
            return mono
        return max(mono, ahora.utc - abierto.desde.utc)

    def _estudio_abierto(self, ahora: Instante) -> timedelta:
        if self._abierto and self._abierto.tipo in ESTUDIO:
            return self._transcurrido(ahora)
        return CERO

    def _llevado(self, tipo: TipoTramo, ahora: Instante) -> timedelta:
        abierto = self._abierto
        en_curso = self._transcurrido(ahora) if abierto and abierto.tipo is tipo else CERO
        return self._acumulado[tipo] + en_curso

    def _cumplido(self, duracion: timedelta, ahora: Instante) -> bool:
        return self._llevado(self._abierto.tipo, ahora) >= duracion

    def _abrir(self, estado: Estado, inicio: datetime, desde: Instante) -> None:
        self.estado = estado
        self._abierto = _Abierto(TipoTramo(estado.value), inicio, desde)

    def _registrar(self, duracion: timedelta) -> datetime:
        abierto = self._abierto
        self._abierto = None
        fin = abierto.inicio + duracion
        if duracion > CERO:
            self.tramos.append(Tramo(abierto.tipo, abierto.inicio, fin, self.bloque))
        self._acumulado[abierto.tipo] += duracion
        if abierto.tipo in ESTUDIO:
            self._trabajado += duracion
        return fin

    def _cerrar(self, ahora: Instante) -> datetime:
        return self._registrar(self._transcurrido(ahora))

    def _cerrar_en_limite(self, limite: timedelta) -> tuple[datetime, Instante]:
        """Cierra el tramo justo al cumplirse el tiempo, aunque la actualización llegue tarde."""
        abierto = self._abierto
        duracion = max(limite - self._acumulado[abierto.tipo], CERO)
        desde = Instante(abierto.desde.mono + duracion, abierto.desde.utc + duracion)
        return self._registrar(duracion), desde

    def _pausar_en(self, momento: Instante) -> None:
        self._antes_de_pausa = self.estado
        fin = self._cerrar(momento)
        self._abrir(Estado.PAUSA, fin, momento)
