"""Voz de Friday en español latino. Síntesis local y filtro opcional de Rust."""

from __future__ import annotations

import importlib
import io
import json
import subprocess
import sys
import wave
from array import array
from collections.abc import Iterable, Iterator
from pathlib import Path
from queue import Empty, Full, Queue, SimpleQueue
from threading import Event, Lock, Thread
from time import monotonic
from types import TracebackType
from typing import Any

from . import storage, tts_output
from .tts_output import RATE as RATE
from .tts_text import sentences
from .tts_text import spoken as spoken

BUNDLE = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
    "vits-piper-es_MX-claude-high.tar.bz2",
    "ec33fb689c248fe64810aab564cba97babf0f506672cfd404928d46e751a4721",
    67207890,
)
NAME = "es_MX-claude-high.onnx"
SPECS = {
    NAME: ("6b7a54f5fcc8c9ce3788cd308a26cfa429ad025cdff4a7a6c34d025d0d229341", 62949322),
    NAME + ".json": ("1afc81f703c0e4cb3b4d7c0dca096b8b54a98806807f0170cf5eb5557723c12d", 4963),
}
GREETING = "Hola, señor. Soy Friday. Estoy lista para ayudarle. ¿Por dónde empezamos?"
MAX_PCM = RATE * 2 * 90


def files(root: Path, download: bool = False) -> Path:
    directory = storage.private(root)
    storage.bundle(
        directory, BUNDLE, "vits-piper-es_MX-claude-high", SPECS, download, "instalar-voz"
    )
    return directory / NAME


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


class Speaker:
    """El modelo se carga al primer uso y se conserva mientras se hable."""

    def __init__(self, root: Path):
        self.root = root
        self._engine: Any = None
        self._settings: Any = None
        self._lock = Lock()

    def _load(self) -> None:
        if self._engine is not None:
            return
        path = files(self.root)
        config = json.loads(path.with_suffix(".onnx.json").read_text(encoding="utf-8"))
        if config["audio"]["sample_rate"] != RATE:
            raise ValueError("El modelo no coincide con la frecuencia del filtro PCM.")
        ort = importlib.import_module("onnxruntime")
        ort.disable_telemetry_events()
        piper = importlib.import_module("piper_tts")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session = ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        # En el modelo monolocutor la identidad ya está fijada en los pesos.
        self._settings = piper.SynthesisConfig(
            speaker_id=0,
            length_scale=0.96,
            noise_scale=0.52,
            noise_w_scale=0.48,
            sentence_silence=0.0,
            volume=0.88,
        )
        self._engine = piper.PiperVoice(session=session, config=piper.PiperConfig.from_dict(config))

    def synthesize(self, sentence: str) -> Iterator[bytes]:
        """PCM directo de Piper, sin crear y releer un WAV por cada frase."""
        try:
            with self._lock:
                self._load()
                for part in self._engine.synthesize(sentence, syn_config=self._settings):
                    if (part.sample_rate, part.sample_channels, part.sample_width) != (RATE, 1, 2):
                        raise ValueError("Formato inesperado de Piper.")
                    pcm = part.audio_int16_bytes
                    if sys.byteorder != "little":
                        samples = array("h")
                        samples.frombytes(pcm)
                        samples.byteswap()
                        pcm = samples.tobytes()
                    if pcm:
                        yield process(pcm)
        except ImportError as exc:
            raise ValueError("Instala el extra voz en el entorno de Friday.") from exc
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Falló la síntesis local ({type(exc).__name__}).") from exc

    def chunks(self, deltas: Iterable[str]) -> Iterator[bytes]:
        for sentence in sentences(deltas):
            yield from self.synthesize(sentence)

    def render(self, text: str) -> bytes:
        audio = bytearray()
        for block in tts_output.joined(self.chunks([text])):
            if len(audio) + len(block) > MAX_PCM:
                raise ValueError("La exportación WAV supera los 90 segundos.")
            audio.extend(block)
        if not audio:
            raise ValueError("No se encontró texto para leer.")
        return bytes(audio)

    def say(self, text: str) -> None:
        with Narration(self) as reader:
            reader.feed(text)


class Narration:
    """Un turno. El chat sigue enviando texto aunque falle la salida de audio."""

    def __init__(self, speaker: Speaker | None):
        self.speaker = speaker
        self._text: SimpleQueue[str | None] = SimpleQueue()
        self._audio: Queue[bytes | None] = Queue(maxsize=3)
        self._stop = Event()
        self._errors: SimpleQueue[Exception] = SimpleQueue()
        self._workers: list[Thread] = []

    def __enter__(self) -> Narration:
        if self.speaker is not None:
            for label, run in (("salida", self._play), ("síntesis", self._produce)):
                worker = Thread(target=run, name=f"Friday-{label}", daemon=True)
                worker.start()
                self._workers.append(worker)
        return self

    def feed(self, delta: str) -> None:
        if self.speaker and delta and not self._stop.is_set():
            self._text.put(delta)

    def cancel(self) -> None:
        self._stop.set()
        self._text.put(None)

    def _inputs(self) -> Iterator[str]:
        while not self._stop.is_set():
            text = self._text.get()
            if text is None or self._stop.is_set():
                return
            yield text

    def _send(self, item: bytes | None) -> None:
        while not self._stop.is_set():
            try:
                self._audio.put(item, timeout=0.05)
                break
            except Full:
                continue

    def _produce(self) -> None:
        assert self.speaker is not None
        try:
            for chunk in self.speaker.chunks(self._inputs()):
                if self._stop.is_set():
                    break
                self._send(chunk)
        except Exception as exc:
            self._errors.put(exc)
        finally:
            self._send(None)

    def _receive(self) -> Iterator[bytes]:
        queued_until = 0.0
        reserve = 2 * tts_output.FRAMES / RATE
        # Evitar llenar de silencio una tubería que acepta audio más rápido que el reloj.
        # Al agotar el audio, completar un periodo con una transición a silencio.
        # Nunca rellenar durante el arranque ni en la exportación WAV.
        silence = bytes(2 * (tts_output.FRAMES + tts_output.OVERLAP))
        while not self._stop.is_set():
            try:
                remaining = queued_until - monotonic() - reserve
                timeout = min(0.05, max(0.01, remaining)) if queued_until else 0.05
                item = self._audio.get(timeout=timeout)
            except Empty:
                if not queued_until or monotonic() < queued_until - reserve:
                    continue
                item = silence
            if item is None or self._stop.is_set():
                return
            frames = len(item) // 2
            if queued_until:
                frames -= min(tts_output.OVERLAP, frames // 2)
            queued_until = max(queued_until, monotonic()) + frames / RATE
            yield item

    def _play(self) -> None:
        try:
            tts_output.play(tts_output.joined(self._receive()), self._stop)
        except Exception as exc:
            self._errors.put(exc)
            self.cancel()

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if kind:
            self.cancel()
        self._text.put(None)
        try:
            for worker in self._workers:
                worker.join()
        except BaseException:
            self.cancel()
            raise
        if not kind and not self._errors.empty():
            cause = self._errors.get()
            raise ValueError(f"Voz no disponible. {cause}") from cause
