# Jarvis en el escritorio

Píldora de Jarvis en la barra, terminal flotante que se esconde sin cerrar lo que corre, y regla de niri.
**Todo vive en este repositorio** (carpeta `integracion/`), esté donde esté clonado. El repo público `niri-kde` solo tiene dos ganchos genéricos
y vacíos que no nombran a Jarvis; si quitas los enlaces (o borras este repositorio), el escritorio funciona igual.

## Archivos

| Archivo | Qué es |
|---|---|
| `integracion/quickshell/PildoraJarvis.qml` | La píldora (red de nodos, estados, clic, IPC) |
| `integracion/bin/jarvis-abrir` | Abre/enfoca la terminal; con `alternar` (el clic) la oculta si ya está delante |
| `integracion/bin/jarvis-ocultar` | **El comando para esconderla** sin parar lo que corre |
| `integracion/bin/jarvis-estado` | Cambia el estado de la píldora desde la terminal o tu código |
| `integracion/bin/jarvis-marcador` | Lo que corre ahora en la terminal (marcador hasta que pongas tu programa) |
| `integracion/jarvis.conf` | **Qué programa se lanza** (`JARVIS_COMANDO`) y en qué carpeta |
| `integracion/tmux/tmux.conf` | tmux propio de Jarvis (socket `jarvis`, sin barra: parece una terminal normal) |
| `integracion/niri/jarvis.kdl` | Regla de ventana (flotante 860 × 540 arriba a la derecha) y el `spawn-at-startup` que lanza JARVIS al iniciar sesión |
| `integracion/bin/jarvis-lanzar` | Ejecuta JARVIS (`python -m jarvis`) con el `.venv` de este repositorio |
| `integracion/instalar.sh` | Crea los enlaces, los quita o muestra su estado; con `--simular` no cambia nada |

### Cómo se engancha (enlaces, nada copiado)

- `~/.config/jarvis/integracion` → la carpeta `integracion/` de este repositorio. Es la ruta
  estable que usan la píldora y la regla de niri, para no depender de dónde esté clonado.
- `~/.local/share/hola/extras/PildoraJarvis.qml` → `integracion/quickshell/PildoraJarvis.qml`.
  La barra (`hola`) carga **cualquier** `.qml` de esa carpeta al inicio de la isla derecha y le da
  `tema` (colores de matugen), `s` (la barra) y `principal` (true solo en el monitor principal).
- `~/.config/niri/extras.kdl` → `integracion/niri/jarvis.kdl`. `config.kdl` tiene `include optional=true "extras.kdl"`.
- `~/.config/sincronizar-excluir.txt` (contiene `jarvis`): `sincronizar.sh` quita de la copia lo que coincida y
  `revisar-privacidad.sh` **falla** si algo con ese texto se cuela en el repo público (nombre o contenido).

## La píldora

Red de 7 nodos y 10 conexiones dibujada en un `Canvas` de 36 × 22, con el texto "Jarvis" (al pasar el cursor:
"Jarvis · pensando"…). Colores de matugen (`tema.primary`), rojo en error. Estados:

| Estado | Aspecto | Fotogramas |
|---|---|---|
| `reposo` | respira despacio; a los 30 s se queda quieta | 4/s, luego 0 |
| `escuchando` | una onda recorre los nodos de izquierda a derecha | ~15/s |
| `pensando` | señales que viajan por las conexiones | ~15/s |
| `respondiendo` | ondas que salen del nodo central | ~15/s |
| `error` | rojo, parpadea | 4/s |

Medido: en `pensando`, la barra +2 % de un núcleo y niri +1 %; en reposo largo, nada.

**Tras editar `PildoraJarvis.qml` hay que reiniciar la barra** (no vigila esta carpeta):

```bash
pkill -f -- '-c hola$'; niri msg action spawn -- qs -c hola
```

(Ejecútalo tal cual en una terminal; dentro de un script, mejor matar por PID.)

## Cambiar de estado desde tu código

Recomendado: **IPC de Quickshell** (es lo que usa todo el escritorio, sin archivos intermedios):

```bash
qs -c hola ipc call jarvis estado pensando     # reposo | escuchando | pensando | respondiendo | error
qs -c hola ipc call jarvis info                # estado actual
qs -c hola ipc call jarvis abrir               # muestra la terminal
qs -c hola ipc call jarvis ocultar             # la esconde
```

JARVIS ya lo hace solo: al conversar escribe `pensando`, `respondiendo`, `reposo` o `error` en
`$XDG_RUNTIME_DIR/jarvis/estado` (ver más abajo). Para cambiarlo a mano, el atajo `jarvis-estado pensando` (dentro de la terminal de Jarvis ya está en el `PATH`).

Desde Python:

```python
import subprocess

def estado(e: str) -> None:
    # No bloquea a Jarvis si la barra no está: sin barra simplemente no pasa nada
    subprocess.run(["qs", "-c", "hola", "ipc", "call", "jarvis", "estado", e],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
```

Alternativa sin `qs`: escribir el nombre del estado en `$XDG_RUNTIME_DIR/jarvis/estado`; la píldora lo vigila.
El estado se guarda ahí, así que sobrevive a una recarga de la barra.

## Abrir y ocultar la terminal

- **Clic en la píldora** → `jarvis-abrir alternar`:
  - no hay ventana → abre Alacritty (app-id `jarvis`, título "Jarvis") conectado a la sesión de tmux `jarvis`;
    si la sesión no existe, la crea con `JARVIS_COMANDO`;
  - hay ventana pero detrás → la enfoca (aunque esté en otro workspace);
  - está delante → la oculta.
- **`jarvis-ocultar`** (dentro de la terminal, desde tu programa o desde cualquier sitio) desconecta la ventana de
  la sesión: la ventana se cierra y **el programa sigue corriendo** en tmux. El siguiente clic lo vuelve a mostrar
  en el mismo punto. Probado: misma shell (mismo PID) antes y después de ocultar.
- La sesión termina cuando termina el programa (o `tmux -L jarvis kill-session -t jarvis`).
- Variables dentro: `JARVIS=1` y `PATH` con `integracion/bin`, para que tu programa llame a `jarvis-ocultar` y
  `jarvis-estado` por su nombre.

niri no puede minimizar ventanas: por eso se usa tmux para que "ocultar" no mate nada.

## Lanzar tu programa

Edita `integracion/jarvis.conf`:

```bash
JARVIS_COMANDO="$BIN/jarvis-lanzar"
JARVIS_CARPETA="$HOME"
```

Vale para la **próxima** sesión: si ya hay una, ciérrala antes (sal del programa o
`tmux -L jarvis kill-session -t jarvis`).

**Ojo:** `integracion/niri/jarvis.kdl` sigue lanzando JARVIS al iniciar sesión en su propia ventana (como antes,
título "JARVIS", fuera de tmux y sin la regla flotante). Cuando la terminal de la píldora lo lleve, quita esa línea
`spawn-at-startup` para no tener dos Jarvis. Si quieres que arranque escondido con la sesión, se puede cambiar por:

```kdl
spawn-at-startup "sh" "-c" "exec tmux -L jarvis -f \"$HOME/.config/jarvis/integracion/tmux/tmux.conf\" new-session -d -s jarvis \"$HOME/.config/jarvis/integracion/bin/jarvis-lanzar\""
```

(sin probar aún).

## Instalar

```bash
integracion/instalar.sh --simular    # muestra lo que haría, sin cambiar nada
```

```bash
integracion/instalar.sh              # crea los enlaces que falten
```

```bash
integracion/instalar.sh estado       # qué está instalado, sin instalar o es ajeno
```

El instalador es idempotente y no sobrescribe nada que no sea suyo: si un destino ya existe
(por ejemplo, un enlace al proyecto original en `~/jarvis`), lo deja como está, avisa y termina
con código 3. Con `--forzar` lo aparta como copia de seguridad (`*.copia-jarvis-<fecha>`) antes de
enlazar. Lo que instala queda anotado en `~/.local/state/jarvis/instalacion.tsv`.

> Estado de verificación: la sintaxis de los scripts y el instalador (contra directorios
> temporales) están probados. La píldora, la regla de niri y la terminal de tmux **no se han
> ejecutado** tras reorganizar las rutas; conviene probarlas con `--simular` primero.

## Quitarlo todo

```bash
integracion/instalar.sh quitar     # luego reinicia la barra
```

Solo quita los enlaces que él mismo creó y que siguen apuntando donde los dejó, y restaura las
copias de seguridad que hizo. El escritorio queda igual que sin Jarvis: sin píldora, sin regla,
sin errores. La línea `jarvis` de `~/.config/sincronizar-excluir.txt` se conserva a propósito.
