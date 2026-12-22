"""Qué webs se bloquean y cuándo."""

import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

ETIQUETA = re.compile(r"(?!-)[a-z0-9-]{1,63}(?<!-)")
# Terminaciones que comparten miles de webs: bloquear «com.es» sería bloquearlas todas.
COMPARTIDAS = {"com", "co", "org", "net", "gob", "gov", "edu", "ac", "nom"}


@dataclass(frozen=True)
class Bloqueo:
    """Lo que hay que bloquear ahora. `hasta` es el final del bloque, si está en uno."""

    activo: bool = False
    webs: tuple[str, ...] = ()
    rotulo: str = ""
    hasta: datetime | None = None


def leer_web(escrito: str) -> str | None:
    """«https://www.YouTube.com/watch?v=1» es «youtube.com». None si no es una web."""
    escrito = escrito.strip().lower()
    if not escrito or any(c.isspace() for c in escrito):
        return None
    try:
        anfitrion = urlsplit(escrito if "://" in escrito else f"//{escrito}").hostname or ""
        # El navegador compara con la forma ASCII: «camión.es» es «xn--camin-3ta.es».
        partes = anfitrion.rstrip(".").encode("idna").decode("ascii").split(".")
    except (ValueError, UnicodeError):
        return None
    if partes[0] == "www" and len(partes) > 2:
        partes = partes[1:]
    if len(partes) < 2 or not all(ETIQUETA.fullmatch(p) for p in partes):
        return None
    if partes[-1].isdigit() or (len(partes) == 2 and partes[0] in COMPARTIDAS):
        return None
    return ".".join(partes)


def mostrar_web(web: str) -> str:
    """La forma que se lee: «xn--camin-3ta.es» es «camión.es»."""
    try:
        return web.encode("ascii").decode("idna")
    except UnicodeError:
        return web
