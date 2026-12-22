"""Lanza el ejecutable como lo hace Edge y comprueba que la aplicación abierta le contesta."""

import json
import subprocess
import sys

from concentracion.edge import ORIGEN
from concentracion.edge.instalar import version
from concentracion.edge.mensajes import empaquetar

puente = subprocess.Popen([sys.argv[1], ORIGEN], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def leer() -> dict:
    longitud = int.from_bytes(puente.stdout.read(4), sys.byteorder)
    return json.loads(puente.stdout.read(longitud))


assert leer() == {"tipo": "conectada"}
puente.stdin.write(empaquetar({"tipo": "hola", "version": version(), "inprivate": True}))
puente.stdin.flush()
estado = leer()
assert estado["tipo"] == "estado" and not estado["bloquear"], estado
puente.stdin.close()
assert puente.wait(15) == 0
print("El ejecutable hace de puente con la aplicación")
