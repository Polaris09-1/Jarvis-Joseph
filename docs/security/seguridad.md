# Seguridad

## Modelo

El modelo de lenguaje es **no confiable**: puede equivocarse o ser manipulado por el contenido de
un archivo. Por eso no ejecuta nada. Pide una herramienta, y `SecurityEngine` decide con reglas
deterministas que no dependen de lo que el modelo diga. El prompt no es un mecanismo de seguridad.

## Niveles de riesgo

| Nivel | Significado | Qué ocurre |
|---|---|---|
| R0 | Informativo: listados, metadatos | Se ejecuta y se audita |
| R1 | Bajo: leer contenido no sensible | Se ejecuta y se audita |
| R2 | Moderado: cambios recuperables | Confirmación por teclado (`s`) |
| R3 | Alto: zonas sensibles, carpetas enteras | Confirmación reforzada (escribir `confirmo`) |
| R4 | Prohibido | Se deniega siempre. Ni siquiera se pregunta |

Reglas:

- El riesgo es el máximo entre el de la herramienta y el que impone la ruta. Ninguna regla lo baja.
- Toda operación que modifica algo es R2 como mínimo, declare lo que declare la herramienta.
- `auto_allow_max_risk` puede bajarse a `R0` (confirmar también las lecturas), nunca subirse por
  encima de `R1`.

## Alcance y rutas

El alcance es `security.root` (por defecto, tu directorio personal). Dentro de él:

| Tipo | Ejemplos | Riesgo |
|---|---|---|
| Nombres protegidos, en cualquier nivel y sin distinguir mayúsculas | `.ssh`, `.gnupg`, `.aws`, `.azure`, `.kube`, `.git`, `.cache`, `.venv`, `node_modules`, `.env`, `.env.*`, `id_rsa`, `id_ed25519`, nombres que contienen `credentials` o `secret`, `*.pem`, `*.key`, `*.p12`, `*.pfx` | R4 |
| Rutas protegidas | `.password-store`, `.pki`, `.netrc`, `.git-credentials`, `.config/gh`, `.local/share/keyrings`, perfiles de Firefox, Chromium, Chrome y Brave | R4 |
| Datos de Friday | auditoría, memoria, papelera | R4 |
| Zonas sensibles | `.config`, `.local`, `.bashrc`, `.profile`, `.zshrc` | R3 como mínimo, también para leer |
| Carpetas que contienen algo de lo anterior | mover o retirar `.config`, `.local` o la raíz | R4 |

Las cuatro primeras filas de nombres reproducen las protecciones de la versión original
(`tools/files.py`). Todas las listas se pueden cambiar en `[security]`.

## Autorizaciones

Una autorización es de **un solo uso** y está ligada a:

- usuario, sesión y agente que la pidió;
- la huella de la operación: herramienta, efecto, argumentos y recursos;
- el estado de los recursos al aprobar (inodo, tamaño, fecha, tipo, número de enlaces).

Deja de valer si caduca (`grant_ttl_s`), se revoca, se usa, cambia cualquier argumento, cambia el
recurso o sube el riesgo. Justo antes de ejecutar se vuelve a evaluar la política y a leer el
estado. Las autorizaciones viven en memoria.

Solo un `True` explícito del canal de confirmación cuenta como aprobación; cualquier otra cosa
(error, respuesta vacía, falta de teclado) es un rechazo.

### Lotes

Cuando en un mismo turno hay dos o más operaciones que requieren confirmación, se presentan juntas
en un **manifiesto cerrado**:

- cada operación se evalúa por separado; las prohibidas aparecen pero no se pueden aprobar;
- se responde `todo`, `nada` o los números elegidos; una respuesta dudosa no aprueba nada;
- por cada elemento aprobado se emite una autorización individual;
- tras responder, el manifiesto no admite cambios ni elementos nuevos;
- cada operación se revalida por separado al ejecutarse: si un archivo cambió, solo esa falla.

## Subagentes

Un subagente recibe una identidad derivada (`Principal.derive`) que solo puede **reducir**:
herramientas (intersección), techo de riesgo (el menor) y alcance (contenido en el del padre).
Tiene su propio identificador, así que las autorizaciones del agente principal no le sirven, y
las suyas se revocan al terminar la subtarea. Por defecto solo lee y no puede pedir confirmación.

## Sistema de archivos

Todas las operaciones recorren la ruta componente a componente con descriptores de directorio y
`O_NOFOLLOW`, y actúan sobre el descriptor abierto (`tools/filesystem/safe_fs.py`).

| Amenaza | Mitigación |
|---|---|
| `..`, rutas absolutas ajenas, bytes nulos | Se rechazan antes de tocar el disco |
| Enlace simbólico en cualquier componente | La apertura falla; nunca se sigue |
| Sustituir un directorio por un enlace entre comprobar y usar (TOCTOU) | No hay segunda resolución de la ruta: se opera sobre el descriptor |
| Enlace duro a un archivo protegido | Se rechazan archivos con más de un enlace |
| Punto de montaje dentro del alcance | Se compara `st_dev` con el de la raíz |
| FIFO, dispositivos | Solo archivos regulares; apertura no bloqueante |
| Archivo que crece mientras se lee | El límite se aplica a lo leído, no al tamaño declarado |
| Sobrescritura accidental | Crear usa `O_EXCL`; mover usa `renameat2(RENAME_NOREPLACE)` |
| Escritura a medias | Temporal + `fsync` + `rename` |
| Archivo modificado entre aprobar y escribir | Estado ligado a la autorización, comprobado dos veces |
| Pérdida de datos al borrar o modificar | Papelera; la versión anterior se conserva |

## Contenido no confiable

Lo que devuelve una herramienta puede contener texto escrito para manipular al modelo. Antes de
enseñárselo (`ai/untrusted.py`):

- Los tokens especiales de plantillas de chat (`<|im_start|>`, `<|im_end|>`, `<tool_call>`,
  `[INST]`…) se sustituyen por una forma inofensiva (`[token:im_start]`), para que un archivo no
  pueda fingir un cambio de turno o un mensaje del sistema.
- El resultado va entre dos marcas con un identificador aleatorio distinto cada vez, que el
  contenido no puede adivinar para cerrar el bloque por su cuenta.
- Lo mismo se aplica a los recuerdos que entran en el prompt y a lo que un subagente pasa al
  siguiente.

Esto **reduce** la probabilidad de engañar al modelo; no la elimina. La garantía sigue siendo el
motor de seguridad, que decide con independencia de lo que el modelo crea.

## Auditoría

`audit/audit.jsonl`: una línea JSON por evento, cada una con el hash de la anterior.
`/auditoria` verifica la cadena. Se registran decisiones, peticiones de confirmación y su
respuesta, ejecuciones, fallos, rechazos, lotes y revocaciones, con usuario, sesión y agente.
Los textos largos (el contenido de un archivo) se sustituyen por su huella.

Si no se puede escribir en la auditoría antes de ejecutar, la operación no se ejecuta.

## Amenazas

| Amenaza | Estado |
|---|---|
| Instrucciones maliciosas dentro de un archivo (prompt injection) | **Contenida**: el contenido se sanea y delimita antes de llegar al modelo y, si aun así lo engaña, R4 se deniega y R2/R3 necesitan tu confirmación viendo la operación real |
| Archivo con tokens de plantilla de chat que fingen un mensaje del sistema | **Mitigada**: se neutralizan antes de enviarlos al modelo |
| Petición de herramienta inexistente o con argumentos inventados | **Mitigada**: lista permitida y validación estricta |
| Inyección de comandos | **No aplica**: no hay shell ni se lanzan procesos con datos del modelo |
| Salir del directorio personal | **Mitigada**: ver tabla anterior |
| Escalada mediante subagentes | **Mitigada**: permisos atenuados y autorizaciones no heredables |
| Reutilizar una aprobación para otra cosa | **Mitigada**: un solo uso, ligada a huella y estado |
| Bucles y consumo sin fin | **Mitigada**: límites de rondas, pasos, tiempo y tamaño |
| Manipulación de la memoria por el modelo | **No aplica hoy**: el modelo no tiene herramientas de memoria |
| Exfiltración por red | **No aplica hoy**: no hay herramientas de red |
| Fatiga de confirmación (aprobar sin leer) | **Parcial**: la confirmación muestra la operación exacta y R3 exige una palabra; depende de ti |
| Otro programa con tu usuario | **Fuera de alcance**: puede leer tus archivos, reescribir la auditoría o modificar el código de Friday |
| Otro proceso que cambie el contenido de un archivo a la vez | **Parcial**: no puede redirigir la operación fuera del alcance; sí puede hacerla fallar o cambiar lo que se lee |
| Contenido sensible en un archivo con nombre inocente | **Fuera de alcance**: la protección es por ruta y nombre, no por contenido |
| El modelo miente sobre lo que hizo | **Parcial**: la interfaz muestra cada herramienta usada y sus errores; la auditoría es la fuente fiable |
| Suplantación por voz, acceso a cámara | **No aplica**: no hay voz ni visión |

## Qué no es esto

No es un sandbox del sistema operativo. Friday corre con tu usuario; las garantías descritas son
sobre lo que **Friday** hace a petición del modelo, no sobre lo que otro software pueda hacer.
