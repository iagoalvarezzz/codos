# Temporizador de concentración para Windows

`SPEC.md` es la especificación original. `PLAN_FASE1.md` y `PLAN_FASE2.md` recogen las decisiones posteriores: donde difieran, manda el plan más reciente.

## Órdenes

```bash
pip install -e ".[dev]"
ruff check .
pytest -v
```

## Reglas

- `src/concentracion/dominio/` es Python puro: sin Qt, sin Windows, sin SQLite y sin consultar la hora. El instante llega como argumento.
- Las pruebas usan `RelojSimulado`. Ninguna espera tiempo real, salvo `tests/test_edge.py`, que abre un navegador de verdad.
- La versión está en `pyproject.toml` y en `edge/extension/manifest.json`. Súbela en los dos al cambiar la extensión: así la aplicación pide a Edge que la recargue.
- El total de estudio se calcula siempre desde los tramos y nunca se guarda aparte. Las pruebas lo comparan con un resultado conocido de antemano.
- Nada se borra al recortar: el tiempo pasa a un tramo `descartado` que recuerda su tipo original.
- Una fase cada vez. Cada paso acaba con las pruebas en verde y la lista de lo que hay que comprobar a mano en Windows.
