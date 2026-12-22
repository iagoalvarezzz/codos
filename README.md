# Temporizador de concentración

Aplicación de Windows para estudiar en bloques. Tú decides cuándo empieza el descanso y el registro se queda en tu PC.

<p>
  <img src="docs/inicio.png" width="260" alt="Pantalla de inicio: 4 h, 10 bloques, asignaturas y botón Empezar">
  <img src="docs/estudio.png" width="260" alt="Tiempo extra sobre fondo negro, con el botón Descansar 10 min">
  <img src="docs/diario.png" width="260" alt="Diario de la semana con una barra por día">
</p>

Las capturas llevan datos de ejemplo.

Estado: fase 1 en construcción. Ya permite poner horas de estudio, retrasar descansos, recortar al cerrar y ver la semana por asignatura. Aún no bloquea webs ni programas, no avisa desde la bandeja y no impide que el PC se suspenda.

## Cómo se usa

1. Elige cuánto quieres estudiar con − y +, o pulsa la cifra y escribe el tiempo: `47`, `1:30` o `2 h`. La aplicación reparte los descansos y calcula a qué hora terminas. Por debajo de 30 minutos, − lo deja en «Libre», sin límite.
2. Toca la asignatura y pulsa **Empezar**. La ventana se pone negra mientras estudias.
3. Al cumplirse el bloque suena un aviso y el tiempo sigue contando. Descansa cuando quieras: el descanso se alarga según lo que lleves.
4. Al terminar puedes quitar minutos del final si te despistaste.
5. En **Diario**, las flechas pasan de una semana a otra y al tocar una barra se ve ese día.

Para quitar una asignatura de la lista, pulsa sobre ella con el botón derecho. Lo que ya has estudiado sigue en el diario.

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

El icono se dibuja con `python empaquetado/hacer_icono.py`.

La especificación está en `SPEC.md` y las decisiones y el estado de cada paso, en `PLAN_FASE1.md`.

## Diseño y licencias de terceros

El aspecto sigue el de [weiki-weiki](https://github.com/iagoalvarezzz/weiki-weiki). Las tipografías Unbounded e Inter se distribuyen con licencia SIL Open Font License 1.1; los textos están en `src/concentracion/ui/recursos/`.
