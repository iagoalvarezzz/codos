"""Mensajes entre la extensión, el puente y la aplicación.

El formato es el que usa el navegador: cuatro bytes con la longitud y el texto JSON.
"""

import json
import struct

CABECERA = struct.Struct("=I")
MAXIMO = 1024 * 1024  # lo que admite el navegador en un mensaje hacia la extensión


class MensajeInvalido(Exception):
    pass


def empaquetar(mensaje: dict) -> bytes:
    texto = json.dumps(mensaje, ensure_ascii=False).encode()
    return CABECERA.pack(len(texto)) + texto


class Lector:
    """Junta los trozos que llegan y devuelve los mensajes completos."""

    def __init__(self) -> None:
        self._pendiente = b""

    def leer(self, trozo: bytes) -> list[dict]:
        self._pendiente += trozo
        mensajes = []
        while len(self._pendiente) >= CABECERA.size:
            (longitud,) = CABECERA.unpack_from(self._pendiente)
            if longitud > MAXIMO:
                raise MensajeInvalido("Mensaje demasiado largo")
            fin = CABECERA.size + longitud
            if len(self._pendiente) < fin:
                break
            texto, self._pendiente = self._pendiente[CABECERA.size : fin], self._pendiente[fin:]
            try:
                mensaje = json.loads(texto)
            except ValueError as error:
                raise MensajeInvalido("No es JSON") from error
            if not isinstance(mensaje, dict):
                raise MensajeInvalido("No es un objeto")
            mensajes.append(mensaje)
        return mensajes
