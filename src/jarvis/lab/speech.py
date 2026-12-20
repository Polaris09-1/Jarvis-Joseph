"""Voz de Friday en español latino. Síntesis local y filtro opcional de Rust."""

from __future__ import annotations

import importlib
import io
import json
import os
import re
import subprocess
import sys
import wave
from array import array
from pathlib import Path
from typing import Any

from . import storage

BUNDLE = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
    "vits-piper-es_AR-daniela-high.tar.bz2",
    "71cbf6b7f646ab74f3c51336151abef41e6c54467ac929ffdb19ed706a07dd7b",
    115562134,
)
NAME = "es_AR-daniela-high.onnx"
SPECS = {
    NAME: ("a9606e518795605fedc1d424154ddde1550eeee9df97786cb3efba3dabe971e7", 113851893),
    NAME + ".json": ("aedbf69647e1d754c62ecf8e0366ca5f16af3e768e3c6b5329af6eb6bde3852b", 7248),
}
GREETING = "Hola, señor. Soy Friday. Estoy lista para ayudarle. ¿Por dónde empezamos?"
RATE = 22050
MAX_PCM = RATE * 2 * 90


def files(root: Path, download: bool = False) -> Path:
    directory = storage.private(root)
    storage.bundle(
        directory, BUNDLE, "vits-piper-es_AR-daniela-high", SPECS, download, "instalar-voz"
    )
    return directory / NAME


def spoken(text: str) -> str:
    """Evita leer bloques de código, enlaces y etiquetas fonéticas de Piper."""
    text = re.sub(r"```.*?(?:```|\Z)", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`|https?://\S+", " ", text)
    text = re.sub(r"[*_#\[\]<>|~`]", " ", text)
    text = re.sub(r"\bfriday\b", "Fráidei", text, flags=re.I)
    text = re.sub(r"°\s*C\b", " grados Celsius", text)
    text = " ".join(text.split())
    if len(text) > 420:
        text = text[:390].rsplit(" ", 1)[0] + ". Continúo en pantalla."
    return text


def reference(pcm: bytes) -> bytes:
    """Referencia PCM para instalaciones sin compilador y pruebas de paridad."""
    data = array("h")
    data.frombytes(pcm)
    if sys.byteorder != "little":
        data.byteswap()
    prev = high = env = 0.0
    for i, sample in enumerate(data):
        x = sample / 32768.0
        high = x - prev + 0.982 * high
        prev = x
        env = max(abs(high), env * 0.99945)
        current = high * 1.55 / (1 + 0.85 * env)
        data[i] = int(min(0.93, max(-0.93, current)) * 32767)
    if sys.byteorder != "little":
        data.byteswap()
    return data.tobytes()


def binary() -> Path:
    return Path(sys.prefix) / "bin" / "friday-audio"


def process(pcm: bytes) -> bytes:
    if not pcm or len(pcm) % 2 or len(pcm) > MAX_PCM:
        raise ValueError("Audio vacío, incompleto o demasiado largo.")
    exe = binary()
    if exe.is_file() and not exe.is_symlink():
        try:
            data = subprocess.run(
                [str(exe)], input=pcm, capture_output=True, timeout=4, check=True
            ).stdout
            if len(data) == len(pcm):
                return data
        except (OSError, subprocess.SubprocessError):
            pass
    return reference(pcm)


def wav(pcm: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(RATE)
        target.writeframes(pcm)
    return buffer.getvalue()


def play(pcm: bytes) -> None:
    # Dispositivo de salida de la sesión, incluidos auriculares ya seleccionados.
    for args in (
        ["/usr/bin/pw-play", "--raw", "--rate=22050", "--channels=1", "--format=s16", "-"],
        ["/usr/bin/aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", "22050"],
        ["/usr/bin/paplay", "--raw", "--rate=22050", "--channels=1", "--format=s16le"],
    ):
        if os.access(args[0], os.X_OK):
            try:
                subprocess.run(args, input=pcm, timeout=95, stderr=subprocess.PIPE, check=True)
                return
            except (OSError, subprocess.CalledProcessError):
                continue
    raise ValueError("Sin salida de audio. Revisa PipeWire, ALSA o PulseAudio.")


class Speaker:
    """El modelo se carga al primer uso y se conserva mientras se hable."""

    def __init__(self, root: Path):
        self.root = root
        self._engine: Any = None

    def render(self, text: str) -> bytes:
        message = spoken(text)
        if not message:
            raise ValueError("No se encontró texto para leer.")
        path = files(self.root) if self._engine is None else None
        try:
            piper = importlib.import_module("piper_tts")
            if path is not None:
                ort = importlib.import_module("onnxruntime")
                ort.disable_telemetry_events()
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 2
                opts.inter_op_num_threads = 1
                opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
                session = ort.InferenceSession(
                    str(path), sess_options=opts, providers=["CPUExecutionProvider"]
                )
                config = json.loads(path.with_suffix(".onnx.json").read_text(encoding="utf-8"))
                self._engine = piper.PiperVoice(
                    session=session, config=piper.PiperConfig.from_dict(config)
                )
            settings = piper.SynthesisConfig(
                length_scale=1.0,
                noise_scale=0.52,
                noise_w_scale=0.48,
                sentence_silence=0.20,
                volume=0.88,
            )
            stream = io.BytesIO()
            with wave.open(stream, "wb") as output:
                self._engine.synthesize_wav(message, output, syn_config=settings)
            stream.seek(0)
            with wave.open(stream, "rb") as raw:
                if (raw.getframerate(), raw.getnchannels(), raw.getsampwidth()) != (22050, 1, 2):
                    raise ValueError("Formato inesperado de Piper.")
                pcm = raw.readframes(raw.getnframes())
        except ImportError as exc:
            raise ValueError("Instala el extra voz en el entorno de Friday.") from exc
        except Exception as exc:
            raise ValueError(f"Falló la síntesis local ({type(exc).__name__}).") from exc
        return process(pcm)

    def say(self, text: str) -> None:
        play(self.render(text))
