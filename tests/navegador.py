"""Un navegador de verdad con la extensión puesta: Edge en Windows y Chromium en Linux."""

import json
import os
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Error, Playwright

from concentracion.edge import EXTENSION, PUENTE
from concentracion.edge.instalar import copiar_extension, escribir_manifiesto

CHROMIUM = Path("/opt/pw-browsers/chromium")
# Para probar el ejecutable ya empaquetado en lugar del código.
PROGRAMA = os.environ.get("CONCENTRACION_EXE")

TEMPORAL = 1 << 15  # marca del navegador en las extensiones cargadas por un depurador

# Una web que se sirve a sí misma desde su copia guardada, como las que funcionan sin conexión.
SIN_CONEXION = """
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.mode === "navigate")
    e.respondWith(new Response("<title>copia guardada</title>",
      { headers: { "content-type": "text/html" } }));
});
"""


class _Webs(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.visitas.append(self.headers["Host"].partition(":")[0])
        tipo, cuerpo = "text/html", f"<title>web abierta</title>{self.path}"
        if self.path == "/sw.js":
            tipo, cuerpo = "text/javascript", SIN_CONEXION
        elif self.path == "/incrustado":
            cuerpo += f"<iframe src='http://video.test:{self.server.server_port}/v'></iframe>"
        self.send_response(200)
        self.send_header("content-type", tipo)
        self.end_headers()
        self.wfile.write(cuerpo.encode())

    def log_message(self, *_):
        pass


class Navegador:
    def __init__(self, playwright: Playwright, carpeta: Path, canal: str) -> None:
        self.webs = ThreadingHTTPServer(("127.0.0.1", 0), _Webs)
        self.webs.visitas = []
        threading.Thread(target=self.webs.serve_forever, daemon=True).start()
        self.perfil = carpeta / "perfil"
        self._registrar(carpeta, canal)
        extension = copiar_extension(carpeta)
        self._playwright = playwright
        self._abrir()
        sesion = self.contexto.browser.new_browser_cdp_session()
        datos = {"path": str(extension), "enableInIncognito": True}
        assert sesion.send("Extensions.loadUnpacked", datos)["id"] == EXTENSION
        self._esperar_extension()

    def _abrir(self) -> None:
        origen = f"http://guardada.test:{self.webs.server_port}"
        opciones = {"channel": "msedge"} if sys.platform == "win32" else {}
        if sys.platform != "win32" and CHROMIUM.exists():
            opciones = {"executable_path": str(CHROMIUM)}
        self.contexto = self._playwright.chromium.launch_persistent_context(
            self.perfil,
            headless=False,
            args=[
                "--headless=new",
                "--enable-unsafe-extension-debugging",
                "--host-resolver-rules=MAP *.test 127.0.0.1",
                f"--unsafely-treat-insecure-origin-as-secure={origen}",
            ],
            ignore_default_args=["--disable-extensions"],
            **opciones,
        )
        self.contexto.set_default_timeout(8000)

    def _esperar_extension(self) -> None:
        abiertos = self.contexto.service_workers
        self.trabajador = abiertos[0] if abiertos else self.contexto.wait_for_event("serviceworker")

    def reabrir(self) -> None:
        """Cierra el navegador y lo abre otra vez con el mismo perfil."""
        self.contexto.close()
        ruta = self.perfil / "Default" / "Preferences"
        preferencias = json.loads(ruta.read_text(encoding="utf-8"))
        extensiones = preferencias["extensions"]
        # La carga de las pruebas es temporal. Sin esa marca queda como la hace una persona, que
        # además tiene puesto el modo de desarrollador.
        extensiones["settings"][EXTENSION]["creation_flags"] &= ~TEMPORAL
        extensiones.setdefault("ui", {})["developer_mode"] = True
        ruta.write_text(json.dumps(preferencias), encoding="utf-8")
        self._abrir()
        self._esperar_extension()

    def _registrar(self, carpeta: Path, canal: str) -> None:
        orden = f'"{sys.executable}" -m concentracion.edge.puente --canal {canal}'
        if sys.platform == "win32":
            import winreg

            programa = Path(PROGRAMA) if PROGRAMA else carpeta / "puente.bat"
            if not PROGRAMA:
                programa.write_text(f"@{orden} %*\n", encoding="utf-8")
            clave = rf"Software\Microsoft\Edge\NativeMessagingHosts\{PUENTE}"
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, clave) as abierta:
                ruta = escribir_manifiesto(carpeta, programa)
                winreg.SetValueEx(abierta, "", 0, winreg.REG_SZ, str(ruta))
            return
        programa = carpeta / "puente.sh"
        programa.write_text(f'#!/bin/sh\nexec {orden} "$@"\n', encoding="utf-8")
        programa.chmod(0o755)
        destino = self.perfil / "NativeMessagingHosts"
        destino.mkdir(parents=True)
        shutil.move(escribir_manifiesto(carpeta, programa), destino)

    def url(self, web: str, ruta: str = "/") -> str:
        return f"http://{web}:{self.webs.server_port}{ruta}"

    def ir(self, pagina, direccion: str) -> None:
        # Al echar a la pestaña de una web, la navegación queda a medias: es lo que se busca.
        try:
            pagina.goto(direccion)
        except Error as error:
            assert (
                "ERR_ABORTED" in str(error)
                or "ERR_BLOCKED" in str(error)
                or ("interrupted" in str(error))
            ), error

    def esta_en(self, pagina, parte: str) -> bool:
        try:
            return parte in pagina.evaluate("location.href")
        except Error:  # a mitad de una navegación
            return False

    def en_extension(self, funcion: str, dato=None):
        return self.trabajador.evaluate(funcion, dato)

    def cerrar(self) -> None:
        self.contexto.close()
        self.webs.shutdown()
        self.webs.server_close()


def hay_navegador() -> bool:
    if sys.platform == "win32":
        programas = os.environ.get("PROGRAMFILES(X86)", "")
        return (Path(programas) / "Microsoft/Edge/Application/msedge.exe").exists()
    return CHROMIUM.exists()
