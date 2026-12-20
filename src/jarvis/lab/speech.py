"""Voz de JARVIS en español latino. Síntesis local y filtro opcional de Rust."""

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

URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_MX/ald/medium/"
NAME = "es_MX-ald-medium.onnx"
SPECS = {
    NAME: (
        URL + NAME,
        "6ca4b9bc22b3fa19792c212822186fa0f34cb73c1bdced6be83e4038aa946e10",
        63221984,
    ),
    NAME + ".json": (
        URL + NAME + ".json",
        "94bd0137c7736b2b13ec5c04943e4a0a121b2793ad4bf20c64d625365839edc9",
        6173,
    ),
}
GREETING = "Buenas noches, señor. Soy JARVIS. ¿En qué puedo ayudarle?"
RATE = 19200
MAX_PCM = RATE * 2 * 90


def files(root: Path, download: bool = False) -> Path:
    directory = storage.private(root)
    for name, spec in SPECS.items():
        storage.verified_file(directory / name, spec, download, "instalar-voz")
    return directory / NAME


def spoken(text: str) -> str:
    """Evita leer bloques de código, enlaces y etiquetas fonéticas de Piper."""
    text = re.sub(r"```.*?(?:```|\Z)", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`|https?://\S+", " ", text)
    text = re.sub(r"[*_#\[\]<>|~`]", " ", text)
    text = re.sub(r"\bjarvis\b", "Yárvis", text, flags=re.I)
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
    delay = [0.0] * 269
    for i, sample in enumerate(data):
        x = sample / 32768.0
        high = x - prev + 0.982 * high
        prev = x
        env = max(abs(high), env * 0.99945)
        current = high * 1.55 / (1 + 0.85 * env)
        pos = i % 269
        mixed = current + 0.055 * delay[pos]
        delay[pos] = current
        data[i] = int(min(0.93, max(-0.93, mixed)) * 32767)
    if sys.byteorder != "little":
        data.byteswap()
    return data.tobytes()


def binary() -> Path:
    return Path(sys.prefix) / "bin" / "jarvis-audio"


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
        ["/usr/bin/pw-play", "--raw", "--rate=19200", "--channels=1", "--format=s16", "-"],
        ["/usr/bin/aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", "19200"],
        ["/usr/bin/paplay", "--raw", "--rate=19200", "--channels=1", "--format=s16le"],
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
                length_scale=0.82,
                noise_scale=0.46,
                noise_w_scale=0.32,
                sentence_silence=0.145,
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
            raise ValueError("Instala el extra voz en el entorno de JARVIS.") from exc
        except Exception as exc:
            raise ValueError(f"Falló la síntesis local ({type(exc).__name__}).") from exc
        return process(pcm)

    def say(self, text: str) -> None:
        play(self.render(text))
