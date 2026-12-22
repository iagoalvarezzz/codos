"""El registro en un archivo para Excel u otro programa."""

import csv
from datetime import date, timedelta
from pathlib import Path


def exportar(ruta: Path, totales: dict[date, dict[str, timedelta]]) -> None:
    """Una línea por día y asignatura, con los separadores del Excel en español."""
    with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
        hoja = csv.writer(archivo, delimiter=";")
        hoja.writerow(("Fecha", "Asignatura", "Minutos"))
        for dia, asignaturas in sorted(totales.items()):
            for nombre, tiempo in sorted(asignaturas.items(), key=lambda par: par[0].casefold()):
                minutos = f"{tiempo.total_seconds() / 60:.2f}".replace(".", ",")
                hoja.writerow((dia.isoformat(), nombre, minutos))
