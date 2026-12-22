# Temporizador de concentración para Windows

`SPEC.md` es la especificación original. `PLAN_FASE1.md` recoge las decisiones posteriores: donde difieran, manda el plan.

## Órdenes

```bash
pip install -e ".[dev]"
ruff check .
pytest -v
```

## Reglas

- `src/concentracion/dominio/` es Python puro: sin Qt, sin Windows, sin SQLite y sin consultar la hora. El instante llega como argumento.
- Las pruebas usan `RelojSimulado`. Ninguna espera tiempo real.
- El total de estudio se calcula siempre desde los tramos y nunca se guarda aparte. Las pruebas lo comparan con un resultado conocido de antemano.
- Nada se borra al recortar: el tiempo pasa a un tramo `descartado` que recuerda su tipo original.
- Una fase cada vez. Cada paso acaba con las pruebas en verde y la lista de lo que hay que comprobar a mano en Windows.
