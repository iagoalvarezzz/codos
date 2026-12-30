"""Cómo se engancha el mini contador a los bordes de la pantalla. Python puro: solo las cuentas.

Cada lado es un muelle. Cerca de un borde se estira hacia él, se pega de golpe y, para soltarlo,
hay que tirar: cede como una goma hasta que se suelta.
"""

from math import ceil

AVISA = 64  # desde aquí se estira hacia el borde
ENGANCHA = 30
SUELTA = 74
# Lo que se puede deformar por cada lado. Tiene que caber el tirón más largo.
HOLGURA = 80
CURVA = 20  # radio de lo que se abre hacia el borde
PASO_S = 1 / 240


class Muelle:
    def __init__(self, valor: float, fuerza: float, roce: float) -> None:
        self.valor = self.meta = valor
        self.velocidad = 0.0
        self._fuerza, self._roce = fuerza, roce

    def avanzar(self, segundos: float) -> None:
        tiron = (self.meta - self.valor) * self._fuerza - self.velocidad * self._roce
        self.velocidad += tiron * segundos
        self.valor += self.velocidad * segundos

    def parar(self) -> None:
        self.valor, self.velocidad = self.meta, 0.0

    @property
    def quieto(self) -> bool:
        return abs(self.meta - self.valor) < 0.1 and abs(self.velocidad) < 3


class Eje:
    """Una de las dos direcciones. `lados` es cuánto se aparta cada lado de donde estaría rígido."""

    def __init__(self, medida: int) -> None:
        self.medida = medida
        self.pared = 0  # -1 si está enganchado al principio y 1 si está al final
        self.lados = [Muelle(0.0, 620, 25), Muelle(0.0, 620, 25)]
        self.pegado = [0.0, 0.0]  # cuánto se ha fundido ya cada lado con su borde
        self._sitio = 0
        self._topes = (0.0, 0.0)

    def llevar(self, quiere: int, principio: int, final: int) -> int:
        """Dónde queda si el ratón lo lleva a `quiere`."""
        ultimo = final - self.medida
        antes, despues = quiere - principio, ultimo - quiere
        pared = self.pared
        if (pared < 0 and antes > SUELTA) or (pared > 0 and despues > SUELTA):
            pared = 0
        if not pared:
            pared = -1 if antes < ENGANCHA else int(despues < ENGANCHA)
        sitio = principio if pared < 0 else ultimo if pared else quiere
        metas = [-_atraccion(antes), _atraccion(despues)]
        if pared:
            metas = [0.0, max(antes, 0) * 0.42] if pared < 0 else [-max(despues, 0) * 0.42, 0.0]
        for lado, meta in zip(self.lados, metas, strict=True):
            lado.meta = meta
            if pared != self.pared:
                # Al engancharse o soltarse, a la vista sigue donde estaba: de ahí tira el muelle.
                valor = lado.valor + self._sitio - sitio
                lado.valor = min(max(valor, -HOLGURA), HOLGURA)
        self._topes = max(principio - sitio, -HOLGURA), min(ultimo - sitio, HOLGURA)
        self.pared, self._sitio = pared, sitio
        return sitio

    def en_su_borde(self, principio: int, final: int) -> int:
        if not self.pared:
            return self._sitio
        return principio if self.pared < 0 else final - self.medida

    def avanzar(self, segundos: float) -> None:
        for lado in self.lados:
            lado.avanzar(segundos)
        # Contra el borde rebota un poco, en vez de salirse de la pantalla o de la ventana.
        primero, segundo = self.lados
        if primero.valor < self._topes[0]:
            primero.valor, primero.velocidad = self._topes[0], -0.15 * primero.velocidad
        if segundo.valor > self._topes[1]:
            segundo.valor, segundo.velocidad = self._topes[1], -0.15 * segundo.velocidad
        for i, meta in enumerate(self._metas_pegado()):
            falta = meta - self.pegado[i]
            self.pegado[i] = meta if abs(falta) < 0.02 else self.pegado[i] + falta * segundos * 22

    def _metas_pegado(self) -> tuple[float, float]:
        primero, segundo = self.lados
        return float(self.pared < 0 and primero.valor < 1), float(
            self.pared > 0 and segundo.valor > -1
        )

    def soltar(self) -> None:
        for lado in self.lados:
            lado.meta = 0.0

    def parar(self) -> None:
        for lado in self.lados:
            lado.meta = 0.0
            lado.parar()
        self.pegado = list(self._metas_pegado())

    @property
    def quieto(self) -> bool:
        return all(m.quieto for m in self.lados) and tuple(self.pegado) == self._metas_pegado()


def _atraccion(distancia: int) -> float:
    if distancia > AVISA:
        return 0.0
    return ((AVISA - distancia) / (AVISA - ENGANCHA)) ** 2 * distancia * 0.55


class Enganche:
    """La forma de un rectángulo redondeado que se engancha. Las esquinas van en el sentido del
    reloj, desde arriba a la izquierda. Un radio negativo se abre hacia el borde en vez de cerrarse.
    """

    def __init__(self, ancho: int, alto: int, redondeo: int, en_borde: int) -> None:
        """`redondeo` es el radio de una esquina suelta y `en_borde`, el de la que toca uno."""
        self.x, self.y = Eje(ancho), Eje(alto)
        self._redondeo, self._en_borde = redondeo, en_borde
        self._esquinas = [Muelle(redondeo, 420, 24) for _ in range(4)]
        self._bordes: tuple[int, int, int, int] | None = None

    def llevar(
        self, x: int, y: int, bordes: tuple[int, int, int, int], de_golpe: bool = False
    ) -> tuple[int, int]:
        """`bordes` son los de la pantalla: izquierda, arriba, derecha y abajo."""
        izquierda, arriba, derecha, abajo = bordes
        otra_pantalla, self._bordes = bordes != self._bordes, bordes
        if otra_pantalla:
            self.x.pared = self.y.pared = 0
        sitio = self.x.llevar(x, izquierda, derecha), self.y.llevar(y, arriba, abajo)
        for i, muelle in enumerate(self._esquinas):
            en_x = self.x.pared == (1 if i in (1, 2) else -1)
            en_y = self.y.pared == (1 if i in (2, 3) else -1)
            muelle.meta = 0 if en_x and en_y else self._en_borde if en_x or en_y else self._redondeo
        if otra_pantalla or de_golpe:
            self.parar()
        return sitio

    def recolocar(self, bordes: tuple[int, int, int, int]) -> tuple[int, int] | None:
        """Si ha cambiado la pantalla, dónde va ahora: enganchado, sigue en su borde."""
        if self._bordes in (None, bordes):
            return None
        izquierda, arriba, derecha, abajo = bordes
        x, y = self.x.en_su_borde(izquierda, derecha), self.y.en_su_borde(arriba, abajo)
        return self.llevar(x, y, bordes, de_golpe=True)

    def soltar(self) -> None:
        """Se deja de tirar de él."""
        self.x.soltar()
        self.y.soltar()

    def avanzar(self, segundos: float) -> bool:
        """Devuelve si todavía se mueve."""
        veces = max(ceil(segundos / PASO_S), 1)
        for _ in range(veces):
            for pieza in (self.x, self.y, *self._esquinas):
                pieza.avanzar(segundos / veces)
        if self.x.quieto and self.y.quieto and all(m.quieto for m in self._esquinas):
            for lado in (*self.x.lados, *self.y.lados, *self._esquinas):
                lado.parar()
            return False
        return True

    def parar(self) -> None:
        for pieza in (self.x, self.y, *self._esquinas):
            pieza.parar()

    @property
    def caja(self) -> tuple[float, float, float, float]:
        """Izquierda, arriba, derecha y abajo, desde donde estaría su esquina si fuera rígido."""
        x, y = self.x, self.y
        return (
            x.lados[0].valor,
            y.lados[0].valor,
            x.medida + x.lados[1].valor,
            y.medida + y.lados[1].valor,
        )

    @property
    def estirado(self) -> bool:
        return any(lado.valor for lado in (*self.x.lados, *self.y.lados))

    @property
    def radios(self) -> list[float]:
        radios = []
        for i, muelle in enumerate(self._esquinas):
            radio = muelle.valor
            if radio < 0:  # solo se abre cuando ya toca uno de los dos bordes
                radio *= abs(self.x.pegado[i in (1, 2)] - self.y.pegado[i in (2, 3)])
            radios.append(radio)
        return radios
