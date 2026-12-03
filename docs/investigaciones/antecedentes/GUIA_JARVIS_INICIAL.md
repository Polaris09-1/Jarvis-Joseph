# JARVIS — Guía de instalación completa

Asistente personal tipo Jarvis en la terminal de Arch Linux, 100 % local: cerebro con **Ollama**, oído con **Whisper**, arranque automático en **niri**.

**Equipo de referencia:** ASUS TUF A15 · Ryzen 7 7735HS · RTX 4050 (6 GB VRAM) · Arch Linux · niri · Alacritty · Python 3.14

---

## Índice

1. [Instalar Ollama con soporte de GPU](#1-instalar-ollama-con-soporte-de-gpu)
2. [Descargar el modelo](#2-descargar-el-modelo)
3. [Crear el proyecto y el entorno virtual](#3-crear-el-proyecto-y-el-entorno-virtual)
4. [El cerebro: `jarvis.py`](#4-el-cerebro-jarvispy)
5. [Probar el modo texto](#5-probar-el-modo-texto)
6. [El oído: `jarvis_voz.py`](#6-el-oído-jarvis_vozpy)
7. [Arranque automático con niri](#7-arranque-automático-con-niri)
8. [Personalizar](#8-personalizar)
9. [Solución de problemas](#9-solución-de-problemas)
10. [Próximos pasos](#10-próximos-pasos)

---

## 1. Instalar Ollama con soporte de GPU

Actualiza el sistema primero (evita errores 404 de mirrors desactualizados):

```bash
sudo pacman -Syu
```

Instala Ollama **con CUDA**. El paquete `ollama` a secas solo usa la CPU:

```bash
sudo pacman -S ollama-cuda
```

Activa el servicio para que arranque solo en cada encendido:

```bash
sudo systemctl enable --now ollama
```

> Si en algún momento ves muchos errores 404 al instalar paquetes, refresca los mirrors con `reflector`.

---

## 2. Descargar el modelo

```bash
ollama pull qwen3.5:4b
ollama list
```

`ollama list` debe mostrar `qwen3.5:4b`.

### ¿Por qué este modelo?

| Modelo | Peso | Ventajas | Desventajas |
|---|---|---|---|
| **qwen3.5:4b** (recomendado) | 3.3 GB | Cabe entero en la GPU, soporta *tool calling* e imágenes, deja VRAM libre | Algo menos profundo que un 7B |
| qwen2.5:7b | 4.7 GB | Buena conversación | Va justo en 6 GB, se pelea por VRAM |
| llama3.2:3b | ~2 GB | El más rápido | Respuestas más simples |

- El número antes de la **b** son los miles de millones de parámetros: más parámetros = más peso.
- Evita modelos de 8B a 14B: en 6 GB de VRAM se pasan a la CPU y responden lento.
- Para borrar un modelo que no uses: `ollama rm <nombre>`.

**Verificar que usa la GPU:** con Jarvis abierto y después de una respuesta, corre en otra terminal:

```bash
ollama ps
```

La columna PROCESSOR debe decir **100% GPU**.

---

## 3. Crear el proyecto y el entorno virtual

Arch bloquea `pip install` global (error `externally-managed-environment`) porque el Python del sistema lo maneja pacman. La solución es un **entorno virtual (venv)**: una carpeta aislada con su propio Python y sus librerías, solo para este proyecto.

```bash
mkdir -p ~/jarvis
cd ~/jarvis
python -m venv .venv
.venv/bin/pip install ollama rich
```

Siempre usa `.venv/bin/pip` y `.venv/bin/python` para trabajar dentro de la "burbuja". Otra forma es activarla:

```bash
source .venv/bin/activate   # ahora "pip" y "python" son los del venv
deactivate                  # para salir
```

> Si pip avisa de una versión nueva, es opcional: `~/jarvis/.venv/bin/python -m pip install --upgrade pip`

---

## 4. El cerebro: `jarvis.py`

Pega este bloque completo en la terminal (desde `cat` hasta el `EOF` final) y presiona **Enter**. Crea el archivo directamente:

```bash
cat > ~/jarvis/jarvis.py << 'EOF'
#!/usr/bin/env python3
"""
JARVIS — Fase 1: cerebro con personalidad + memoria
Requiere: Ollama corriendo y el modelo descargado (ollama pull qwen3.5:4b)
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import ollama
from rich.console import Console
from rich.panel import Panel

# ───────────── Configuración ─────────────
MODELO = "qwen3.5:4b"
NOMBRE_IA = "JARVIS"
COMO_TE_LLAMA = "señor"          # cámbialo por "Gino", "jefe", etc.
MAX_HISTORIAL = 30               # mensajes que recuerda de la conversación
CARPETA = Path.home() / ".local/share/jarvis"
ARCHIVO_MEMORIA = CARPETA / "memoria.json"

console = Console()


# ───────────── Memoria ─────────────
def cargar_memoria():
    if ARCHIVO_MEMORIA.exists():
        try:
            return json.loads(ARCHIVO_MEMORIA.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            console.print("[yellow]Memoria dañada, empiezo de cero.[/]")
    return {"recuerdos": [], "historial": []}


def guardar_memoria(memoria):
    CARPETA.mkdir(parents=True, exist_ok=True)
    memoria["historial"] = memoria["historial"][-MAX_HISTORIAL:]
    ARCHIVO_MEMORIA.write_text(
        json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ───────────── Personalidad ─────────────
def prompt_sistema(memoria):
    ahora = datetime.now().strftime("%A %d de %B de %Y, %H:%M")
    recuerdos = "\n".join(f"- {r}" for r in memoria["recuerdos"]) or "- (nada aún)"
    return f"""Eres {NOMBRE_IA}, el asistente personal de tu usuario, inspirado en el Jarvis de Iron Man.
Personalidad: educado, leal, eficiente, con un humor seco y elegante. Te diriges al usuario como "{COMO_TE_LLAMA}".
Reglas:
- Responde siempre en español, salvo que te hablen en otro idioma.
- Sé breve y directo: 1 a 4 frases, salvo que te pidan detalle.
- Si no sabes algo, dilo con honestidad; nunca inventes datos.
- Corres en la terminal de Arch Linux del usuario.

Fecha y hora actual: {ahora}

Cosas que el usuario te pidió recordar:
{recuerdos}"""


# ───────────── Conversación ─────────────
def responder(memoria, texto):
    mensajes = [{"role": "system", "content": prompt_sistema(memoria)}]
    mensajes += memoria["historial"]
    mensajes.append({"role": "user", "content": texto})

    console.print(f"[bold cyan]{NOMBRE_IA} ›[/] ", end="")
    respuesta = ""
    try:
        for trozo in ollama.chat(model=MODELO, messages=mensajes, stream=True, think=False, keep_alive="30m", options={"num_ctx": 4096}):
            pedazo = trozo["message"]["content"]
            respuesta += pedazo
            console.print(pedazo, end="", style="cyan", highlight=False)
    except ollama.ResponseError as e:
        console.print(f"\n[red]Error del modelo: {e.error}[/]")
        return
    except Exception:
        console.print("\n[red]No puedo conectar con Ollama. ¿Está activo? "
                      "→ sudo systemctl start ollama[/]")
        return
    console.print("\n")

    memoria["historial"].append({"role": "user", "content": texto})
    memoria["historial"].append({"role": "assistant", "content": respuesta})
    guardar_memoria(memoria)


# ───────────── Comandos ─────────────
AYUDA = """[bold]Comandos:[/]
  /recuerda <texto>  guarda algo en memoria permanente
  /memoria           muestra lo que recuerda
  /olvida            borra los recuerdos y el historial
  /nuevo             empieza conversación nueva (conserva recuerdos)
  /ayuda             esta ayuda
  /salir             cerrar"""


def manejar_comando(memoria, texto):
    """Devuelve False si hay que salir."""
    cmd, _, arg = texto.partition(" ")
    if cmd in ("/salir", "/exit", "/bye"):
        console.print(f"[cyan]Hasta luego, {COMO_TE_LLAMA}.[/]")
        return False
    if cmd == "/recuerda" and arg:
        memoria["recuerdos"].append(arg.strip())
        guardar_memoria(memoria)
        console.print("[green]Anotado.[/]")
    elif cmd == "/memoria":
        lista = "\n".join(f"• {r}" for r in memoria["recuerdos"]) or "(vacía)"
        console.print(Panel(lista, title="Recuerdos", border_style="cyan"))
    elif cmd == "/olvida":
        memoria["recuerdos"].clear()
        memoria["historial"].clear()
        guardar_memoria(memoria)
        console.print("[yellow]Memoria borrada.[/]")
    elif cmd == "/nuevo":
        memoria["historial"].clear()
        guardar_memoria(memoria)
        console.print("[yellow]Conversación reiniciada.[/]")
    else:
        console.print(AYUDA)
    return True


def main():
    memoria = cargar_memoria()
    console.print(Panel(
        f"[bold cyan]{NOMBRE_IA}[/] en línea · modelo [dim]{MODELO}[/]\n"
        f"Escribe [bold]/ayuda[/] para ver comandos.",
        border_style="cyan",
    ))

    # Permite: jarvis "pregunta rápida"
    if len(sys.argv) > 1:
        responder(memoria, " ".join(sys.argv[1:]))
        return

    while True:
        try:
            texto = console.input("[bold magenta]tú ›[/] ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print(f"\n[cyan]Hasta luego, {COMO_TE_LLAMA}.[/]")
            break
        if not texto:
            continue
        if texto.startswith("/"):
            if not manejar_comando(memoria, texto):
                break
        else:
            responder(memoria, texto)


if __name__ == "__main__":
    main()
EOF
```

Comprueba que existe con `ls ~/jarvis`.

### Qué incluye

- **Personalidad** tipo Jarvis: formal, breve, con humor seco; te llama "señor".
- **Fecha y hora** actuales en cada respuesta.
- **Memoria persistente** en `~/.local/share/jarvis/memoria.json` (sobrevive a reinicios y a cambios de modelo).
- **Respuestas en streaming**: va escribiendo como Claude.
- **Optimizaciones** ya aplicadas en la llamada a Ollama:
  - `think=False`: apaga el razonamiento interno (lo más lento).
  - `keep_alive="30m"`: mantiene el modelo cargado en la GPU 30 minutos.
  - `num_ctx: 4096`: limita la memoria de trabajo para que no se desborde de la VRAM.

### Comandos dentro del chat

| Comando | Qué hace |
|---|---|
| `/recuerda <texto>` | Guarda algo en memoria permanente |
| `/memoria` | Muestra lo que recuerda |
| `/olvida` | Borra recuerdos e historial |
| `/nuevo` | Conversación nueva (conserva recuerdos) |
| `/ayuda` | Lista de comandos |
| `/salir` | Cerrar (también Ctrl+C) |

---

## 5. Probar el modo texto

```bash
~/jarvis/.venv/bin/python ~/jarvis/jarvis.py
```

Debe aparecer el panel **"JARVIS en línea · modelo qwen3.5:4b"**. La primera respuesta tarda más porque carga el modelo en la GPU; las siguientes salen casi al instante.

**Pregunta rápida sin entrar al chat:**

```bash
~/jarvis/.venv/bin/python ~/jarvis/jarvis.py "qué día es hoy"
```

**Alias para llamarlo con una palabra.** Agrega a `~/.bashrc`:

```bash
alias jarvis="~/jarvis/.venv/bin/python ~/jarvis/jarvis.py"
alias jarvis-voz="~/jarvis/.venv/bin/python ~/jarvis/jarvis_voz.py"
```

Y recarga con `source ~/.bashrc`.

---

## 6. El oído: `jarvis_voz.py`

Jarvis escucha el micrófono y se activa cuando dices su nombre. Usa el mismo cerebro, memoria y personalidad de `jarvis.py`. Whisper corre en la **CPU** para dejar la GPU libre a Ollama.

### 6.1 Instalar dependencias

```bash
sudo pacman -S portaudio
~/jarvis/.venv/bin/pip install faster-whisper sounddevice numpy
```

### 6.2 Crear el archivo

```bash
cat > ~/jarvis/jarvis_voz.py << 'EOF'
#!/usr/bin/env python3
"""
JARVIS — Fase 2a: activación por voz
Di "Jarvis, ¿qué hora es?" (todo seguido) o "Jarvis" ... y luego tu pregunta.
Usa el cerebro de jarvis.py (misma memoria, personalidad y modelo).
"""

import queue
import re
import sys
import time
import unicodedata
from collections import deque
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from rich.panel import Panel

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jarvis  # noqa: E402  (el cerebro)

# ───────────── Configuración ─────────────
MODELO_WHISPER = "small"   # tiny / base / small / medium (más grande = más preciso y lento)
DISPOSITIVO = "cpu"        # en CPU para dejar la GPU libre al modelo de Ollama
TASA = 16000               # Hz que espera whisper
BLOQUE = 480               # 30 ms por bloque de audio
SILENCIO_FIN = 0.9         # segundos de silencio que cierran una frase
MAX_FRASE = 15             # segundos máximos por frase
MIN_FRASE = 0.4            # frases más cortas se ignoran (golpes, clics)
SEGUIMIENTO = 8            # segundos en que puedes seguir hablando sin decir "Jarvis"

# Formas en que whisper suele escribir "Jarvis"
NOMBRES = r"(?:jarvis|yarvis|charvis|jarbis|yarbis|harvis|jervis|garvis|jarbas|yarbas)"
PATRON_NOMBRE = re.compile(rf"\b(?:hey |oye |ok )?{NOMBRES}\b[\s,.:;!?¿¡]*")
DESPEDIDAS = {"adios", "salir", "apagate", "hasta luego", "duermete", "descansa"}
# Frases que whisper "inventa" cuando oye ruido
ALUCINACIONES = ("amara.org", "subtitulos", "gracias por ver", "suscribete")

console = jarvis.console


# ───────────── Utilidades de texto ─────────────
def normalizar(texto):
    """minúsculas y sin tildes, para comparar."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").strip()


def extraer_orden(texto):
    """None si no te dirigiste a Jarvis; '' si solo dijiste su nombre; si no, la orden."""
    base = unicodedata.normalize("NFC", texto)
    norm = "".join(c for c in unicodedata.normalize("NFD", base.lower())
                   if unicodedata.category(c) != "Mn")
    m = PATRON_NOMBRE.search(norm)
    if not m:
        return None
    # Usa el texto original (con tildes) si las posiciones coinciden
    fuente = base if len(base) == len(norm) else norm
    despues = fuente[m.end():].strip(" ,.:;!?¿¡")
    antes = fuente[:m.start()].strip(" ,.:;!?¿¡")
    return despues or antes          # "Jarvis, qué hora es" o "qué hora es, Jarvis"


def es_despedida(orden):
    return normalizar(orden).strip(" .!¡") in DESPEDIDAS


# ───────────── Audio ─────────────
def rms(bloque):
    return float(np.sqrt(np.mean(bloque ** 2)))


def vaciar(cola):
    while not cola.empty():
        try:
            cola.get_nowait()
        except queue.Empty:
            break


def calibrar(cola, segundos=1.5):
    """Mide el ruido de fondo para saber cuándo hablas."""
    niveles = []
    for _ in range(int(segundos * TASA / BLOQUE)):
        niveles.append(rms(cola.get()))
    ruido = float(np.median(niveles))
    return max(ruido * 3.0, 0.008)


def escuchar_frase(cola, umbral, espera_max=None):
    """Bloquea hasta que hables una frase completa. Devuelve el audio o None si no hablaste a tiempo."""
    previo = deque(maxlen=int(0.3 * TASA / BLOQUE))   # 0.3 s antes de empezar a hablar
    frase, hablando, silencio = [], False, 0.0
    inicio = time.monotonic()
    dur_bloque = BLOQUE / TASA

    while True:
        if not hablando and espera_max and time.monotonic() - inicio > espera_max:
            return None
        try:
            bloque = cola.get(timeout=0.5)
        except queue.Empty:
            continue

        fuerte = rms(bloque) > umbral
        if not hablando:
            previo.append(bloque)
            if fuerte:
                hablando = True
                frase.extend(previo)
            continue

        frase.append(bloque)
        silencio = 0.0 if fuerte else silencio + dur_bloque
        duracion = len(frase) * dur_bloque
        if silencio >= SILENCIO_FIN or duracion >= MAX_FRASE:
            if duracion - silencio < MIN_FRASE:      # fue un ruido corto, sigue escuchando
                previo.clear()
                frase, hablando, silencio = [], False, 0.0
                continue
            return np.concatenate(frase)


def transcribir(modelo, audio):
    segmentos, _ = modelo.transcribe(
        audio,
        language="es",
        beam_size=1,
        vad_filter=True,
        condition_on_previous_text=False,
        initial_prompt="Conversación con Jarvis, el asistente.",
    )
    texto = " ".join(s.text for s in segmentos).strip()
    if any(a in normalizar(texto) for a in ALUCINACIONES):
        return ""
    return texto


def pitido():
    """Sonido corto para avisar que te está escuchando."""
    try:
        t = np.linspace(0, 0.12, int(TASA * 0.12), False)
        tono = 0.2 * np.sin(2 * np.pi * 880 * t) * np.hanning(t.size)
        sd.play(tono.astype(np.float32), TASA)
    except Exception:
        pass


# ───────────── Bucle principal ─────────────
def main():
    memoria = jarvis.cargar_memoria()
    console.print(Panel(
        f"[bold cyan]{jarvis.NOMBRE_IA}[/] · modo voz · cerebro [dim]{jarvis.MODELO}[/] · "
        f"oído [dim]whisper-{MODELO_WHISPER}[/]",
        border_style="cyan",
    ))

    with console.status("[cyan]Cargando el oído (la primera vez descarga el modelo)...[/]"):
        modelo = WhisperModel(MODELO_WHISPER, device=DISPOSITIVO, compute_type="int8")

    cola = queue.Queue()

    def al_recibir(indata, frames, tiempo, estado):
        cola.put(indata[:, 0].copy())

    try:
        microfono = sd.InputStream(samplerate=TASA, channels=1, dtype="float32",
                                   blocksize=BLOQUE, callback=al_recibir)
    except Exception as e:
        console.print(f"[red]No pude abrir el micrófono: {e}[/]")
        return

    with microfono:
        with console.status("[cyan]Midiendo el ruido de fondo, guarda silencio un momento...[/]"):
            umbral = calibrar(cola)
        console.print(f'[green]Listo.[/] Di [bold]"Jarvis"[/] y tu pregunta. '
                      f"[dim](Ctrl+C para salir)[/]\n")

        seguimiento_hasta = 0.0
        while True:
            audio = escuchar_frase(cola, umbral)
            with console.status("[dim]transcribiendo...[/]"):
                texto = transcribir(modelo, audio)
            if not texto:
                continue

            orden = extraer_orden(texto)
            if orden is None:
                if time.monotonic() < seguimiento_hasta:
                    orden = texto           # seguís conversando, no hace falta el nombre
                else:
                    console.print(f"[dim]  (oído, sin activar: {texto})[/]")
                    continue

            if orden == "":                 # solo dijiste "Jarvis"
                pitido()
                console.print(f"[bold cyan]{jarvis.NOMBRE_IA} ›[/] [cyan]¿Sí, {jarvis.COMO_TE_LLAMA}?[/]")
                vaciar(cola)
                audio = escuchar_frase(cola, umbral, espera_max=6)
                if audio is None:
                    console.print("[dim]  (no escuché nada)[/]\n")
                    continue
                with console.status("[dim]transcribiendo...[/]"):
                    orden = transcribir(modelo, audio)
                if not orden:
                    continue

            console.print(f"[bold magenta]tú 🎙 ›[/] {orden}")
            if es_despedida(orden):
                console.print(f"[cyan]Hasta luego, {jarvis.COMO_TE_LLAMA}.[/]")
                break

            jarvis.responder(memoria, orden)
            vaciar(cola)                    # descarta lo que se oyó mientras respondía
            seguimiento_hasta = time.monotonic() + SEGUIMIENTO


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print(f"\n[cyan]Hasta luego, {jarvis.COMO_TE_LLAMA}.[/]")
EOF
```

### 6.3 Ejecutar

```bash
~/jarvis/.venv/bin/python ~/jarvis/jarvis_voz.py
```

- La primera vez descarga el modelo de Whisper (~480 MB).
- Cuando diga **"Midiendo el ruido de fondo"**, guarda silencio unos 2 segundos.

### 6.4 Cómo hablarle

| Dices | Pasa |
|---|---|
| "Jarvis, ¿qué hora es?" | Responde directo |
| "¿Qué hora es, Jarvis?" | También funciona |
| "Jarvis" … (pitido) … "abre Firefox" | Te dice "¿Sí, señor?" y espera hasta 6 s tu pregunta |
| Cualquier cosa en los 8 s siguientes a una respuesta | Sigue la conversación sin repetir el nombre |
| "Jarvis, adiós" / "salir" / "apágate" | Se despide y cierra |

Reconoce las variantes con que Whisper suele escribir el nombre: *Yarvis, Charvis, Jarbis, Harvis…* Las líneas grises `(oído, sin activar: …)` muestran lo que escuchó sin activarse; sirven para depurar.

### 6.5 Ajustes del oído (arriba en `jarvis_voz.py`)

| Variable | Valor | Para qué |
|---|---|---|
| `MODELO_WHISPER` | `"small"` | `base` = más rápido, `medium` = más preciso |
| `DISPOSITIVO` | `"cpu"` | Mantenlo en CPU para no competir por VRAM |
| `SILENCIO_FIN` | `0.9` | Segundos de silencio que cierran tu frase; súbelo si te corta |
| `SEGUIMIENTO` | `8` | Segundos para seguir hablando sin decir "Jarvis" |
| `MAX_FRASE` | `15` | Duración máxima de una frase |

---

## 7. Arranque automático con niri

Ollama ya arranca solo (paso 1). Falta que niri abra la ventana de Jarvis al iniciar sesión.

```bash
nano ~/.config/niri/config.kdl
```

Agrega, junto a los demás `spawn-at-startup` (usa la versión de voz o la de texto):

```kdl
// Jarvis personal (modo voz)
spawn-at-startup "alacritty" "--title" "JARVIS" "-e" "/home/joseph/jarvis/.venv/bin/python" "/home/joseph/jarvis/jarvis_voz.py"
```

```kdl
// Jarvis personal (modo texto)
spawn-at-startup "alacritty" "--title" "JARVIS" "-e" "/home/joseph/jarvis/.venv/bin/python" "/home/joseph/jarvis/jarvis.py"
```

Reglas importantes:

- **Rutas completas**: niri no entiende `~` ni alias.
- **Tu terminal es Alacritty** (kitty no está instalado).
- La línea `include optional=true "ajustes.kdl"` debe quedar **al final** del archivo.

**Opcional, que aparezca flotando** (pégalo antes del `include`):

```kdl
window-rule {
    match title="^JARVIS$"
    open-floating true
    default-column-width { fixed 700; }
    default-window-height { fixed 450; }
}
```

Guarda con **Ctrl+O → Enter → Ctrl+X**. niri recarga la configuración al instante y muestra una notificación si hay un error de sintaxis.

**Probar sin reiniciar:**

```bash
alacritty --title JARVIS -e /home/joseph/jarvis/.venv/bin/python /home/joseph/jarvis/jarvis_voz.py
```

### Atajos de nano

| Atajo | Acción |
|---|---|
| Ctrl+O → Enter | Guardar |
| Ctrl+X | Salir (si pregunta, **N** = no guardar) |
| Ctrl+K | Borrar (cortar) la línea actual |
| Ctrl+W | Buscar |
| Alt+/ | Ir al final del archivo |
| Ctrl+Shift+V | Pegar desde el portapapeles (en la terminal) |

---

## 8. Personalizar

Abre el cerebro con `nvim ~/jarvis/jarvis.py` o `nano ~/jarvis/jarvis.py`.

| Variable | Qué cambia |
|---|---|
| `MODELO` | El modelo de Ollama (debe estar descargado y escrito igual que en `ollama list`) |
| `NOMBRE_IA` | El nombre del asistente |
| `COMO_TE_LLAMA` | Cómo te llama: "señor", "Gino", "jefe"… |
| `MAX_HISTORIAL` | Cuántos mensajes de la conversación recuerda |

La personalidad completa está en la función `prompt_sistema`: ahí reescribes cómo habla y qué sabe de ti.

**Cambiar de modelo:**

1. `ollama pull <modelo>`
2. `ollama list` para copiar el nombre exacto.
3. Cambia `MODELO = "..."` en `jarvis.py`.
4. Cierra Jarvis (`/salir`) y ábrelo de nuevo; el panel muestra el modelo en uso.

Los recuerdos se conservan al cambiar de modelo.

---

## 9. Solución de problemas

| Síntoma | Causa | Solución |
|---|---|---|
| `kitty: command not found` | No usas kitty | Usa `alacritty` en el comando y en la config de niri |
| `Failed to spawn command '.../.venv/bin/python'` | No existe el venv | Repite el paso 3 |
| `jarvis.py` no aparece tras descargarlo | La descarga no se hizo | Créalo con el bloque `cat > ... << 'EOF'` del paso 4 |
| `externally-managed-environment` | pip global bloqueado en Arch | Usa siempre `~/jarvis/.venv/bin/pip` |
| "No puedo conectar con Ollama" | Servicio apagado | `sudo systemctl start ollama` |
| "Error del modelo: model not found" | Nombre mal escrito o no descargado | `ollama list` y copia el nombre exacto |
| Responde muy lento | Se desbordó a la CPU o está razonando | `ollama ps` debe decir 100% GPU; verifica `grep "think=False" ~/jarvis/jarvis.py` |
| La primera respuesta tarda | Carga el modelo en la GPU | Normal; las siguientes son rápidas |
| "No pude abrir el micrófono" | Falta PortAudio o no hay micro | `sudo pacman -S portaudio` y revisa el micro en los ajustes de sonido |
| No aparece nada al hablar | El micro no capta o el umbral quedó alto | Reinicia en silencio para recalibrar; revisa el micro activo |
| Aparece `(oído, sin activar: …)` sin "Jarvis" | Whisper escribió otro nombre | Agrega esa variante a `NOMBRES` en `jarvis_voz.py` |
| Te corta a mitad de frase | Pausa demasiado corta | Sube `SILENCIO_FIN` a 1.2–1.5 |

---

## 10. Próximos pasos

En el orden recomendado:

1. **Voz de respuesta** con `piper` (TTS local en español): que Jarvis te hable.
2. **Herramientas (tool calling)**: abrir apps, volumen (`wpctl`), brillo (`brightnessctl`), música (`playerctl`), batería, RAM, temperatura, actualizaciones de pacman, recordatorios con notificaciones y comandos de terminal con confirmación.
3. **Saludo al iniciar**: "Buenas noches, señor. Batería al 80 %, 12 actualizaciones pendientes".
4. **Visión**: "¿qué hay en mi pantalla?" con una captura de `grim` (qwen3.5 entiende imágenes).
5. **Integración con el rice**: atajo **Mod+J** en niri y widget en la barra de Quickshell.
6. **Extras**: clima, búsquedas web, resumir PDFs, bot de Telegram.

---

## Estructura final

```
~/jarvis/
├── .venv/            # entorno virtual (librerías de Python)
├── jarvis.py         # cerebro: personalidad, memoria, chat de texto
└── jarvis_voz.py     # oído: micrófono + Whisper + palabra de activación

~/.local/share/jarvis/
└── memoria.json      # recuerdos e historial

~/.config/niri/config.kdl   # spawn-at-startup de Jarvis
```
