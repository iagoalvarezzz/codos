# Plan de la fase 1: temporizador y registro

22 dic 2026 · Decisiones cerradas. Fase 1 construida; faltan las comprobaciones a mano de la sección 7.

Parte de `SPEC.md`. Donde difieran, manda este plan.

## 1. Decisiones

| N.º | Cuestión | Decisión |
|---|---|---|
| D1 | Dónde se construye | Repositorio nuevo en GitHub, con pruebas en una máquina Windows de GitHub Actions |
| D2 | Suspensión del equipo | S3, sin Modern Standby (salida de `powercfg /a`). Windows 11 sigue sin confirmar |
| D3 | Qué es una sesión | Varios bloques con la misma asignatura y objetivo, y un número de horas de estudio opcional |
| D4 | Temporizador olvidado | Aviso cada 30 minutos de tiempo extra y sugerencia de recorte según la actividad de teclado y ratón |
| D5 | Aspecto | Minimalista, con el lenguaje visual de weiki-weiki |

**D1.** PyInstaller no genera ejecutables de Windows desde Linux [1], así que el `.exe` saldrá de GitHub Actions. Las comprobaciones de la sección 7 las haces tú en tu PC.

**D2.** Windows anula la petición de seguir despierto en equipos con Modern Standby y sin enchufar [2]. El tuyo usa S3, así que esa limitación no debería afectarle (inferencia, confianza alta). El criterio de los 30 minutos se mantiene como estaba.

**D3.** Pones, por ejemplo, 4 horas y la app reparte bloques y descansos y calcula a qué hora terminas. Las horas son de estudio neto, sin contar descansos ni pausas. Si retrasas un descanso, ese tiempo se descuenta de lo que falta, el descanso se alarga según la regla y la hora de fin se recalcula. Al llegar al objetivo avisa, pero no corta.

El tiempo se elige con − y + de media en media hora o se escribe: 47, 1:30, 2 h. Con 47 minutos salen un bloque de 25, un descanso de 5 y un bloque de 22.

Con 4 horas y los valores iniciales salen 9 bloques de 25 minutos y uno de 15, con 7 descansos de 5 y 2 de 15: 5 horas y 5 minutos en total.

**D4.** Los avisos cada 30 minutos sustituyen a los de 50 y 90 de la especificación. Guardar solo la última actividad no sirve, porque al volver y mover el ratón esa hora pasa a ser la de la vuelta. La app anota cada ausencia de 30 minutos o más y al cerrar ofrece quitarla con un botón. Nunca descuenta por su cuenta, de modo que estudiar en papel o tocar un instrumento sigue contando.

**D5.** Reglas para cualquier pantalla nueva:

- Dos colores, amarillo `#FFE500` y negro `#0D0D0D`. Fondo negro mientras estudias y amarillo el resto del tiempo. En la fase 2 el negro indicará también que el bloqueo está activo.
- Una cifra grande y un solo botón macizo por pantalla. Los demás botones llevan solo borde.
- Unbounded para cifras, títulos y botones; Inter para el texto. Las dos van dentro del programa con su licencia OFL.
- Sin formularios emergentes. El cierre, el diario y los ajustes son pantallas de la misma ventana, y los ajustes se guardan al tocarlos.
- Se recuerda la última elección de horas y de asignatura, así que repetir la sesión anterior es un clic.

## 2. Contradicciones y huecos que afectan a la fase 1

| En SPEC.md | Problema | Propuesta |
|---|---|---|
| Estudio = bloque + extra − pausas | La pausa es un tramo aparte. Un bloque de 25 con 5 de pausa se guarda como 10 + 5 + 15: restar la pausa daría 20 | Estudio = suma de tramos de bloque y extra |
| «El total del día coincide con la suma de los tramos» | Si el total se calcula sumando tramos, la prueba pasa siempre | Comparar con líneas de tiempo simuladas de resultado conocido, y comprobar que los tramos no se solapan |
| Puedes recortar el total | Ninguna tabla guarda el recorte | Pasar ese tiempo a un tramo `descartado` que recuerda su tipo original. No se borra nada y se puede deshacer |
| Nota rápida de distracciones | Falta la tabla | Tabla `nota` |
| Asignatura como campo de `sesion` | Una errata crea otra asignatura y renombrar exige tocar todo el historial | Tabla `asignatura` |
| Registro por día | No dice qué pasa con una sesión que cruza la medianoche | Repartir el tiempo entre los dos días; la hora de cambio es configurable |
| «Si la app falla, los bloqueos caducan» | No dice qué pasa con el tramo abierto | Guardar una señal cada 15 segundos y, al reabrir, cerrar el tramo en la última |
| Tras suspender el PC | El tramo se cierra, pero no se indica el estado al volver | Volver en pausa y reanudar con un clic. Si estabas en descanso, el descanso sigue corriendo |
| Descansar antes de cumplir el bloque | El diagrama no lo permite | Mantenerlo así: para parar antes, pausar o salir |

## 3. Estructura del proyecto

```text
temporizador-concentracion/
├── SPEC.md
├── PLAN_FASE1.md
├── CLAUDE.md               reglas del proyecto y orden de pruebas
├── pyproject.toml
├── docs/
├── src/concentracion/
│   ├── __main__.py         arranque e instancia única
│   ├── control.py          une motor y datos
│   ├── ajustes.py          duraciones configurables
│   ├── dominio/            Python puro: ni Qt, ni Windows, ni SQLite
│   │   ├── reloj.py        reloj real y reloj simulado
│   │   ├── motor.py        estados y transiciones
│   │   ├── plan.py         reparto de horas en bloques y descansos
│   │   ├── tramos.py       tramos, totales y recorte
│   │   ├── inactividad.py  ausencias de teclado y ratón
│   │   └── informes.py     totales por día y asignatura
│   ├── datos/              SQLite y migraciones numeradas
│   ├── sistema/            suspensión, atajos y arranque con Windows
│   └── ui/                 ventana, bandeja, mini contador, nota rápida
├── empaquetado/            ejecutable de Windows
└── tests/
```

El motor no consulta la hora ni guarda nada: recibe el instante y la acción, y devuelve el estado y los tramos cerrados. Así una prueba recorre 5 horas simuladas sin esperar. Las fases 2 y 3 se conectarán a sus cambios de estado sin modificarlo.

Versiones: Python 3.13, PySide6 6.12 (admite de 3.10 a 3.15 [3]) y PyInstaller 6.22. Para pruebas, pytest, pytest-qt e hypothesis.

## 4. Reglas del motor

| Estado | Acción | Pasa a |
|---|---|---|
| Preparado | Empezar | Bloque |
| Bloque | Se cumple el tiempo | Tiempo extra, con aviso |
| Tiempo extra | Descansar | Descanso |
| Descanso | Se cumple el tiempo | Entre bloques, con aviso |
| Descanso | Terminar antes | Entre bloques |
| Entre bloques | Siguiente bloque | Bloque |
| Bloque, extra o descanso | Pausar | Pausa; al reanudar vuelve al estado anterior |
| Bloque o extra | El PC se suspende | Pausa, desde el instante de la suspensión |
| Cualquiera con sesión abierta | Salir | Cierre: resultado, total y recorte |

- **Descanso:** el mayor entre el base (5 o 15 minutos) y una quinta parte del estudio desde el último descanso, con tope de 20. Con 25 minutos salen 5; con 50, 10; con 120, 20.
- **Último bloque:** si después de un bloque quedasen menos de 15 minutos para el objetivo, se suman a ese bloque.
- **Aviso de 30 minutos:** cuenta tiempo extra, sin las pausas.
- **Descanso largo:** toca tras cuatro bloques cumplidos. Un bloque con mucho tiempo extra cuenta como uno. La cuenta vuelve a cero tras el descanso largo, al cambiar de día y si entre dos sesiones pasa al menos lo que dura el descanso largo.
- **Medida del tiempo:** la duración sale de un reloj monótono, para que un cambio de hora no la altere. Los relojes de Windows de este tipo pueden incluir el tiempo suspendido, como `GetTickCount64` [4], así que la suspensión se detecta aparte: por el aviso del sistema [5] y, si no llega, por un salto de más de 30 segundos entre dos actualizaciones.

## 5. Datos

| Tabla | Campos |
|---|---|
| asignatura | id, nombre único, archivada |
| sesion | id, asignatura, objetivo, horas previstas, resultado, inicio, fin |
| tramo | id, sesión, bloque, tipo, tipo original, inicio, fin |
| nota | id, sesión, hora, texto, vista |
| ajuste | clave, valor |

Las horas se guardan en UTC y el día se calcula con la zona horaria del equipo. El archivo va en `%LOCALAPPDATA%`, fuera de las carpetas que OneDrive suele sincronizar. Las ausencias no se guardan: solo sirven para la pregunta del cierre, y lo que se quite queda como tramo `descartado`. `perfil` e `intento_bloqueado` se crearán en sus fases, mediante migraciones.

## 6. Pasos

Cada paso termina con las pruebas en verde y su salida a la vista.

1. **Reloj, motor y reparto de horas. Hecho.** 52 pruebas en verde, entre ellas 400 secuencias aleatorias de acciones en las que el total se compara con una cuenta independiente. Pasan en Linux y en Windows.
2. **Datos. Hecho.** Pruebas: medianoche, cambio de hora del 28 de marzo de 2027, cierre brusco a mitad de bloque, recorte que abarca varios tramos.
3. **Ventana usable. Hecho.** Asignatura, objetivo, horas previstas con hora de fin, botones, sonido, cierre con recorte y totales de hoy y de cada semana. Desde aquí ya puedes estudiar con ella. Rediseñada después según D5.
4. **Integración con Windows. Hecho.** Bandeja, mini contador, atajos, nota rápida, suspensión y registro de ausencias. Las llamadas a Windows se prueban en la máquina de GitHub, salvo la suspensión real, que allí no se puede provocar.
5. **Ejecutable. Hecho.** GitHub Actions genera la carpeta de PyInstaller en cada subida y comprueba que arranca y que una segunda apertura no abre otra ventana. El arranque con Windows es opcional y se activa en Ajustes.

Comportamiento decidido al construir el paso 4:

- **Cerrar la ventana** con una sesión en marcha la deja contando en la bandeja. Sin sesión, sale del programa.
- **El mini contador** aparece solo cuando la ventana está minimizada u oculta y, desde la 0.4.2, también cuando otro programa tapa el tiempo. Se arrastra, recuerda su sitio y se quita desde el menú del botón derecho. Desde la 0.4.1, el signo − lo reduce a un punto y la aplicación lo recuerda.
- **Impedir la suspensión** se aplica en bloque, descanso y tiempo extra. A las 2 horas de tiempo extra se deja de impedir, porque parece un olvido; si el PC se suspende, la sesión se pausa.
- **Las notas** salen en el descanso y en el cierre, y siguen pendientes hasta marcarlas como hechas, aunque cambies de sesión.

**Los atajos de teclado se quitaron después de la fase 3** porque añadían complejidad sin usarse. Así funcionaban: iniciales y configurables, Ctrl+Alt+P (pausar), Ctrl+Alt+D (descansar) y Ctrl+Alt+N (nota). En el teclado español Ctrl+Alt equivale a AltGr, por eso se evitan combinaciones como Ctrl+Alt+E, que escribe «€». Si otro programa ya usa un atajo, el registro suele fallar [6]; la app lo avisa al abrirse y en Ajustes. Tampoco deja elegir combinaciones que escriban un carácter en tu teclado.

## 7. Qué comprobarás a mano

- [ ] La ventana se ve bien con la escala de pantalla que usas (100 %, 125 % o 150 %) y el contador se lee desde la silla.
- [ ] 30 minutos sin tocar el PC: no se suspende y el tiempo cuenta. Si es un portátil, también con batería.
- [ ] Dejarlo en marcha 35 minutos, volver y cerrar: sugiere recortar justo ese rato.
- [ ] Suspender 10 minutos desde el menú Inicio (y cerrando la tapa, si es un portátil): no suman.
- [ ] Matar la app desde el Administrador de tareas a mitad de bloque: al reabrir faltan 15 segundos como máximo.
- [ ] Al guardar una nota desde el menú del icono, vuelves a Edge.
- [ ] Con la ventana cerrada, el mini contador se ve encima de otros programas y el icono está junto al reloj.
- [ ] El ejecutable arranca en una cuenta de Windows sin Python.

## 8. Asuntos para fases posteriores

Los tres primeros están resueltos en `PLAN_FASE2.md`, el de la fase 3 en `PLAN_FASE3.md` y el de la fase 4 en `PLAN_FASE4.md`.

- **Antes de la fase 2, caducidad.** La tabla de límites dice que, si se mata la app durante un bloque, el bloqueo dura hasta el final previsto. En un bloque de 50 minutos pueden ser 49. El criterio de aceptación dice «10 minutos como máximo, o al final previsto», que se lee de otra forma. Conviene separarlo en dos criterios.
- **Antes de la fase 2, pausa.** No está escrito si el bloqueo sigue durante la pausa. Si se levanta sin límite, un clic basta para saltárselo.
- **Antes de la fase 2, extensión.** Sin publicarla en la tienda, se instala con el modo de desarrollador y se quita con un enlace en la misma página [7]. Falta en la tabla de límites.
- **Fase 3.** Una app sin permisos de administrador no puede cerrar programas abiertos como administrador (inferencia, confianza alta).
- **Fase 4.** «Salida de emergencia» no está definida. Si sale al instante, el modo estricto no tiene efecto; si tiene coste, hay que decidir cuál.
- **Evidencia.** El descanso proporcional es la regla de Flowtime. El estudio que cita la especificación también encontró que con Flowtime la motivación bajó más rápido que con descansos libres, sin diferencias globales entre grupos [8]. No obliga a cambiar el diseño, pero la duración debe ser una sugerencia: por eso el descanso se puede terminar antes.

## Fuentes

1. PyInstaller no es un compilador cruzado: [repositorio oficial](https://github.com/pyinstaller/pyinstaller)
2. Microsoft Learn: [PowerSetRequest](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-powersetrequest)
3. PyPI: [PySide6](https://pypi.org/project/PySide6)
4. Microsoft Learn: [Windows Time](https://learn.microsoft.com/en-us/windows/win32/sysinfo/windows-time)
5. Microsoft Learn: [Desktop Activity Moderator](https://learn.microsoft.com/en-us/windows/compatibility/desktop-activity-moderator)
6. Microsoft Learn: [RegisterHotKey](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey)
7. Microsoft Learn: [instalar una extensión local en Edge](https://learn.microsoft.com/en-us/microsoft-edge/extensions-chromium/getting-started/extension-sideloading)
8. Smits, Wenzel y de Bruin (2025), consultado a través de PubMed: [DOI 10.3390/bs15070861](https://doi.org/10.3390/bs15070861)

Sin fuente consultada, por conocimiento de entrenamiento: equivalencia de Ctrl+Alt y AltGr, límite de permisos de administrador, comportamiento de OneDrive y elección de herramientas de prueba.
