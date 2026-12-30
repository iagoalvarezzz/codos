# Codos

Aplicación de Windows para hincar los codos. Estudias en bloques, tú decides cuándo empieza el descanso y el registro se queda en tu PC.

<p>
  <img src="docs/inicio.png" width="260" alt="Pantalla de inicio: 4 h, 10 bloques, asignaturas y botón Empezar">
  <img src="docs/estudio.png" width="260" alt="Tiempo extra sobre fondo negro, con el botón Descansar 10 min">
  <img src="docs/diario.png" width="260" alt="Diario de la semana con una barra por día">
</p>

**[Instalarla](#instalarla)** · [Todas las versiones](https://github.com/iagoalvarezzz/codos/releases)

Las capturas llevan datos de ejemplo.

Estado: las cuatro fases de la especificación están construidas. Reparte bloques y descansos, deja retrasar el descanso, bloquea en Edge las webs que elijas, cierra los programas que te distraen y guarda lo estudiado por asignatura.

## Cómo se usa

1. Elige cuánto quieres estudiar con − y +, o pulsa la cifra y escribe el tiempo: `47`, `1:30` o `2 h`. La aplicación reparte los descansos y calcula a qué hora terminas. Por debajo de 30 minutos, − lo deja en «Libre», sin límite.
2. Toca la asignatura y pulsa **Empezar**. La ventana se pone negra mientras estudias.
3. Al cumplirse el bloque suena un aviso y el tiempo sigue contando. Descansa cuando quieras: el descanso se alarga según lo que lleves. Cuando se acaba, pulsa **Seguir** para volver a estudiar. Si pulsas **Volver ya** antes, el bloque empieza al momento y lo que te faltaba se guarda en minutos enteros, redondeando hacia arriba.
4. Un bloque no se puede pausar, pero sí puedes gastar a mitad los minutos guardados: el botón **Descansar** sale solo si los tienes, y al volver el bloque sigue donde estaba. Ahí cada minuto empezado cuenta entero. Los que no gastes se suman al próximo descanso de esa sesión. Si te interrumpen o te despistas, al terminar puedes quitar esos minutos.
5. En **Diario**, las flechas pasan de una semana a otra y al tocar una barra se ve ese día. **Exportar** guarda todo en un archivo CSV para Excel. Si pones un objetivo semanal en **Ajustes**, ahí ves cuánto te falta.

Con una sesión en marcha, si cierras la ventana, la minimizas o pones otro programa delante, sigue contando y sale un mini contador en pantalla. Púlsalo para volver. Arrástralo a donde quieras: si lo acercas a una esquina o a un borde, se engancha y se funde con él, y para soltarlo basta con tirar. Lleva un **dibujo aleatorio** que se va trazando durante el bloque: hasta el final no sabes qué es. En el tiempo extra el lápiz lo repasa sin parar y en el descanso se va borrando. En **Ajustes**, **Más ajustes**, eliges cómo es: con el fondo **relleno** o solo con **cuatro esquinas** que marcan lo que ocupa, con el tiempo debajo o sin él, o con una **espiral**, más pequeña, en vez del dibujo. Ahí también puedes elegir que no salga. También queda un icono junto al reloj. Para salir del todo, botón derecho en cualquiera de los dos y **Salir**. En **Ajustes**, **Más ajustes**, puedes hacer que se abra con Windows, ya escondida en ese icono.

Si pasas 30 minutos o más sin tocar el teclado ni el ratón, al terminar te ofrece quitar ese rato. No quita nada por su cuenta. Solo mira cuánto hace de la última pulsación o movimiento, no qué teclas pulsas.

### Bloquear webs

1. En **Ajustes**, **Webs bloqueadas**, **Cambiar**, toca una sugerencia o escribe una dirección.
2. Pulsa **Conectar** y sigue los pasos. Se hace una vez: hay que activar el modo de desarrollador de Edge y cargar la extensión que prepara la aplicación.

<p>
  <img src="docs/webs.png" width="260" alt="Lista de webs bloqueadas, sugerencias y pasos para conectar con Edge">
  <img src="docs/bloqueada.png" width="420" alt="Página negra con el nombre de la web bloqueada y la hora del descanso">
</p>

Las webs se bloquean enteras mientras estudias y quedan libres en el descanso. En cuanto acaba, se vuelven a bloquear, aunque aún no hayas pulsado **Seguir**. Con una sesión en marcha no se puede cambiar la lista. El cierre y el diario muestran cuántas veces has intentado abrir cada una.

La extensión no lee las páginas que visitas. Solo funciona en Edge y en los perfiles donde la instales. Edge avisará de vez en cuando de que tienes una extensión en modo de desarrollador: si la desactivas, no se bloquea nada y la aplicación lo indica.

Si la aplicación se cierra de golpe, el bloqueo se levanta solo en 10 minutos como máximo.

### Bloquear programas

En **Ajustes**, **Programas**, **Cambiar**, toca los que quieras de «Abiertos ahora». Si falta alguno, ábrelo y aparecerá.

<p>
  <img src="docs/programas.png" width="260" alt="Lista de programas bloqueados, con el botón Forzar, y programas abiertos">
  <img src="docs/aviso.png" width="400" alt="Aviso: se cierra en 8, Discord, guarda lo que tengas abierto">
</p>

- **Bloquear** cierra los de la lista mientras estudias. **Permitir solo** cierra todo menos los de la lista, para temporadas de exámenes. Lo que es de Windows no se toca.
- Antes de cerrar un programa sale un aviso de 10 segundos. Después se le pide que se cierre, igual que al pulsar la X: si pregunta si quieres guardar, espera a que contestes.
- **Forzar** sirve para los que se esconden junto al reloj, como Discord. Si 10 segundos después siguen en marcha, los termina y se pierde lo que no hayas guardado.

En el descanso puedes abrirlos; al acabar, vuelve el aviso y se cierran. La lista tampoco se cambia con una sesión en marcha. A los programas que abras como administrador no se les puede pedir que se cierren: si pasa, la aplicación te lo dirá.

### Ajustes distintos para una asignatura

En **Ajustes**, junto a **General**, pulsa **+** y elige la asignatura. Desde entonces tiene sus propias duraciones, webs y programas, y se usan al elegirla en el inicio. Las demás siguen con los generales. La opción aparece cuando tienes al menos dos asignaturas.

El objetivo semanal, el modo estricto y **Abrir con Windows** valen para todas: se cambian con **General** elegido.

### Modo estricto

<p>
  <img src="docs/ajustes.png" width="260" alt="Ajustes con el perfil General elegido y el modo estricto activado">
  <img src="docs/salida.png" width="260" alt="¿Terminar antes de tiempo? Cuenta atrás de 38 segundos y la frase que hay que escribir">
</p>

Se activa en **Ajustes**. Para terminar antes de cumplir las horas que elegiste hay que esperar un minuto y escribir una frase. En «Libre» cuenta el bloque: cuando acaba, sales sin más.

Es un obstáculo, no un candado. Siempre puedes apagar el PC o terminar la aplicación desde el Administrador de tareas, y lo estudiado se conserva.

### Otras cosas

Para quitar una asignatura de la lista, pulsa sobre ella con el botón derecho. Lo que ya has estudiado sigue en el diario.

## Instalarla

Abre PowerShell desde el menú Inicio, pega esta línea y pulsa Intro:

```powershell
irm https://iagoalvarezzz.github.io/codos | iex
```

Descarga la última versión, la instala y abre Codos. Para actualizar, usa la misma línea: al acabar te dice si lo ha instalado, si lo ha actualizado y de qué versión a cuál, o si ya estaba al día.

Si prefieres no usar PowerShell, descarga `Codos-instalar.exe` de [la última versión](https://github.com/iagoalvarezzz/codos/releases/latest), ábrelo y pulsa **Instalar**: hace lo mismo. Como el programa no está firmado, Windows puede mostrar un aviso de SmartScreen: «Más información» y «Ejecutar de todas formas».

- No pide permisos de administrador. Se instala en `%LOCALAPPDATA%\Programs\Codos` y aparece en el menú Inicio.
- Al actualizar, Codos se cierra y se vuelve a abrir solo. Si hay una sesión en marcha, te pide que la termines antes.
- Se quita desde **Configuración**, **Aplicaciones**. Tus datos se quedan.

Los datos están en `%LOCALAPPDATA%\Concentracion\concentracion.db`. Para hacer una copia de seguridad, sal de la aplicación y copia ese archivo. La carpeta conserva el nombre que tenía Codos hasta la versión 0.4.2, para no perder nada al actualizar.

Si usabas la versión en zip, al instalar se conservan tus datos y la conexión con Edge. Después puedes borrar la carpeta que descomprimiste. El zip sigue disponible para usarla sin instalar.

## Desarrollo

```bash
pip install -e ".[dev]"
pytest -v
python -m concentracion
```

`tests/test_edge.py` abre un navegador real: Edge en Windows, o Chromium en `/opt/pw-browsers/chromium` en Linux. Si no lo encuentra, se omite.

Las pruebas de `tests/test_windows.py` y `tests/test_programas_windows.py` llaman a Windows de verdad: solo se ejecutan allí y con la variable `QT_QPA_PLATFORM` puesta a `windows`.

El icono se dibuja con `python empaquetado/hacer_icono.py`.

La especificación está en `SPEC.md` y las decisiones de cada fase, en `PLAN_FASE1.md`, `PLAN_FASE2.md`, `PLAN_FASE3.md` y `PLAN_FASE4.md`.

## Diseño y licencias de terceros

El aspecto sigue el de [weiki-weiki](https://github.com/iagoalvarezzz/weiki-weiki). Las tipografías Unbounded e Inter se distribuyen con licencia SIL Open Font License 1.1; los textos están en `src/concentracion/ui/recursos/`.
