"""Deja preparados la extensión y el puente para que Edge los encuentre."""

import json
import shutil
from importlib.resources import as_file, files
from pathlib import Path

from . import ORIGEN, PUENTE

LETRAS = ("inter_medium.ttf", "unbounded_black.ttf", "icono.png")


def version() -> str:
    manifiesto = files(__package__) / "extension" / "manifest.json"
    return json.loads(manifiesto.read_text(encoding="utf-8"))["version"]


def copiar_extension(carpeta: Path) -> Path:
    """La copia a un sitio fijo, para que siga ahí al cambiar de versión de la aplicación."""
    destino = carpeta / "extension"
    destino.mkdir(parents=True, exist_ok=True)
    with as_file(files(__package__) / "extension") as origen:
        shutil.copytree(origen, destino, dirs_exist_ok=True)
    with as_file(files("concentracion.ui") / "recursos") as recursos:
        for nombre in LETRAS:
            shutil.copy(recursos / nombre, destino / nombre)
    return destino


def escribir_manifiesto(carpeta: Path, programa: Path) -> Path:
    """El archivo que dice a Edge qué programa lanzar y qué extensión puede usarlo."""
    ruta = carpeta / f"{PUENTE}.json"
    contenido = {
        "name": PUENTE,
        "description": "Conecta la extensión con el temporizador de concentración",
        "path": str(programa),
        "type": "stdio",
        "allowed_origins": [ORIGEN],
    }
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta
