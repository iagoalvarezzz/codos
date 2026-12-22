# Plan de la fase 2: bloqueo de webs en Edge

Recoge las decisiones tomadas al construir la fase 2 de `SPEC.md`. Donde difieran, manda este documento.

Etiquetas: **Hecho** (comprobado aquí o en la fuente citada), **Inferencia** (deducido) y **Supuesto** (sin comprobar).

## 1. Decisiones

| N.º | Decisión | Motivo |
|---|---|---|
| D1 | La extensión y la aplicación hablan por Native Messaging, sin servidor en 127.0.0.1 | No abre ningún puerto ni necesita clave. Edge solo deja usar el puente a la extensión cuyo identificador está en el archivo de registro [1][2]. Hecho |
| D2 | Las reglas de bloqueo son de sesión, no dinámicas | Desaparecen al cerrar Edge y no pueden quedarse olvidadas [3]. Hecho |
| D3 | Una sola caducidad: 10 minutos desde la última señal de la aplicación, que la repite cada minuto | La especificación daba dos plazos distintos, «10 minutos» y «hasta el final previsto». Con un bloque de 50 minutos el segundo podía ser de 49 |
| D4 | El bloqueo sigue durante la pausa de un bloque o del tiempo extra. En el descanso, entre bloques y al terminar, las webs quedan libres | Si la pausa lo levantara, bastaría un clic para saltárselo |
| D5 | Se bloquea la página, no lo que otra web incrusta | Un vídeo de YouTube dentro del campus virtual sigue funcionando |
| D6 | La extensión no puede leer el contenido de las páginas | No pide permiso sobre ninguna web. A la aplicación solo le llega el nombre de la web de tu lista que has intentado abrir |
| D7 | Además de las reglas, la extensión vigila las pestañas | Las reglas del navegador no ven las páginas que una web sirve desde su propia copia guardada [3]. Hecho, reproducido en una prueba |
| D8 | La extensión vive en `%LOCALAPPDATA%\Concentracion\extension` | Es un sitio fijo: cambiar de versión o de carpeta no obliga a instalarla otra vez |
| D9 | No se toca el registro de Windows hasta que pulsas **Conectar** | Después se actualiza en cada arranque |
| D10 | La lista solo se cambia sin sesión en marcha, tampoco en el descanso | Criterio de aceptación de la especificación |

## 2. Cómo funciona

1. La aplicación calcula qué hay que bloquear a partir del estado del motor (`dominio/bloqueo.py` y `Motor.bloquea`).
2. `edge/servidor.py` lo envía cuando cambia y lo repite cada minuto con una hora de caducidad.
3. Edge lanza el mismo `Concentracion.exe` como puente (`edge/puente.py`). Solo pasa mensajes de un lado a otro y termina cuando Edge se cierra.
4. La extensión (`edge/extension/`) pone la regla, cambia las pestañas ya abiertas por la página de aviso y cuenta los intentos.

La extensión recorta a 10 minutos cualquier caducidad mayor, aunque la pida la aplicación.

## 3. Límites

| Límite | Qué ocurre | Tipo |
|---|---|---|
| Edge avisa de que hay extensiones en modo de desarrollador | El aviso no se puede quitar para siempre [4] | Hecho |
| Apagar el modo de desarrollador | La extensión deja de cargarse. La aplicación lo muestra como «Edge sin conectar» | Hecho, comprobado en Chromium |
| Permitir en InPrivate | Hay que activarlo a mano. Mientras no lo esté, la aplicación lo avisa | Hecho |
| Aviso en InPrivate | Sale la página de error de Edge en lugar de la de la aplicación, porque ahí no se pueden abrir páginas de una extensión | Hecho, comprobado en Chromium |
| Otros navegadores y perfiles de Edge sin la extensión | No se bloquean. Los navegadores podrán ir en la lista de programas de la fase 3 | Hecho |
| Quitar la extensión, o matar la aplicación y reabrir Edge | Levanta el bloqueo. Está pensado para frenar un impulso, no a quien quiera saltárselo | Hecho |

**Decisión abierta: publicar la extensión.** En la tienda de Edge, sin aparecer en las búsquedas, desaparecerían el aviso y el modo de desarrollador. El registro es gratuito [5] y la revisión tarda hasta siete días hábiles [6]. Exige una cuenta de Microsoft con tus datos y repetir la revisión en cada cambio. Recomendación: usarla así unas semanas y publicarla solo si el aviso molesta.

## 4. Pruebas

`tests/test_edge.py` abre un navegador real con la extensión, el puente y la aplicación conectados. En Linux usa Chromium. En GitHub usa Edge sobre Windows, dos veces: con el código y con el ejecutable ya empaquetado.

| Criterio de la especificación | Prueba |
|---|---|
| Un dominio de la lista no carga, tampoco en InPrivate | `test_bloquea_la_web_entera_y_deja_las_demas`, `test_bloquea_en_inprivate` |
| Una pestaña abierta antes deja de poder usarse | `test_la_pestana_abierta_antes_deja_de_poder_usarse` |
| Si se mata la aplicación, se levanta en 10 minutos como máximo | `test_sin_noticias_de_la_aplicacion_el_bloqueo_caduca`, `test_ningun_bloqueo_dura_mas_de_diez_minutos_sin_renovarse` |
| Con el temporizador en marcha no se puede editar la lista | `test_la_lista_no_se_cambia_con_el_temporizador_en_marcha` |

La de reabrir el navegador solo se ejecuta en Linux: necesita modificar el perfil, y en Windows el navegador protege esos ajustes contra cambios externos (inferencia, confianza alta). Por eso está en la lista de comprobaciones a mano.

## 5. Qué comprobarás a mano

1. **Conectar.** En **Ajustes**, **Webs bloqueadas**, **Cambiar**, añade youtube.com, pulsa **Conectar** y sigue los pasos. Debe acabar en «Conectado» sin aviso sobre InPrivate.
2. **Bloqueo.** Abre YouTube, empieza un bloque y mira la pestaña: debe cambiar a la página negra. Prueba también en InPrivate.
3. **Descanso.** Al empezar el descanso, la página negra pasa a amarilla con el botón **Abrir**.
4. **Reinicio de Edge.** Cierra Edge del todo durante un bloque y ábrelo. En unos segundos YouTube debe estar bloqueado.
5. **Reinicio del PC.** Al volver, la aplicación debe decir «Conectado» sin repetir la instalación.
6. **Matar la aplicación.** Durante un bloque, termínala desde el Administrador de tareas. YouTube sigue bloqueado y se libera antes de 10 minutos.
7. **Campus virtual.** Con youtube.com en la lista, un vídeo incrustado en una clase debe verse.
8. **Aplicaciones web.** Si tienes YouTube o Instagram instaladas como aplicación de Edge, comprueba si se bloquean. Supuesto: sí, porque usan el mismo perfil.

## Fuentes

1. Chrome para desarrolladores: [Native messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
2. Microsoft Learn: [Native messaging en Edge](https://learn.microsoft.com/en-us/microsoft-edge/extensions/developer-guide/native-messaging)
3. Chrome para desarrolladores: [declarativeNetRequest](https://developer.chrome.com/docs/extensions/reference/api/declarativeNetRequest)
4. Microsoft Support: [notificación de extensión en modo de desarrollador](https://support.microsoft.com/es-ES/edge/developer-mode-extension-notification)
5. Microsoft Learn: [cuenta de desarrollador de extensiones](https://learn.microsoft.com/en-us/microsoft-edge/extensions/publish/create-dev-account)
6. Microsoft Learn: [publicar una extensión](https://learn.microsoft.com/en-us/microsoft-edge/extensions/publish/publish-extension)
7. Microsoft Learn: [instalar una extensión local en Edge](https://learn.microsoft.com/es-es/microsoft-edge/extensions/getting-started/extension-sideloading)
