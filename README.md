# Temporizador de concentración

Aplicación de Windows para estudiar en bloques. Tú decides cuándo empieza el descanso y el registro se queda en tu PC.

<p>
  <img src="docs/inicio.png" width="260" alt="Pantalla de inicio: 4 h, 10 bloques, asignaturas y botón Empezar">
  <img src="docs/estudio.png" width="260" alt="Tiempo extra sobre fondo negro, con el botón Descansar 10 min">
  <img src="docs/diario.png" width="260" alt="Diario de la semana con una barra por día">
</p>

Las capturas llevan datos de ejemplo.

Estado: fase 1 construida. Reparte bloques y descansos, deja retrasar el descanso, avisa desde la bandeja y guarda lo estudiado por asignatura. Aún no bloquea webs ni programas.

## Cómo se usa

1. Elige cuánto quieres estudiar con − y +, o pulsa la cifra y escribe el tiempo: `47`, `1:30` o `2 h`. La aplicación reparte los descansos y calcula a qué hora terminas. Por debajo de 30 minutos, − lo deja en «Libre», sin límite.
2. Toca la asignatura y pulsa **Empezar**. La ventana se pone negra mientras estudias.
3. Al cumplirse el bloque suena un aviso y el tiempo sigue contando. Descansa cuando quieras: el descanso se alarga según lo que lleves.
4. Al terminar puedes quitar minutos del final si te despistaste.
5. En **Diario**, las flechas pasan de una semana a otra y al tocar una barra se ve ese día.

Si cierras la ventana con una sesión en marcha, sigue contando: queda un mini contador en pantalla y un icono junto al reloj. Para salir del todo, botón derecho en cualquiera de los dos y **Salir**. En **Ajustes** puedes hacer que se abra con Windows, ya escondida en ese icono.

Atajos, que se cambian en **Ajustes** y funcionan desde cualquier programa:

| Atajo | Qué hace |
|---|---|
| Ctrl+Alt+P | Pausar o reanudar |
| Ctrl+Alt+D | Descansar, volver del descanso o empezar el siguiente bloque |
| Ctrl+Alt+N | Apuntar una idea para verla en el descanso |

Si pasas 30 minutos o más sin tocar el teclado ni el ratón, al terminar te ofrece quitar ese rato. No quita nada por su cuenta. Solo mira cuánto hace de la última pulsación o movimiento, no qué teclas pulsas.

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

Las pruebas de `tests/test_windows.py` llaman a Windows de verdad: solo se ejecutan allí y con la variable `QT_QPA_PLATFORM` puesta a `windows`.

El icono se dibuja con `python empaquetado/hacer_icono.py`.

La especificación está en `SPEC.md` y las decisiones y el estado de cada paso, en `PLAN_FASE1.md`.

## Diseño y licencias de terceros

El aspecto sigue el de [weiki-weiki](https://github.com/iagoalvarezzz/weiki-weiki). Las tipografías Unbounded e Inter se distribuyen con licencia SIL Open Font License 1.1; los textos están en `src/concentracion/ui/recursos/`.
