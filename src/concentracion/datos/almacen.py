"""Lectura y escritura de sesiones.

Las horas se guardan como microsegundos UTC enteros, para que lo leído sea idéntico a lo
escrito. El tramo en curso se guarda cortado en el último instante conocido: si la
aplicación muere, lo que hay en disco ya es una sesión válida.
"""

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path

from ..dominio.programas import Programa
from ..dominio.tramos import TipoTramo, Tramo
from .esquema import migrar

EPOCA = datetime(1970, 1, 1, tzinfo=UTC)
MICRO = timedelta(microseconds=1)
GENERAL = 0


class Resultado(StrEnum):
    CONSEGUIDO = "conseguido"
    A_MEDIAS = "a_medias"
    NO_CONSEGUIDO = "no_conseguido"


@dataclass(frozen=True)
class Asignatura:
    id: int
    nombre: str


@dataclass(frozen=True)
class SesionInterrumpida:
    id: int
    asignatura: str
    inicio: datetime
    fin: datetime


@dataclass(frozen=True)
class Nota:
    id: int
    texto: str


def _a_entero(momento: datetime) -> int:
    return (momento - EPOCA) // MICRO


def _a_fecha(valor: int) -> datetime:
    return EPOCA + valor * MICRO


class Almacen:
    def __init__(self, ruta: Path | str) -> None:
        self._con = sqlite3.connect(ruta)
        self._con.execute("PRAGMA foreign_keys = ON")
        self._con.execute("PRAGMA journal_mode = WAL")
        migrar(self._con)

    def cerrar(self) -> None:
        self._con.close()

    # Asignaturas

    def asignaturas(self) -> list[Asignatura]:
        """Las que están en uso, primero la última que se ha estudiado."""
        filas = self._con.execute(
            "SELECT a.id, a.nombre FROM asignatura a LEFT JOIN sesion s ON s.asignatura_id = a.id"
            " WHERE NOT a.archivada GROUP BY a.id"
            " ORDER BY COALESCE(MAX(s.inicio), 0) DESC, a.clave"
        )
        return [Asignatura(*fila) for fila in filas]

    def archivar_asignatura(self, nombre: str) -> None:
        """La quita de la lista. Lo estudiado se conserva y vuelve si se crea otra vez."""
        with self._con:
            self._con.execute("UPDATE asignatura SET archivada = 1 WHERE nombre = ?", (nombre,))

    def asignatura(self, nombre: str) -> Asignatura:
        """Devuelve la asignatura con ese nombre o la crea, sin distinguir mayúsculas."""
        nombre = " ".join(nombre.split())
        if not nombre:
            raise ValueError("La asignatura necesita un nombre")
        clave = nombre.casefold()
        with self._con:
            self._con.execute(
                "INSERT INTO asignatura (nombre, clave) VALUES (?, ?)"
                " ON CONFLICT (clave) DO UPDATE SET archivada = 0",
                (nombre, clave),
            )
        fila = self._con.execute("SELECT id, nombre FROM asignatura WHERE clave = ?", (clave,))
        return Asignatura(*fila.fetchone())

    # Sesiones

    def abrir_sesion(
        self, asignatura_id: int, objetivo: str, previsto: timedelta | None, inicio: datetime
    ) -> int:
        with self._con:
            cursor = self._con.execute(
                "INSERT INTO sesion (asignatura_id, objetivo, previsto_us, inicio)"
                " VALUES (?, ?, ?, ?)",
                (
                    asignatura_id,
                    objetivo.strip(),
                    None if previsto is None else previsto // MICRO,
                    _a_entero(inicio),
                ),
            )
        return cursor.lastrowid

    def guardar_tramos(self, sesion_id: int, tramos: Iterable[Tramo]) -> None:
        with self._con:
            self._escribir_tramos(sesion_id, tramos)

    def cerrar_sesion(
        self, sesion_id: int, tramos: Iterable[Tramo], fin: datetime, resultado: Resultado | None
    ) -> None:
        with self._con:
            self._escribir_tramos(sesion_id, tramos)
            self._con.execute(
                "UPDATE sesion SET fin = ?, resultado = ? WHERE id = ?",
                (_a_entero(fin), resultado, sesion_id),
            )

    def tramos(self, sesion_id: int) -> list[Tramo]:
        filas = self._con.execute(
            "SELECT tipo, inicio, fin, bloque, original FROM tramo"
            " WHERE sesion_id = ? ORDER BY orden",
            (sesion_id,),
        )
        return [self._leer_tramo(*fila) for fila in filas]

    def cerrar_interrumpidas(self) -> list[SesionInterrumpida]:
        """Cierra las sesiones que quedaron abiertas en su último instante guardado."""
        filas = self._con.execute(
            "SELECT s.id, a.nombre, s.inicio, COALESCE(MAX(t.fin), s.inicio)"
            " FROM sesion s JOIN asignatura a ON a.id = s.asignatura_id"
            " LEFT JOIN tramo t ON t.sesion_id = s.id"
            " WHERE s.fin IS NULL GROUP BY s.id ORDER BY s.id"
        ).fetchall()
        with self._con:
            self._con.executemany(
                "UPDATE sesion SET fin = ? WHERE id = ?", [(fin, i) for i, _, _, fin in filas]
            )
        return [SesionInterrumpida(i, n, _a_fecha(a), _a_fecha(b)) for i, n, a, b in filas]

    def tramos_entre(self, desde: datetime, hasta: datetime) -> list[tuple[str, Tramo]]:
        """Pares (asignatura, tramo) que tocan el intervalo, recortados a él."""
        a, b = _a_entero(desde), _a_entero(hasta)
        filas = self._con.execute(
            "SELECT a.nombre, t.tipo, MAX(t.inicio, ?), MIN(t.fin, ?), t.bloque, t.original"
            " FROM tramo t JOIN sesion s ON s.id = t.sesion_id"
            " JOIN asignatura a ON a.id = s.asignatura_id"
            " WHERE t.inicio < ? AND t.fin > ? ORDER BY t.inicio",
            (a, b, b, a),
        )
        return [(nombre, self._leer_tramo(*resto)) for nombre, *resto in filas]

    def primer_estudio(self) -> datetime | None:
        """Cuándo empieza el registro, para saber hasta dónde se puede retroceder."""
        fila = self._con.execute(
            "SELECT MIN(inicio) FROM tramo WHERE tipo IN ('bloque', 'extra')"
        ).fetchone()
        return None if fila[0] is None else _a_fecha(fila[0])

    # Notas

    def anotar(self, texto: str, hora: datetime, sesion_id: int | None) -> None:
        with self._con:
            self._con.execute(
                "INSERT INTO nota (sesion_id, hora, texto) VALUES (?, ?, ?)",
                (sesion_id, _a_entero(hora), texto),
            )

    def notas_pendientes(self) -> list[Nota]:
        """Las que no se han marcado como vistas, también las de otras sesiones."""
        filas = self._con.execute("SELECT id, texto FROM nota WHERE NOT vista ORDER BY hora, id")
        return [Nota(*fila) for fila in filas]

    def marcar_vista(self, nota_id: int) -> None:
        with self._con:
            self._con.execute("UPDATE nota SET vista = 1 WHERE id = ?", (nota_id,))

    # Perfiles: los ajustes y las listas propios de una asignatura

    def perfiles(self) -> list[str]:
        """Las asignaturas en uso que tienen los suyos."""
        filas = self._con.execute(
            "SELECT a.nombre FROM perfil p JOIN asignatura a ON a.id = p.asignatura_id"
            " WHERE NOT a.archivada ORDER BY a.clave"
        )
        return [fila[0] for fila in filas]

    def perfil(self, asignatura: str) -> int:
        """El de esa asignatura o, si no tiene, el general."""
        fila = self._con.execute(
            "SELECT p.asignatura_id FROM perfil p JOIN asignatura a ON a.id = p.asignatura_id"
            " WHERE a.nombre = ?",
            (asignatura,),
        ).fetchone()
        return fila[0] if fila else GENERAL

    def crear_perfil(self, asignatura: str, claves: Iterable[str]) -> None:
        """Una copia del general o, si ya tuvo uno, el mismo. `claves`: los ajustes que incluye."""
        perfil = self.asignatura(asignatura).id
        with self._con:
            self._con.execute("INSERT INTO perfil (asignatura_id) VALUES (?)", (perfil,))
            if any(
                self._con.execute(f"SELECT 1 FROM {tabla} WHERE perfil = ?", (perfil,)).fetchone()
                for tabla in ("ajuste", "web", "programa")
            ):
                return
            self._con.executemany(
                "INSERT INTO ajuste (perfil, clave, valor)"
                " SELECT ?, clave, valor FROM ajuste WHERE perfil = ? AND clave = ?",
                [(perfil, GENERAL, clave) for clave in claves],
            )
            self._con.execute(
                "INSERT INTO web (perfil, dominio) SELECT ?, dominio FROM web WHERE perfil = ?",
                (perfil, GENERAL),
            )
            self._con.execute(
                "INSERT INTO programa (perfil, lista, exe, nombre, forzar)"
                " SELECT ?, lista, exe, nombre, forzar FROM programa WHERE perfil = ?",
                (perfil, GENERAL),
            )

    def quitar_perfil(self, perfil: int) -> None:
        """Deja de usarse. Sus listas se quedan por si se vuelve a crear."""
        if perfil == GENERAL:
            raise ValueError("El perfil general no se puede quitar")
        with self._con:
            self._con.execute("DELETE FROM perfil WHERE asignatura_id = ?", (perfil,))

    # Webs

    def webs(self, perfil: int = GENERAL) -> list[str]:
        filas = self._con.execute(
            "SELECT dominio FROM web WHERE perfil = ? ORDER BY dominio", (perfil,)
        )
        return [fila[0] for fila in filas]

    def guardar_webs(self, webs: Iterable[str], perfil: int = GENERAL) -> None:
        with self._con:
            self._con.execute("DELETE FROM web WHERE perfil = ?", (perfil,))
            self._con.executemany(
                "INSERT INTO web (perfil, dominio) VALUES (?, ?)", [(perfil, w) for w in webs]
            )

    # Programas

    def programas(self, lista: str, perfil: int = GENERAL) -> list[Programa]:
        filas = self._con.execute(
            "SELECT exe, nombre, forzar FROM programa WHERE perfil = ? AND lista = ?"
            " ORDER BY nombre COLLATE NOCASE",
            (perfil, lista),
        )
        return [Programa(exe, nombre, bool(forzar)) for exe, nombre, forzar in filas]

    def guardar_programas(
        self, lista: str, programas: Iterable[Programa], perfil: int = GENERAL
    ) -> None:
        with self._con:
            self._con.execute(
                "DELETE FROM programa WHERE perfil = ? AND lista = ?", (perfil, lista)
            )
            self._con.executemany(
                "INSERT INTO programa (perfil, lista, exe, nombre, forzar) VALUES (?, ?, ?, ?, ?)",
                [(perfil, lista, p.exe, p.nombre, p.forzar) for p in programas],
            )

    # Intentos

    def anotar_intento(self, sesion_id: int, hora: datetime, tipo: str, destino: str) -> None:
        with self._con:
            self._con.execute(
                "INSERT INTO intento_bloqueado (sesion_id, hora, tipo, destino)"
                " VALUES (?, ?, ?, ?)",
                (sesion_id, _a_entero(hora), tipo, destino),
            )

    def intentos_entre(self, desde: datetime, hasta: datetime) -> list[tuple[datetime, str, str]]:
        """Cuándo, de qué tipo («web» o «programa») y qué se quería abrir."""
        filas = self._con.execute(
            "SELECT hora, tipo, destino FROM intento_bloqueado WHERE hora >= ? AND hora < ?",
            (_a_entero(desde), _a_entero(hasta)),
        )
        return [(_a_fecha(hora), tipo, destino) for hora, tipo, destino in filas]

    def intentos(self, sesion_id: int) -> list[tuple[str, str]]:
        filas = self._con.execute(
            "SELECT tipo, destino FROM intento_bloqueado WHERE sesion_id = ?", (sesion_id,)
        )
        return filas.fetchall()

    # Ajustes

    def ajuste(self, clave: str, perfil: int = GENERAL) -> str | None:
        fila = self._con.execute(
            "SELECT valor FROM ajuste WHERE perfil = ? AND clave = ?", (perfil, clave)
        ).fetchone()
        return fila[0] if fila else None

    def guardar_ajustes(self, ajustes: dict[str, str], perfil: int = GENERAL) -> None:
        with self._con:
            self._con.executemany(
                "INSERT INTO ajuste (perfil, clave, valor) VALUES (?, ?, ?)"
                " ON CONFLICT (perfil, clave) DO UPDATE SET valor = excluded.valor",
                [(perfil, clave, valor) for clave, valor in ajustes.items()],
            )

    # Interno

    def _escribir_tramos(self, sesion_id: int, tramos: Iterable[Tramo]) -> None:
        self._con.execute("DELETE FROM tramo WHERE sesion_id = ?", (sesion_id,))
        self._con.executemany(
            "INSERT INTO tramo (sesion_id, orden, bloque, tipo, original, inicio, fin)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (sesion_id, i, t.bloque, t.tipo, t.original, _a_entero(t.inicio), _a_entero(t.fin))
                for i, t in enumerate(tramos)
            ],
        )

    @staticmethod
    def _leer_tramo(tipo: str, inicio: int, fin: int, bloque: int, original: str | None) -> Tramo:
        return Tramo(
            TipoTramo(tipo),
            _a_fecha(inicio),
            _a_fecha(fin),
            bloque,
            TipoTramo(original) if original else None,
        )
