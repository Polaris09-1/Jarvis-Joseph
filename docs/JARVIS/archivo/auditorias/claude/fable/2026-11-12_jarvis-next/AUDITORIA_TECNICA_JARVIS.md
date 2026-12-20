# AUDITORÍA TÉCNICA DE JARVIS

**Estado: NO REALIZADA — BLOQUEADA POR FALTA DE ACCESO AL REPOSITORIO**
**Fecha:** 12 de noviembre de 2026

## 1. Qué ha pasado

No he podido leer `Polaris09-1/Jarvis-Joseph`. Intenté cuatro vías y todas fueron rechazadas:

| Intento | Resultado |
|---|---|
| Adjuntar el repositorio a la sesión (dos veces) | "you don't have access to polaris09-1/jarvis-joseph" |
| `git ls-remote` por HTTPS | Sin credenciales para ese repositorio |
| API REST de GitHub | "GitHub access to this repository is not enabled for this session" |
| Listar repositorios accesibles | Solo aparecen `Polaris09-1/niri-kde` y `Polaris09-1/Polaris09-1`, ambos públicos |

La integración de GitHub de esta sesión solo cubre tus repositorios públicos.

**Este documento no contiene ningún hallazgo sobre el código, porque no he visto el código.** No he leído `CONTEXTO_JARVIS.md`, `JARVIS.md`, `jarvis.py`, `tools/files.py`, `tools/router.py`, las pruebas, `integracion/` ni las dos investigaciones. No he ejecutado las 65 pruebas. Cualquier afirmación sobre el estado del proyecto en los otros documentos procede únicamente de tu descripción en el encargo y está marcada como tal.

## 2. Cómo desbloquearlo

1. Abre https://claude.ai/connect-github y reconecta tu cuenta de GitHub.
2. En esa misma página, instala la app de GitHub de Claude sobre el repositorio `Jarvis-Joseph` (o da acceso a todos los repositorios de la cuenta).
3. Avísame. Intentaré adjuntarlo a esta misma sesión; si no lo permite, habrá que abrir una sesión nueva con el repositorio seleccionado.

## 3. Qué haré en cuanto tenga acceso

Todo en modo solo lectura, sobre un clon en un directorio temporal, sin tocar `~/jarvis` ni el repositorio remoto.

### 3.1 Núcleo (`jarvis.py`)

- Seguir el ciclo de conversación de principio a fin: entrada, construcción del prompt, llamada a Ollama, streaming, salida.
- Comprobar si fija `num_ctx`. Ollama usa 4k por defecto en este hardware (verificado en su documentación), así que si no lo fija puede estar truncando el contexto en silencio.
- Gestión del historial: crecimiento, recorte, qué pasa al llegar al límite.
- Persistencia JSON: formato, escritura atómica o no, qué ocurre si el proceso muere a mitad de escritura, si dos instancias pueden pisarse.
- Errores: Ollama caído, modelo ausente, tiempo agotado, respuesta malformada, interrupción con Ctrl+C a mitad de streaming.
- Comandos disponibles y cómo se distinguen del texto normal.
- Separación de responsabilidades y qué se puede extraer a módulos sin reescribir.

### 3.2 Herramientas (`tools/router.py`, `tools/files.py`)

- Cómo llega una petición del modelo al router: ¿formato nativo de tool calling o texto analizado?
- Lista permitida: dónde se define y si hay algún camino que la evite.
- Validación de argumentos: tipos, campos de más, valores límite.
- Control de rutas, con casos concretos que comprobaré leyendo el código y, si procede, con pruebas aisladas en un directorio temporal:
  - `..`, rutas absolutas, `~`, barras repetidas, bytes nulos, Unicode normalizado y sin normalizar.
  - Enlace simbólico en un componente **intermedio** de la ruta, no solo en el último.
  - Carrera entre la comprobación y la apertura (sustituir un fichero por un enlace después de validarlo).
  - Enlaces duros: cómo se detectan y si la detección tiene carrera.
  - Ficheros especiales: FIFO, dispositivos, `/proc/self/...`.
  - Límite de tamaño: si se comprueba antes de leer o leyendo.
- Directorios excluidos: si la exclusión se aplica sobre la ruta resuelta.
- Si el resultado de una herramienta vuelve al modelo marcado como dato o mezclado con instrucciones.

### 3.3 Pruebas

- Clasificar las 65 por lo que protegen (funcional, seguridad, regresión).
- Ejecutarlas en un entorno aislado, sin instalar nada en el sistema, y confirmar el resultado.
- Identificar huecos: carreras, fuzzing, inyección, concurrencia, errores de Ollama.
- Proponer cuáles se portan a JARVIS-NEXT tal cual.

### 3.4 Integración (`integracion/`)

- Cómo se comunica hoy la interfaz con Python (proceso hijo, socket, ficheros, D-Bus).
- Qué lógica vive en QML o en scripts que debería vivir en el núcleo.
- Qué se puede reutilizar como base del módulo Quickshell de JARVIS-NEXT. Tu repositorio público `niri-kde` muestra el patrón de "un módulo, una instancia"; comprobaré si `integracion/` lo sigue.

### 3.5 Investigaciones

- Leer completas las dos y contrastar cada afirmación con lo que verifiqué en `INVESTIGACION_TECNOLOGIAS_JARVIS.md`, señalando coincidencias, datos desactualizados y discrepancias.

## 4. Qué se actualizará después

- Este documento, con hallazgos reales: fortalezas, debilidades, problemas, riesgos y análisis de pruebas.
- `ARQUITECTURA_JARVIS_NEXT.md`: las secciones marcadas **[PENDIENTE DE AUDITORÍA]**.
- `ROADMAP_JARVIS_NEXT.md`: estimaciones de las fases 1, 2 y 5, que dependen de cuánto código se reaprovecha.
- `DECISIONES_TECNICAS_JARVIS.md`: las dudas 1 a 4 y cualquier decisión que el código real contradiga.
