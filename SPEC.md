# Mapa del proyecto: temporizador de concentración para Windows

22 dic 2026 · @getulio

## Objetivo y principios

Una aplicación de Windows para estudiar en bloques. Tiene un temporizador con descanso aplazable, bloquea aplicaciones y webs, y guarda en el propio PC el tiempo concentrado.

- Siempre hay una salida de emergencia. El bloqueo pone obstáculos, pero nunca te deja sin acceso al ordenador.

- Todo es local, sin cuentas ni nube.

- Si la aplicación falla, los bloqueos caducan solos.

- Se construye por fases y cada fase se puede usar.

**Alternativa que ya existe.** Cold Turkey Blocker bloquea webs en su versión gratuita; la versión Pro, de pago único, bloquea aplicaciones y añade horarios, candados y descansos ([precios](https://getcoldturkey.com/pricing/)). Construir la tuya compensa por el descanso aplazable a tu manera, el registro por asignatura y lo que aprendas al hacerla.

## Funciones por fase

Las tres funciones marcadas como núcleo quedan cubiertas al terminar la fase 3.

### Fase 1: temporizador y registro

- **Temporizador configurable** con bloque, descanso corto y descanso largo.

- **Descanso aplazable** (núcleo): el bloque sigue contando hasta que pulses «Descansar».

- **Registro del tiempo concentrado** (núcleo), por día y por asignatura.

- **Objetivo de la sesión:** escribes qué vas a hacer y al cerrar marcas si lo hiciste.

- **Icono en la bandeja, mini contador y atajos de teclado** para pausar, descansar y abrir la nota rápida.

- **Nota rápida de distracciones:** apuntas la idea que te asalta y la miras en el descanso.

### Fase 2: bloqueo de webs

- **Bloqueo de webs enteras** (núcleo) en Edge, por ejemplo todo youtube.com.

- **Contador de intentos bloqueados**, para saber qué te tienta más.

### Fase 3: bloqueo de aplicaciones

- **Bloqueo de programas** (núcleo) mientras dura el bloque y el tiempo extra: avisa y cierra.

- **Lista negra o lista blanca.** La blanca solo deja abrir lo permitido y sirve para semanas de exámenes.

### Fase 4: hábitos y control

- **Perfiles** (una asignatura, el TFG, práctica musical), cada uno con sus listas y duraciones.

- **Modo estricto:** para salir antes de tiempo hay que esperar 60 segundos y escribir una frase.

- **Panel de estadísticas** semanal, objetivo de horas y exportación a CSV.

- **Pantalla de descanso** que te invita a levantarte.

### Más adelante

- Bloqueo por ruta, por ejemplo solo los Shorts.

- Sesiones programadas desde Google Calendar.

- Música al empezar el bloque.

- Aplicación complementaria para el móvil.

## Sesión, descanso aplazable y registro

Al cumplirse el bloque suena un aviso, el contador pasa a tiempo extra y los bloqueos siguen activos. El descanso empieza solo cuando lo pulsas.

![Estados de una sesión: Preparado, Bloque, Tiempo extra, Descanso](docs/estados-sesion.png)

estados de una sesión

- Valores iniciales: 25 minutos de bloque, 5 de descanso y 15 de descanso largo cada cuatro bloques.

- Descanso proporcional: el mayor entre el descanso base y una quinta parte de lo trabajado, con tope de 20 minutos. Un bloque de 50 minutos da 10.

- El tiempo extra no tiene tope. Los avisos suaves a los 50 y 90 minutos seguidos son configurables y no cortan la sesión.

- Al acabar el descanso suena un aviso, pero el siguiente bloque lo arrancas tú.

- Tiempo de estudio = bloque + tiempo extra − pausas. Con el temporizador en marcha todo cuenta, aunque no toques el PC.

- Durante la sesión la app impide que Windows se suspenda solo. Si lo suspendes tú, el tramo se cierra en ese momento.

- Al cerrar la sesión ves el total y puedes recortarlo, por si te fuiste y lo dejaste en marcha.

- Las listas de webs y programas solo se cambian con el temporizador parado: ni en bloque, ni en tiempo extra, descanso o pausa.

**Qué dice la evidencia.** Un estudio con 94 universitarios en una sesión de 2 horas comparó Pomodoro, Flowtime y descansos libres ([Smits et al., 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12292963/)). No halló diferencias significativas en productividad media, tareas completadas ni flujo; con Pomodoro la fatiga subió más rápido que con descansos libres. La muestra era pequeña y casi toda de mujeres estudiantes de Psicología, así que las duraciones deben ser ajustables.

## Bloqueo: método y límites

Las webs se bloquean enteras con una extensión propia para Edge, y los programas desde la aplicación.

- **Webs:** la extensión usa [declarativeNetRequest](https://developer.chrome.com/docs/extensions/reference/api/declarativeNetRequest), la API del navegador para bloquear peticiones con reglas. Se descartan el DNS (exige apagar el DNS seguro y no corta conexiones ya abiertas), el archivo hosts (obliga a escribir cada subdominio) y la directiva URLBlocklist de Edge, que [no se aplica a perfiles con cuenta de Microsoft](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/urlblocklist).

- **Programas:** la aplicación avisa, deja 10 segundos para guardar y pide el cierre normal, como al pulsar la X. Si el programa pregunta si guardar, espera a que contestes y no lo mata. Nunca toca procesos del sistema.

- **Bandeja:** algunos programas, como Discord, al cerrarlos solo se esconden y siguen avisando. Cada programa tiene una opción de cierre forzado, desactivada al principio.

- **Notificaciones:** activar «No molestar» desde el programa no está en el alcance. La API de Windows para iniciar una sesión de concentración es [de acceso limitado](https://learn.microsoft.com/en-us/uwp/api/windows.ui.shell.focussessionmanager.trystartfocussession?view=winrt-26100) y requiere un token de Microsoft.

| Límite                                                                                 | Respuesta del diseño                                                                          | Tipo y confianza |
|----------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|------------------|
| En InPrivate la extensión no actúa hasta que la permites a mano                        | El asistente inicial lo pide y la app lo comprueba                                            | Hecho, alta      |
| Un navegador sin extensión se salta el bloqueo                                         | Tratarlo como programa bloqueado                                                              | Inferencia, alta |
| Las pestañas ya abiertas y la navegación interna de webs como YouTube pueden escaparse | Revisar pestañas al empezar y vigilar cambios de dirección                                    | Inferencia, alta |
| Puedes cerrar la app desde el Administrador de tareas                                  | El modo estricto añade fricción y no promete ser infranqueable                                | Hecho, alta      |
| Las reglas dinámicas del navegador sobreviven al reinicio                              | Cada bloqueo caduca al final previsto, o a los 10 minutos sin señal de la app en tiempo extra | Hecho, alta      |
| El móvil queda fuera                                                                   | Dejarlo en otra habitación                                                                    | Hecho, alta      |

## Arquitectura, stack y datos

Propuesta: Python con PySide6 para la interfaz, SQLite para los datos y una extensión en JavaScript. Como ya programas en Python, podrás revisar lo que escriba Claude Code (inferencia, confianza media).

![Componentes: interfaz, motor de sesión, vigilante, servidor local, extensión, SQLite](docs/arquitectura.png)

componentes y conexiones

- **Ejecutable:** empaquetado con PyInstaller, con opción de arrancar con Windows.

- **Comunicación:** servidor local en 127.0.0.1 con clave secreta y comprobación de origen, para que ninguna web pueda darle órdenes. Claude Code debe compararlo con Native Messaging antes de decidir.

- **Alternativa de lenguaje:** C# con .NET si prefieres una integración más nativa con Windows.

| Tabla             | Campos                                                     |
|-------------------|------------------------------------------------------------|
| sesion            | inicio, fin, perfil, asignatura, objetivo, resultado       |
| tramo             | sesión, tipo (bloque, extra, descanso, pausa), inicio, fin |
| intento_bloqueado | sesión, hora, tipo, destino                                |
| perfil            | nombre, duraciones, modo de lista, webs y programas        |

## Trabajo con Claude Code

Exporta este documento como SPEC.md y construye una fase cada vez. La [guía de Claude Code](https://code.claude.com/docs/en/best-practices) recomienda implementar desde una especificación en una sesión nueva y darle pruebas que pueda ejecutar.

Primer mensaje para pegar:

Lee SPEC.md. En modo plan, propón la estructura del proyecto y el plan de la fase 1.  
Pregúntame todo lo que esté sin decidir antes de escribir código.  
Haz que el reloj se pueda simular en las pruebas.  
Al terminar la fase, enséñame la salida de las pruebas y la lista de lo que debo comprobar a mano.

### Criterios de aceptación

Fase 1:

- [ ] Un bloque de prueba de 1 minuto pasa a tiempo extra y no descansa hasta que se pulsa.

- [ ] El total del día coincide con la suma de los tramos.

- [ ] Con el temporizador en marcha y 30 minutos sin tocar el PC, este no se suspende y el tiempo cuenta.

- [ ] Suspender el PC a mano 10 minutos no suma esos 10 minutos.

Fase 2:

- [ ] Un dominio de la lista no carga, tampoco en InPrivate.

- [ ] Una pestaña de ese dominio abierta antes deja de poder usarse.

- [ ] Si se mata la app, el bloqueo se levanta en 10 minutos como máximo, o al final previsto del bloque.

- [ ] Con el temporizador en marcha no se puede editar ninguna lista.

Fase 3:

- [ ] Al abrir un programa de la lista sale el aviso en menos de 2 segundos y 10 segundos después se pide el cierre.

- [ ] Ningún proceso del sistema se ve afectado.

- [ ] Con un documento sin guardar y el cierre forzado apagado, no se pierde nada.

Fase 4:

- [ ] Cambiar de perfil cambia listas y duraciones.

- [ ] En modo estricto, salir exige la espera y la frase, y la salida de emergencia sigue disponible.

- [ ] El CSV exportado suma lo mismo que el panel.

## Decisiones

La versión de Windows es un supuesto sin confirmar; el resto está decidido.

| Cuestión                    | Decisión                              |
|-----------------------------|---------------------------------------|
| Navegador y sistema         | Edge, en Windows 11 (supuesto)        |
| Alcance del bloqueo web     | Webs enteras; por rutas, más adelante |
| Programas bloqueados        | Aviso y cierre normal                 |
| Cuándo se eligen las listas | Solo con el temporizador parado       |
| Tope del tiempo extra       | Sin tope                              |

## Fuentes

- [Smits, Wenzel y de Bruin (2025), Behavioral Sciences 15(7), 861](https://pmc.ncbi.nlm.nih.gov/articles/PMC12292963/)

- [Chrome: declarativeNetRequest](https://developer.chrome.com/docs/extensions/reference/api/declarativeNetRequest)

- [Microsoft Learn: directiva URLBlocklist de Edge](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-policies/urlblocklist)

- [Microsoft Learn: TryStartFocusSession](https://learn.microsoft.com/en-us/uwp/api/windows.ui.shell.focussessionmanager.trystartfocussession?view=winrt-26100)

- [Cold Turkey: precios](https://getcoldturkey.com/pricing/)

- [Claude Code: buenas prácticas](https://code.claude.com/docs/en/best-practices)

- Conocimiento de entrenamiento sobre aplicaciones de escritorio en Windows y extensiones de navegador, para los puntos marcados como inferencia o propuesta.
