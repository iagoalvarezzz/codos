# Codos, temporizador de estudio para Windows

`SPEC.md` es la especificación original. `PLAN_FASE1.md` a `PLAN_FASE4.md` recogen las decisiones posteriores: donde difieran, manda el plan más reciente.

## Órdenes

```bash
pip install -e ".[dev]"
ruff check .
pytest -v
```

## Reglas

- La aplicación se llama **Codos** (`NOMBRE`, en `src/concentracion/__init__.py`). Por dentro conserva `concentracion`, su nombre hasta la 0.4.2: el paquete, la carpeta de los datos, la base de datos, el arranque con Windows y el puente de Edge. No los cambies: quien ya la usa perdería sus datos o la conexión.
- `src/concentracion/dominio/` es Python puro: sin Qt, sin Windows, sin SQLite y sin consultar la hora. El instante llega como argumento.
- Las pruebas usan `RelojSimulado`. Ninguna espera tiempo real, salvo `tests/test_edge.py` y `tests/test_programas_windows.py`, que abren un navegador y programas de verdad.
- Lo que es de Windows no se cierra nunca. Todo lo que enumere o cierre programas pasa por `es_del_sistema`.
- La versión está en `pyproject.toml` y en `edge/extension/manifest.json`. Súbela en los dos al cambiar la extensión: así la aplicación pide a Edge que la recargue.
- El instalador (`empaquetado/instalador.iss`) busca la ventana `TITULO` y manda `WM_CERRAR`, de `sistema/windows.py`. Si cambias uno, cambia el otro: las versiones ya instaladas usan los valores de ahora.
- El total de estudio se calcula siempre desde los tramos y nunca se guarda aparte. Las pruebas lo comparan con un resultado conocido de antemano.
- `main` es lo que se ve al entrar en GitHub: al terminar un cambio, tiene que llegar ahí. Si al subir a `main` la versión es nueva y pasan las pruebas, se publica sola en Releases. Para que un cambio llegue a la descarga hay que subir la versión.
- Nada se borra al recortar: el tiempo pasa a un tramo `descartado` que recuerda su tipo original.
- Cada ejecución fallida en GitHub Actions le manda un correo al dueño del repositorio. Sube solo lo que ya pasa en local. Para probar algo que solo se ve en Windows, usa una rama temporal con `continue-on-error: true` en el trabajo: así la ejecución no cuenta como fallida. Lee el resultado en el registro, porque la marca saldrá verde igualmente. Cada prueba se corta a los 30 segundos y en GitHub el disco es más lento: si una de las que simulan el tiempo pasa de 10 allí, aligérala.
- La interfaz es lo más sencilla posible: antes de añadir un botón o un ajuste, mira si puede salir de lo que ya hay. No hay atajos de teclado.
- El texto se dibuja con `titular` o `texto`, de `ui/estilo.py`. Windows no dibuja las letras como Linux: si cambias tipografías o tamaños, míralo en capturas hechas con Windows al 100, 125 y 150 %.
- Una fase cada vez. Cada paso acaba con las pruebas en verde y la lista de lo que hay que comprobar a mano en Windows.
