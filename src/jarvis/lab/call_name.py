"""Detección acotada del nombre. Nunca ejecuta acciones ni identifica al hablante."""

from __future__ import annotations

import importlib
import tempfile
from pathlib import Path
from typing import Any

from . import storage

PREFIX = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
BUNDLE = (
    f"https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/{PREFIX}.tar.bz2",
    "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a",
    17626723,
)
SUFFIX = "-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
MEMBERS = {
    "encoder" + SUFFIX: (
        "1e721676515bcd42a186979733981213c66c80db680e1cc582dfedf3be76e678",
        4807159,
    ),
    "decoder" + SUFFIX: (
        "e40ff43297abe815e8898494c17e71bba2152d9d40fa3eb803f75d0f7533329a",
        277985,
    ),
    "joiner" + SUFFIX: ("eae9da0c7e1e6c6a3f4cc42d167899c388f6c6701b94cb96320e4f55df79624c", 163380),
    "tokens.txt": ("fd2ded4050a55d2b1578870ba8697d02371980217806b7558bd0a5cc60f3ba53", 5006),
}


def files(directory: Path, download: bool = False) -> Path:
    dest = directory / "friday-kws"
    dest.mkdir(mode=0o700, exist_ok=True)
    if dest.is_symlink() or not dest.is_dir():
        raise ValueError("Directorio inválido para el detector.")
    storage.bundle(dest, BUNDLE, PREFIX, MEMBERS, download, "instalar-nombre")
    return dest


def matches(model: Any, rate: int, audio: Any) -> bool:
    stream = model.create_stream()
    stream.accept_waveform(rate, audio)
    while model.is_ready(stream):
        model.decode_stream(stream)
        if model.get_result(stream) == "FRIDAY":
            return True
    return False


def listen(directory: Path) -> bool:
    from .senses import record

    dest = files(directory)
    np = importlib.import_module("numpy")
    sherpa = importlib.import_module("sherpa_onnx")
    # Audio únicamente en RAM. El archivo contiene solo los tokens del nombre.
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        keyword = Path(tmp) / "nombre.txt"
        keyword.write_text("▁F RI DAY @FRIDAY\n", encoding="utf-8")
        model = sherpa.KeywordSpotter(
            tokens=str(dest / "tokens.txt"),
            encoder=str(dest / ("encoder" + SUFFIX)),
            decoder=str(dest / ("decoder" + SUFFIX)),
            joiner=str(dest / ("joiner" + SUFFIX)),
            keywords_file=str(keyword),
            provider="cpu",
            num_threads=2,
        )
        samples, rate = record(None, 3)
        audio = np.asarray(samples, dtype=np.float32).reshape(-1)
        if not np.isfinite(audio).all() or np.max(np.abs(audio)) < 0.003:
            return False
        return matches(model, rate, np.pad(audio, (0, rate)))
