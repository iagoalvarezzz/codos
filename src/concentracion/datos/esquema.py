"""Migraciones numeradas: la posición en la lista es la versión del esquema.

Una migración publicada no se modifica; los cambios van en otra nueva al final.
"""

import sqlite3

MIGRACIONES = [
    """
    CREATE TABLE asignatura (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,
        clave TEXT NOT NULL UNIQUE,
        archivada INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE sesion (
        id INTEGER PRIMARY KEY,
        asignatura_id INTEGER NOT NULL REFERENCES asignatura(id),
        objetivo TEXT NOT NULL DEFAULT '',
        previsto_us INTEGER,
        resultado TEXT CHECK (resultado IN ('conseguido', 'a_medias', 'no_conseguido')),
        inicio INTEGER NOT NULL,
        fin INTEGER
    );
    CREATE TABLE tramo (
        sesion_id INTEGER NOT NULL REFERENCES sesion(id),
        orden INTEGER NOT NULL,
        bloque INTEGER NOT NULL,
        tipo TEXT NOT NULL
            CHECK (tipo IN ('bloque', 'extra', 'descanso', 'pausa', 'descartado')),
        original TEXT CHECK (original IN ('bloque', 'extra')),
        inicio INTEGER NOT NULL,
        fin INTEGER NOT NULL,
        PRIMARY KEY (sesion_id, orden),
        CHECK (fin > inicio),
        CHECK ((tipo = 'descartado') = (original IS NOT NULL))
    ) WITHOUT ROWID;
    CREATE INDEX tramo_por_fecha ON tramo(inicio, fin);
    CREATE TABLE ajuste (
        clave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    ) WITHOUT ROWID;
    """,
    """
    CREATE TABLE nota (
        id INTEGER PRIMARY KEY,
        sesion_id INTEGER REFERENCES sesion(id),
        hora INTEGER NOT NULL,
        texto TEXT NOT NULL,
        vista INTEGER NOT NULL DEFAULT 0
    );
    """,
    """
    CREATE TABLE web (
        id INTEGER PRIMARY KEY,
        dominio TEXT NOT NULL UNIQUE
    );
    CREATE TABLE intento_bloqueado (
        id INTEGER PRIMARY KEY,
        sesion_id INTEGER NOT NULL REFERENCES sesion(id),
        hora INTEGER NOT NULL,
        tipo TEXT NOT NULL,
        destino TEXT NOT NULL
    );
    CREATE INDEX intento_hora ON intento_bloqueado (hora);
    """,
    """
    CREATE TABLE programa (
        lista TEXT NOT NULL CHECK (lista IN ('bloquear', 'permitir')),
        exe TEXT NOT NULL,
        nombre TEXT NOT NULL,
        forzar INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (lista, exe)
    ) WITHOUT ROWID;
    """,
]


class EsquemaMasNuevo(Exception):
    """La base de datos la creó una versión posterior de la aplicación."""


def migrar(con: sqlite3.Connection, migraciones: list[str] = MIGRACIONES) -> None:
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > len(migraciones):
        raise EsquemaMasNuevo(f"Esquema {version}; esta versión llega al {len(migraciones)}")
    for numero, sql in enumerate(migraciones[version:], start=version + 1):
        # O se aplica entera, con su número de versión, o no cambia nada.
        try:
            con.executescript(f"BEGIN IMMEDIATE; {sql}; PRAGMA user_version = {numero}; COMMIT;")
        except sqlite3.Error:
            if con.in_transaction:
                con.rollback()
            raise
