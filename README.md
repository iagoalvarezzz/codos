# Temporizador de concentración

Aplicación de Windows para estudiar en bloques. Tú decides cuándo empieza el descanso y el registro se queda en tu PC.

Estado: fase 1 en construcción. Ya permite poner horas de estudio, retrasar descansos, recortar al cerrar y ver la semana por asignatura. Aún no bloquea webs ni programas, no avisa desde la bandeja y no impide que el PC se suspenda.

## Probarla

1. En GitHub, abre **Actions**, entra en la última ejecución con marca verde y descarga `Concentracion-windows`.
2. Descomprime el zip entero y abre `Concentracion.exe`. No necesita Python.
3. Como el programa no está firmado, Windows puede mostrar un aviso de SmartScreen: «Más información» y «Ejecutar de todas formas».

Los datos están en `%LOCALAPPDATA%\Concentracion\concentracion.db`. Para hacer una copia de seguridad, cierra la aplicación y copia ese archivo.

## Desarrollo

```bash
pip install -e ".[dev]"
pytest -v
python -m concentracion
```

La especificación está en `SPEC.md` y las decisiones y el estado de cada paso, en `PLAN_FASE1.md`.
