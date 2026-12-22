# Plan de la fase 3: bloqueo de programas

Recoge las decisiones tomadas al construir la fase 3 de `SPEC.md`. Donde difieran, manda este documento.

Etiquetas: **Hecho** (comprobado aquí o en la fuente citada), **Inferencia** (deducido) y **Supuesto** (sin comprobar).

## 1. Decisiones

| N.º | Decisión | Motivo |
|---|---|---|
| D1 | Hay dos listas, **Bloquear** y **Permitir solo**, y se usa una. Al cambiar de modo la otra se conserva | La de permitidos es para temporadas de exámenes: al volver no hay que rehacer la habitual |
| D2 | Una lista vacía nunca cierra nada, tampoco la de permitidos | Si no, elegir **Permitir solo** antes de añadir nada cerraría todo |
| D3 | El programa se identifica por el nombre de su archivo, como `discord.exe` | La carpeta cambia con cada actualización en programas como Discord (supuesto) |
| D4 | Se elige entre los programas abiertos, no buscando un archivo | El acceso directo de muchos programas apunta a un lanzador, no al programa que se ve (inferencia). Así se añade el que Windows detectará |
| D5 | Cuenta como abierto lo que tiene botón en la barra de tareas [1] | Los procesos de fondo no estorban y cerrarlos puede romper algo |
| D6 | Lo que ya estaba abierto al empezar también se cierra, con el mismo aviso, pero no cuenta como intento | Tenerlo abierto antes de empezar no es una distracción |
| D7 | Si el programa sigue abierto un minuto después, sale otro aviso de 10 segundos y se vuelve a pedir el cierre | Sin esto, pulsar «Cancelar» una vez bastaría para saltárselo |
| D8 | Si hay una pregunta en pantalla no se vuelve a pedir el cierre de esa ventana | Pulsar la X de la pregunta equivale a contestarla. Windows deshabilita la ventana que hay detrás de un cuadro modal [2] y así se reconoce |
| D9 | **Forzar** pide primero el cierre normal y, si 10 segundos después el programa sigue en marcha, lo termina | Da una segunda ocasión de guardar. Apagado al principio, y no existe en **Permitir solo** |
| D10 | Rige las mismas horas que las webs: bloque, tiempo extra y sus pausas. En el descanso y entre bloques no se cierra nada | Un solo comportamiento que recordar |
| D11 | Los otros navegadores instalados salen como sugerencia. Se leen del registro de Windows [6] | Es la salida que daba la especificación para los navegadores sin extensión |

## 2. Cómo funciona

1. Mientras se estudia, la aplicación mira una vez por segundo qué ventanas hay abiertas (`sistema/programas.py`).
2. `dominio/programas.py` decide con esa lista. No llama a Windows ni consulta la hora, así que se prueba con un reloj simulado.
3. Al aparecer un programa prohibido sale el aviso, encima de todo y sin quitar el teclado, con la cuenta atrás.
4. A los 10 segundos se envía `WM_CLOSE`, el mensaje que recibe una ventana al pulsar la X. El programa puede preguntar y no cerrarse [3].
5. Si **Forzar** está activado, 10 segundos después se usa `TerminateProcess`, que acaba con el programa sin preguntar [4].

**Lo que no se toca.** Todo lo que está en la carpeta de Windows (Explorador, Configuración, Administrador de tareas), el antivirus, los widgets y el teclado táctil. Tampoco lo que no se puede identificar. La comprobación está en un solo sitio, `es_del_sistema`, y se repite justo antes de terminar un proceso.

## 3. Límites

| Límite | Qué ocurre | Tipo |
|---|---|---|
| Programas abiertos como administrador, sin **Forzar** | Windows no deja pedirles el cierre desde una aplicación normal [5]. Sale un aviso para que lo cierres tú | Hecho |
| Programas abiertos como administrador, con **Forzar** | Se intenta. El nivel de integridad no lo impide [7], pero sus permisos pueden hacerlo, y entonces sale el mismo aviso | Sin comprobar en un PC con control de cuentas |
| Programas que viven en la carpeta de Windows, como el Bloc de notas clásico | No se pueden bloquear | Hecho |
| Aplicaciones antiguas de la Tienda minimizadas | Se detectan al restaurarlas | Supuesto |
| Otro escritorio virtual | El programa se detecta al pasar a ese escritorio | Inferencia |
| Juegos a pantalla completa exclusiva | El aviso puede no verse. Suena un pitido y el cierre se pide igual | Supuesto |
| Programas que comparten archivo, como los de Java (`javaw.exe`) | Bloquear uno los bloquea todos | Inferencia |
| Steam | Su ventana puede pertenecer a `steamwebhelper.exe`. Por eso conviene añadirlo con él abierto | Supuesto |
| Cambiar el nombre del archivo o cerrar la aplicación | Se salta el bloqueo. Está pensado para frenar un impulso | Hecho |

## 4. Pruebas

`tests/test_programas.py` cubre las reglas, las pantallas y los datos con reloj simulado. `tests/test_programas_windows.py` abre programas de verdad en la máquina Windows de GitHub.

| Criterio de la especificación | Prueba |
|---|---|
| Aviso en menos de 2 segundos y cierre a los 10 | `test_aviso_en_dos_segundos_y_cierre_a_los_diez`, en Windows y con tiempo real |
| Ningún proceso del sistema se ve afectado | `test_lo_que_es_de_windows_ni_se_ve_ni_se_cierra`, `test_con_solo_permitidos_no_entra_nada_de_windows`, `test_lo_que_es_de_windows_no_se_toca` |
| Con un documento sin guardar y sin forzar, no se pierde nada | `test_con_algo_sin_guardar_pregunta_y_se_le_espera`, `test_un_documento_sin_guardar_no_se_pierde` |

En la máquina de pruebas, en cuatro ejecuciones, el aviso salió entre 0,22 y 0,36 segundos después de abrirse el programa y el cierre se pidió entre 9,99 y 10,74 segundos después del aviso. Se mira una vez por segundo, así que puede variar hasta un segundo. También se cierra ahí Google Chrome, con la misma orden que recibe al pulsar la X.

## 5. Qué comprobarás a mano

1. **Elegir.** Abre Discord y en **Ajustes**, **Programas**, **Cambiar**, debe aparecer en «Abiertos ahora». Tócalo.
2. **Cierre.** Empieza un bloque y ábrelo. Sale el aviso con la cuenta atrás y a los 10 segundos se cierra. Mientras tanto puedes seguir escribiendo en otro programa.
3. **Documento sin guardar.** Añade Word o el programa que uses, escribe algo sin guardar y empieza un bloque. Debe preguntarte y esperar.
4. **Bandeja.** Si Discord sigue junto al reloj después de cerrarse, activa **Forzar** y repite.
5. **Descanso.** Durante el descanso puedes abrirlo. Al volver a estudiar sale el aviso otra vez.
6. **Permitir solo.** Guarda tu trabajo antes. Añade los que necesitas y empieza un bloque: se pide el cierre de los demás. Dime si aparece algo que no debería cerrarse.
7. **Steam y juegos.** Comprueba que se detectan con el nombre correcto.
8. **Aplicaciones de la Tienda.** Prueba con una, por ejemplo WhatsApp o Calculadora. La máquina de pruebas no las tiene.

## Fuentes

1. Microsoft Learn: [La barra de tareas](https://learn.microsoft.com/en-us/windows/win32/shell/taskbar)
2. Microsoft Learn: [Cuadros de diálogo modales](https://learn.microsoft.com/en-us/windows/win32/dlgbox/about-dialog-boxes)
3. Microsoft Learn: [WM_CLOSE](https://learn.microsoft.com/en-us/windows/win32/winmsg/wm-close)
4. Microsoft Learn: [TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess)
5. Microsoft Learn: [PostMessage y los niveles de integridad](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-postmessagew)
6. Microsoft Learn: [Registro de navegadores](https://learn.microsoft.com/en-us/windows/win32/shell/reg-middleware-apps)
7. Microsoft Learn: [Qué puede hacer un proceso con otro de más integridad](https://learn.microsoft.com/en-us/previous-versions/dotnet/articles/bb625962%28v=msdn.10%29)
