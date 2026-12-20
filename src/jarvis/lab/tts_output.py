"""PCM mono s16le. Una sola salida por turno y un único reloj de muestreo."""

from __future__ import annotations

import importlib
import os
import select
import subprocess
import sys
from array import array
from collections.abc import Iterable, Iterator
from itertools import chain
from threading import Event
from typing import Any

# Contrato del modelo verificado y del filtro Rust. No reinterpretar otra frecuencia.
RATE = 22_050
FRAMES = 1024
OVERLAP = round(RATE * 0.018)
BLOCK_BYTES = FRAMES * 2


def _blend(previous: bytes, current: bytes) -> bytes:
    a, b = array("h"), array("h")
    a.frombytes(previous)
    b.frombytes(current)
    if sys.byteorder != "little":
        a.byteswap()
        b.byteswap()
    last = len(a) - 1
    if not last:
        return current
    for i, value in enumerate(b):
        a[i] = round((a[i] * (last - i) + value * i) / last)
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()


def joined(chunks: Iterable[bytes]) -> Iterator[bytes]:
    """Entrega el cuerpo inmediatamente. Solo espera la cola usada en la mezcla."""
    tail = b""
    for pcm in chunks:
        if not pcm:
            continue
        if len(pcm) % 2:
            raise ValueError("Muestra PCM incompleta.")
        # Para un fragmento brevísimo reservamos a lo sumo la mitad para cada lado.
        keep = 2 * min(OVERLAP, len(pcm) // 4)
        n = min(keep, len(tail))
        if n:
            yield tail[:-n] + _blend(tail[-n:], pcm[:n])
        elif tail:
            yield tail
        end = len(pcm) - keep
        if end > n:
            yield pcm[n:end]
        tail = pcm[end:]
    if tail:
        yield tail


def blocks(chunks: Iterable[bytes]) -> Iterator[bytes]:
    """Conserva el sobrante entre frases sin insertar ceros en cada unión."""
    rest = b""
    for pcm in chunks:
        data = rest + pcm
        end = len(data) - len(data) % BLOCK_BYTES
        for i in range(0, end, BLOCK_BYTES):
            yield data[i : i + BLOCK_BYTES]
        rest = data[end:]
    if rest:
        yield rest


def _portaudio() -> Any:
    try:
        sd = importlib.import_module("sounddevice")
    except (ImportError, OSError):
        return None
    try:
        stream = sd.RawOutputStream(
            samplerate=RATE, blocksize=FRAMES, channels=1, dtype="int16", latency="high"
        )
    except (sd.PortAudioError, ValueError, OSError):
        return None
    try:
        stream.start()
    except (sd.PortAudioError, OSError):
        stream.close()
        return None
    return stream


def _commands() -> Iterator[list[str]]:
    yield [
        "/usr/bin/pw-play",
        "--raw",
        f"--rate={RATE}",
        "--channels=1",
        "--format=s16",
        f"--latency={FRAMES}",
        "-",
    ]
    yield [
        "/usr/bin/aplay",
        "-q",
        "-t",
        "raw",
        "-f",
        "S16_LE",
        "-c",
        "1",
        "-r",
        str(RATE),
        f"--period-size={FRAMES}",
        f"--buffer-size={4 * FRAMES}",
    ]
    yield [
        "/usr/bin/paplay",
        "--raw",
        f"--rate={RATE}",
        "--channels=1",
        "--format=s16le",
        f"--process-time={BLOCK_BYTES}",
        f"--latency={4 * BLOCK_BYTES}",
    ]


def _pipe(data: Iterable[bytes], stop: Event) -> None:
    for args in _commands():
        if not os.access(args[0], os.X_OK):
            continue
        try:
            player = subprocess.Popen(
                args, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
            )
        except OSError:
            continue
        with player:
            assert player.stdin is not None
            fd = player.stdin.fileno()
            try:
                for block in data:
                    if stop.is_set():
                        return
                    if not select.select([], [fd], [], 4)[1]:
                        raise ValueError("La salida de audio dejó de aceptar datos.")
                    # Un bloque cabe en PIPE_BUF en Linux.
                    if os.write(fd, block) != len(block):
                        raise ValueError("Escritura de audio incompleta.")
                player.stdin.close()
                if player.wait(timeout=5):
                    raise ValueError(f"Falló la salida de audio de {args[0]}.")
                return
            finally:
                if player.poll() is None:
                    player.kill()
    raise ValueError("Sin salida de audio. Revisa PortAudio, PipeWire, ALSA o PulseAudio.")


def play(chunks: Iterable[bytes], stop: Event) -> None:
    data = blocks(chunks)
    first = next(data, None)
    if first is None or stop.is_set():
        return
    # Prepara la primera frase antes de abrir el dispositivo, incluso en arranque frío.
    buffered = chain((first,), data)
    stream = _portaudio() if sys.byteorder == "little" else None
    if stream is None:
        _pipe(buffered, stop)
        return
    try:
        for block in buffered:
            if stop.is_set():
                break
            stream.write(block)
        if not stop.is_set():
            stream.stop()  # Drenar el último bloque parcial.
    finally:
        stream.close()
