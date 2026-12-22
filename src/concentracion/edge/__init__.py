"""Conexión con la extensión de Edge.

Edge lanza un puente (`puente.py`) y habla con él por su entrada y su salida. El puente pasa los
mensajes a la aplicación (`servidor.py`) por un canal local. Así no hay ningún puerto abierto al
que pueda llamar una web, y Edge solo deja usar el puente a esta extensión.
"""

import hashlib
from pathlib import Path

# Sale de la clave pública de `extension/manifest.json`: si cambia una, cambia la otra.
EXTENSION = "faemnfeplhmcfmddomeadmohdiinejdi"
ORIGEN = f"chrome-extension://{EXTENSION}/"
PUENTE = "com.concentracion.puente"


def canal() -> str:
    """Nombre del canal local, distinto para cada usuario del PC."""
    return "concentracion-" + hashlib.sha256(str(Path.home()).encode()).hexdigest()[:16]
