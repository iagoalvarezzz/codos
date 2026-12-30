# Plan de la fase 4: perfiles, modo estricto y estadísticas

Recoge las decisiones tomadas al construir la fase 4 de `SPEC.md`. Donde difieran, manda este documento.

Etiquetas: **Hecho** (comprobado aquí), **Inferencia** (deducido) y **Supuesto** (sin comprobar).

## 1. Decisiones

Después de probar la fase 3 pediste menos complejidad y quitar los atajos de teclado. Por eso la fase 4 no añade botones a la pantalla de inicio, y Ajustes enseña menos que antes.

| N.º | Decisión | Motivo |
|---|---|---|
| D1 | Se quitan los atajos de teclado. La nota rápida sigue en el botón **Nota** y en el menú del icono | Lo pediste |
| D2 | Un perfil es una asignatura con ajustes propios. No hay otra lista de perfiles que elegir | Al tocar la asignatura en el inicio ya se cambia de perfil |
| D3 | Las asignaturas sin perfil usan el general, que es lo que ya tenías configurado | Si no creas ninguno, todo sigue igual |
| D4 | Cada perfil tiene sus duraciones, sus webs, sus programas y su modo **Bloquear** o **Permitir solo** | Lo dice la especificación |
| D5 | Un perfil nuevo empieza como copia del general. Al quitarlo deja de usarse, pero si lo vuelves a crear aparece como estaba | Quitarlo sin querer no pierde las listas |
| D6 | El perfil no se ofrece hasta que hay dos asignaturas | Con una sola no hay nada que distinguir |
| D7 | «Antes de tiempo» es antes de cumplir las horas previstas. En **Libre**, antes de acabar el bloque | Es lo que te propusiste al empezar |
| D8 | El modo estricto vale para todas las asignaturas, viene apagado y no se cambia con una sesión en marcha | Si se pudiera quitar a mitad, no serviría |
| D9 | Durante la espera el tiempo sigue contando. Al salir se puede recortar, como siempre | Si te arrepientes de salir, no has perdido nada |
| D10 | El objetivo de horas es semanal y para el total. Se ve en **Diario**, solo en la semana actual | El de las semanas pasadas pudo ser otro |
| D11 | El CSV lleva una línea por día y asignatura, en minutos, con punto y coma y coma decimal | Es lo que espera Excel con Windows en español de España (inferencia) |
| D12 | El descanso usa la pantalla de siempre, con una invitación a levantarte que cambia cada vez | No hace falta otra ventana ni pulsar nada |
| D13 | El descanso largo, su frecuencia, el aviso de tiempo extra y **Abrir con Windows** pasan a **Más ajustes** | Se tocan una vez |

## 2. Salida de emergencia

`PLAN_FASE1.md` dejó sin definir qué era. Queda así: el modo estricto pone un obstáculo y nunca te deja sin ordenador.

- Esperar un minuto y escribir la frase funciona siempre, sin conexión y sin contraseña.
- Lo que es de Windows no se cierra nunca, así que el Administrador de tareas está a mano. Si terminas la aplicación desde ahí, deja de cerrar programas en el acto y las webs quedan libres en 10 minutos como máximo.
- Apagar o reiniciar el PC no pregunta nada y guarda lo estudiado.

Terminarla desde el Administrador de tareas también sirve para saltarse el modo estricto. Está escrito como límite en `SPEC.md` y se acepta.

## 3. Datos

La base de datos pasa a la versión 5. Las tablas `ajuste`, `web` y `programa` llevan ahora una columna `perfil`: 0 es el general y los demás son el número de la asignatura. La tabla `perfil` dice qué asignaturas tienen el suyo.

La actualización conserva lo que hubiera. Una versión anterior de la aplicación no podrá abrir los datos una vez actualizados y lo dirá al arrancar.

El CSV se calcula desde los tramos, igual que el diario. Redondea a la centésima de minuto, o sea, 0,3 segundos por línea como máximo.

## 4. Pruebas

| Criterio de la especificación | Prueba |
|---|---|
| Cambiar de perfil cambia listas y duraciones | `test_cambiar_de_perfil_cambia_listas_y_duraciones` |
| En modo estricto, salir exige la espera y la frase | `test_salir_exige_la_espera_y_la_frase`, `test_salir_del_todo_tambien_cuesta`, `test_suspender_o_descansar_no_lo_salta` |
| La salida de emergencia sigue disponible | `test_la_salida_de_emergencia_sigue_disponible`, `test_apagar_windows_guarda_sin_preguntar`, `test_sin_noticias_de_la_aplicacion_el_bloqueo_caduca` |
| El CSV exportado suma lo mismo que el panel | `test_el_csv_suma_lo_mismo_que_el_panel`, con 18 días, recortes y sesiones que cruzan la medianoche |

`test_actualizar_desde_la_fase_3_conserva_los_datos` comprueba la actualización de los datos.

La prueba de la fase 3 que vigila los procesos de Windows falló una vez sin que la aplicación hubiera cerrado nada. Miraba si los servicios (`svchost.exe`) seguían vivos, y Windows los termina cuando no los necesita: en 75 segundos sin tocar nada desaparecieron dos (hecho). Ahora apunta las llamadas que cierran algo y exige que no haya ninguna.

## 5. Qué comprobarás a mano

1. **Actualizar.** Abre la versión nueva: deben seguir tus asignaturas, tu diario y tus listas.
2. **Perfil.** En **Ajustes**, junto a **General**, pulsa **+** y elige una asignatura. Cámbiale el bloque y una web. Al tocarla en el inicio cambia el reparto, y al estudiar otra vuelve lo general.
3. **Modo estricto.** Actívalo, empieza y pulsa **Terminar**. Prueba también con **Salir**, en el icono junto al reloj.
4. **Emergencia.** Con el modo estricto en marcha, termina la aplicación desde el Administrador de tareas. Al reabrirla, lo estudiado está guardado.
5. **CSV.** En **Diario**, **Exportar**, guárdalo y ábrelo con Excel. Deben salir tres columnas, y las sumas deben coincidir. Vuelve a exportar sin cerrar Excel: debe decirte que no ha podido.
6. **Descanso.** Aparece la invitación a levantarte y cambia en el siguiente.

## 6. Correcciones después de probarla

**Letras cortadas.** Había dos causas, vistas en capturas hechas con Windows:

- Windows encajaba cada letra en píxeles enteros. Con la pantalla al 125 o al 150 %, las curvas pequeñas salían planas por arriba y por abajo; al 100 %, las letras quedaban mal espaciadas. Ahora `estilo.py` pide que no lo haga. En Linux no se nota, así que hay que mirarlo en Windows.
- Los recuadros de las cifras grandes eran demasiado justos: recortaban el punto de la «i» en «Libre» y «5 min», y el borde izquierdo de cifras como «4» y «5». `tests/test_letras.py` comprueba que salen enteras.

**Mini contador.** El signo − lo reduce a un punto con el color del momento: negro al estudiar y amarillo en el descanso. No se esconde del todo porque Windows suele guardar los iconos junto al reloj en un desplegable y costaría recuperarlo.

**Mini contador detrás de otro programa (0.4.2).** Solo salía al minimizar o cerrar la ventana. Ahora sale también si cambias a otro programa con Alt+Tab o abres uno encima. La aplicación mira cinco puntos de la zona donde está el tiempo y basta con que otro programa tape uno. Si el otro programa queda al lado y el tiempo se sigue viendo, no sale.

**Nombre (0.5.0).** La aplicación pasa a llamarse **Codos**, por «hincar los codos». Cambia lo que se ve: las ventanas, el ejecutable, la extensión y la descarga. Los datos, el arranque con Windows y la conexión con Edge siguen usando el nombre antiguo por dentro, así que al actualizar no hay que configurar nada otra vez.

**Instalador (0.6.0).** `Codos-instalar.exe` instala o actualiza con un clic y sin permisos de administrador, y `instalar.ps1` lo descarga y lo ejecuta con una línea de PowerShell. Antes de copiar nada le pide a Codos que se cierre; Codos solo acepta si no hay una sesión sin guardar. Los puentes de Edge sí se cierran sin preguntar, porque solo pasan mensajes y Edge los vuelve a lanzar.

**Sin botón de pausa (0.7.0).** Se quita **Pausar** de la ventana y del menú del icono. Parar a mitad de bloque era una excusa fácil, y en el descanso dejaba congelarlo con las webs libres. Ahora cada momento tiene una sola forma de parar: ninguna en el bloque, **Descansar** en el tiempo extra y **Volver ya** en el descanso. La pausa solo queda para cuando el PC se suspende, porque ese rato no es estudio; al volver se pulsa **Reanudar** y las webs siguen bloqueadas mientras tanto. Si te interrumpen, ese rato cuenta y se puede quitar al terminar.

**Bloqueo al acabar el descanso (0.7.1).** Las webs y los programas vuelven a bloquearse en cuanto acaba el descanso o se pulsa **Volver ya**, sin esperar a **Seguir**. Antes bastaba con no pulsarlo para alargar el descanso. Cambia lo que decían D4 de la fase 2 y D10 de la fase 3 para el rato entre bloques.

**Línea corta.** El repositorio pasa a llamarse `codos` y publica `docs/` con GitHub Pages. `docs/index.html` es a la vez la portada y un guion de PowerShell que ejecuta `instalar.ps1`, así que la línea queda en `irm https://iagoalvarezzz.github.io/codos | iex`. Al terminar distingue tres casos: instalado, actualizado (de qué versión a cuál) y ya al día. Los distingue por la versión que el instalador deja apuntada en Windows, mirada antes y después.

**Descanso guardado (0.8.0).** Al pulsar **Volver ya**, lo que faltaba del descanso se guarda en minutos enteros, redondeando hacia arriba: con 4 min 10 s por delante se guardan 5. El próximo descanso suma lo guardado a lo que toque por lo trabajado, también si es el largo, y el tope de 20 minutos se aplica solo a la parte calculada. Si vuelves antes otra vez, se guarda lo que sobre de ese total. El botón ya muestra la suma («Descansar 10 min»), entre bloques se lee «Guardas 5 min para el próximo descanso» y la hora de terminar la cuenta. Dura lo que dura la sesión: al terminarla, lo guardado se pierde. No es estudio ni descanso hecho, así que no cambia los tramos ni el diario.

**Descanso a mitad de bloque (0.9.0).** Los minutos guardados se pueden gastar también a mitad de bloque. **Descansar** sale en ese momento solo si hay alguno, y ofrece solo los guardados. Al volver, el bloque sigue donde estaba, con el mismo número, y lo trabajado sigue contando para su propio descanso. Tampoco acerca el descanso largo ni permite saltarse el modo estricto. Al volver antes de uno de estos descansos se redondea hacia abajo, es decir, cada minuto empezado se gasta: hacia arriba bastaría con volver a los 59 segundos para descansar sin fin.

**Volver ya empieza el bloque (0.9.1).** Pulsarlo ya es confirmar, así que pasa directamente a estudiar, sin la pantalla de **Seguir**. Esa pantalla queda solo para cuando el descanso se acaba solo: puede que no haya nadie delante y no debe contar como estudio. Los minutos guardados se ven en el botón del bloque. Como ese botón sale en el mismo sitio que **Volver ya**, no atiende al segundo clic de un doble clic.

**Cierre del puente de Edge (0.9.0).** Al acabar podía fallar porque el hilo que lee de Edge seguía dentro de Qt mientras se desmontaba: 15 de 1.200 veces en Linux. Ahora termina sin desmontar nada, y ninguna de 1.200.

**Mini contador anclado al punto (0.9.2).** Antes se guardaba la esquina del contador entero. Cerca de un borde el contador no cabía, se corría hacia dentro y arrastraba el punto: hasta 118 píxeles desde el borde izquierdo y 36 desde el de abajo. Ahora lo que se guarda es el centro del punto, que forma parte del contador, y las cifras se despliegan hacia el lado donde caben. La ventana mide siempre lo mismo y lo que sobra es transparente, así que plegar y desplegar no la mueve. El punto se puede dejar a 12 píxeles del borde como mínimo, lo que necesita para desplegarse ahí. Además se llena según avanza el bloque o el descanso, para que plegado también diga algo. Quien ya tenía un sitio guardado lo conserva.

**Espiral del mini contador (0.9.3).** Sustituye al círculo que se llenaba. Crece con el bloque y con eso se calcula a ojo lo que falta. Desde la 0.9.4 empieza con unos 32 píxeles de ancho, el doble que antes, y acaba con unos 50; el contador desplegado crece a la par, de 56 a 68 de alto. En el tiempo extra la punta sigue avanzando, una vuelta cada 12 segundos, y las vueltas viejas se apagan al hundirse en el centro. Cada vuelta mide 1,85 veces la anterior, así que girarla equivale a alejarse de ella y nunca se queda sin sitio. En el descanso se deshace. No lleva círculo de fondo, solo un contorno pegado, para que al empezar no haya un hueco vacío. El signo − sale al pasar el ratón por encima. Solo se pinta mientras se ve.

**Dibujo aleatorio (0.10.0).** Otra figura para el mini contador, que se elige en **Más ajustes** entre **Espiral** y **Dibujo aleatorio**.

- **Se forma sin pistas.** Empieza en un punto y se va trazando hasta completarse con el bloque. No se ve por dónde va a ir, ni la aplicación dice en ningún sitio qué dibujos hay ni cuál toca. Por eso `ui/dibujos.py` tampoco les pone nombre.
- **Al pulsarlo** aparece o se quita el fondo con el tiempo, sin mover el dibujo. Pulsar el tiempo abre la ventana, como con las cifras de la espiral.
- **Tiempo extra.** El dibujo ya está completo y el lápiz lo repasa sin parar, una vez cada 14 segundos.
- **Descanso.** Se borra a la vez que pasa. Si interrumpe un bloque, se borra desde donde iba, no desde el dibujo entero, para no destaparlo; al volver, sigue.
- **Azar.** Sale uno distinto en cada bloque y ninguno se repite hasta que han salido todos. Los que faltan se recuerdan al cerrar la aplicación.
- **Tamaño.** 140 × 164 píxeles con el fondo. Cada figura recuerda su propio sitio.

**Esquinas y dibujo por defecto (0.10.1).** Sin el fondo, al empezar solo se veía un punto y no había forma de saber cuánto iba a ocupar el dibujo. Ahora cuatro esquinas marcan siempre su sitio, 140 × 140 píxeles, y dentro se puede coger por cualquier parte. A cambio, ahí los clics ya no llegan al programa de debajo. No es un contorno entero porque la línea pasaría por encima del texto. De fábrica viene el dibujo, también para quien actualice sin haber elegido figura; quien haya elegido conserva la suya.

**Todo se elige en los ajustes (0.11.0).** Pidió que el aspecto del mini contador no cambie al pulsarlo. Ahora pulsarlo en cualquier parte abre la ventana y arrastrarlo lo mueve. Sustituye a lo de plegar y desplegar de los apartados anteriores, también en la espiral, para que las dos figuras se usen igual.

- **Fondo.** Relleno, como viene, o cuatro esquinas. La espiral no lo lleva: sola no tiene fondo y con el tiempo va siempre en su pastilla, así que con ella esta línea no sale.
- **Reloj.** Viene quitado. Sin él, el tiempo sale al dejar el ratón encima. Con las esquinas, las cifras llevan una pastilla debajo, porque sobre el texto de otro programa no se leían.
- **Sitio.** Quitar o poner el tiempo no mueve la figura, salvo que ya no quepa en la pantalla.
- **Al actualizar.** Se empieza con el fondo y sin el tiempo, se tuviera plegado o no.

**Se engancha a las esquinas (0.12.0).** Pegado a una esquina de la pantalla, el redondeo del cuadrado dejaba un hueco. Eligió la forma «líquida» en un borrador con tres.

- **Forma.** La esquina que toca la pantalla se vuelve recta, las dos que tocan un borde se abren hacia él en una curva de 20 píxeles y la de dentro sigue redonda. Donde toca, pierde la línea. En un solo borde hace lo mismo con sus dos esquinas.
- **Movimiento.** Se estira desde 64 píxeles, se pega a menos de 30 y se suelta a más de 74. Entre medias cede como una goma. Las cuentas están en `ui/enganche.py`, sin Qt.
- **Abajo** se engancha a la barra de tareas, para no taparla. Si cambia la resolución o la barra, sigue en su esquina.
- **Con las cuatro esquinas** en vez del fondo también se engancha, y la que toca se vuelve recta. No hay fondo que fundir con el borde.
- **La espiral** no cambia: es redonda y no tiene esquinas que rellenar.
- **De fábrica** sale ya enganchado abajo a la derecha. Quien lo tuviera a menos de 30 píxeles de un borde lo verá enganchado al actualizar.
- **La ventana** mide 80 píxeles más por cada lado para poder deformarse. Esa parte es transparente y deja pasar los clics.

**Quitar y poner el mini contador, en los ajustes (0.12.1).** Se quitaba con el botón derecho en el propio mini y, al desaparecer, no había forma evidente de recuperarlo: solo quedaba el menú del icono junto al reloj. Ahora la línea **Mini contador** de **Más ajustes** pasa por dibujo aleatorio, espiral y no mostrar, y la opción ya no está en ningún menú. A cambio, no se puede quitar a mitad de una sesión. Quien lo quitó antes de actualizar lo ve en **No mostrar**.

## 7. Qué queda

La especificación deja cuatro ideas para más adelante: bloquear partes de una web, como YouTube Shorts; crear sesiones desde Google Calendar; poner música al empezar, y una aplicación para el móvil. Ninguna está empezada.
