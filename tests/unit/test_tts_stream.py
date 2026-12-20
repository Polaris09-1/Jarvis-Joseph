"""Pruebas de flujo con reloj controlado. No requieren dispositivos ni pesos."""

from __future__ import annotations

import io
import itertools
import struct
import threading
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from rich.console import Console

from jarvis.ai.conversation import TextDelta
from jarvis.interfaces.cli import TerminalUI
from jarvis.interfaces.panel import Bridge
from jarvis.lab import speech
from jarvis.lab import tts_output as out
from jarvis.lab.tts_text import sentences
from tests.unit.test_cli import make_app

PCM = struct.pack("<h", 4000) * (3 * out.FRAMES)


@pytest.mark.parametrize("by_char", [True, False])
def test_sentences(by_char):
    text = (
        "El Dr. García llegó. ¿Pi vale 3.14? ¡Claro! Sigo; "
        "el agua alcanzó 60°C. Falta el último fragmento"
    )
    assert list(sentences(text if by_char else [text])) == [
        "El Dr. García llegó.",
        "¿Pi vale 3.14?",
        "¡Claro!",
        "Sigo;",
        "el agua alcanzó 60 grados Celsius.",
        "Falta el último fragmento",
    ]


def test_no_code_or_links_in_stream():
    text = "Mira `x.y; z` aquí. ```py\nclave(); hola.\n``` https://a.test/archivo?x=2 Listo!"
    assert list(sentences(text)) == ["Mira aquí.", "Listo!"]
    assert list(sentences(["Hola. ", "```", "Sin cerrar. Seguro!"])) == ["Hola."]


def test_long_and_unpunctuated():
    text = " ".join(["voz continua"] * 130)
    assert " ".join(sentences([text])) == text
    assert " ".join(sentences(["Una frase. " * 150])).count("frase.") == 150


def test_crossfade_length_and_jumps():
    other = struct.pack("<h", -4000) * (3 * out.FRAMES)
    pcm = b"".join(out.joined([PCM, other, PCM]))
    assert len(pcm) == 3 * len(PCM) - 4 * out.OVERLAP
    assert out.OVERLAP == 397
    values = [x[0] for x in struct.iter_unpack("<h", pcm)]
    assert max(abs(a - b) for a, b in itertools.pairwise(values)) <= 21
    assert values[0] == values[-1] == 4000


def test_crossfade_tiny_and_empty():
    assert b"".join(out.joined([b"", PCM, b""])) == PCM
    assert b"".join(out.joined([b"12", b"34"])) == b"1234"
    with pytest.raises(ValueError):
        list(out.joined([b"bad"]))


def test_blocks_leftovers_and_final_short_write():
    pieces = [PCM[:270], PCM[270:7600], b"end!"]
    packets = list(out.blocks(pieces))
    assert all(len(p) == 2048 for p in packets[:-1])
    assert packets[-1] == b"end!" and b"".join(packets) == b"".join(pieces)


def test_device_open_once_and_drain():
    device = Mock()
    module = SimpleNamespace(RawOutputStream=Mock(return_value=device), PortAudioError=OSError)
    with patch.object(out.importlib, "import_module", return_value=module):
        out.play([PCM, PCM], threading.Event())
    module.RawOutputStream.assert_called_once_with(
        samplerate=22050, blocksize=1024, channels=1, dtype="int16", latency="high"
    )
    device.start.assert_called_once()
    assert b"".join(c.args[0] for c in device.write.call_args_list) == PCM * 2
    device.stop.assert_called_once()
    device.close.assert_called_once()


def test_pipe_instead_of_portaudio():
    received = []

    def sink(data, stop):
        received.extend(data)

    with patch.object(out, "_portaudio", return_value=None), patch.object(out, "_pipe", sink):
        out.play([PCM], threading.Event())
    assert b"".join(received) == PCM
    for command in out._commands():
        assert str(out.RATE) in " ".join(command)


def test_overlap_inference_with_output(tmp_path):
    voice = speech.Speaker(tmp_path)
    first_playing = threading.Event()
    second_ready = threading.Event()
    seen = []

    def synth(text):
        seen.append(text)
        if len(seen) == 2:
            assert first_playing.wait(2)
            second_ready.set()
        yield PCM

    def output(parts, stop):
        assert next(parts)
        first_playing.set()
        assert second_ready.wait(2)
        assert b"".join(parts)

    with (
        patch.object(voice, "synthesize", synth),
        patch.object(out, "play", output),
        speech.Narration(voice) as reader,
    ):
        reader.feed("Uno. Dos.")
    assert seen == ["Uno.", "Dos."]


@pytest.mark.parametrize("ui", ["terminal", "panel"])
def test_output_begins_before_llm_finishes(tmp_path, ui):
    app = make_app(tmp_path)
    started = threading.Event()

    def deltas(_text):
        yield TextDelta("Buenos")
        yield TextDelta(" días.")
        assert started.wait(2)
        yield TextDelta(" Segunda frase")

    def write(data, stop):
        assert next(data)
        started.set()
        list(data)

    with (
        patch.object(app.conversation, "respond", deltas),
        patch.object(speech.Speaker, "synthesize", return_value=[PCM]) as synth,
        patch.object(out, "play", write),
    ):
        if ui == "panel":
            Bridge(io.StringIO(), io.StringIO()).request(app, "hola", True)
        else:
            TerminalUI(app, voice=True).respond("hola")
    assert [c.args[0] for c in synth.call_args_list] == ["Buenos días.", "Segunda frase"]


def test_reader_closes_after_failed_device(tmp_path):
    def fail(pcm, stop):
        next(pcm)
        raise OSError("altavoz ausente")

    with (
        patch.object(out, "play", fail),
        patch.object(speech.Speaker, "synthesize", return_value=[PCM]),
        pytest.raises(ValueError, match="altavoz ausente"),
        speech.Narration(speech.Speaker(tmp_path)) as reader,
    ):
        reader.feed("Sigo. " * 80)
    assert not any(t.name.startswith("Friday-") for t in threading.enumerate())


def test_voice_error_does_not_lose_text(tmp_path):
    app = make_app(tmp_path, ["Hola.", " Sigo aquí."])
    sink = io.StringIO()
    with patch.object(speech.Speaker, "synthesize", side_effect=ValueError("sin voz")):
        TerminalUI(app, console=Console(file=sink), voice=True).respond("prueba")
    assert "Sigo aquí." in sink.getvalue() and "sin voz" in sink.getvalue()


def test_idle_wait_bridges_to_silence_only_after_first_audio(tmp_path):
    reader = speech.Narration(speech.Speaker(tmp_path))
    reader._send(PCM)
    audio = reader._receive()
    assert next(audio) == PCM
    assert next(audio) == bytes(2 * (out.FRAMES + out.OVERLAP))
    reader._send(None)
    assert not list(audio)


def test_render_matches_joined_and_validates_native_rate(tmp_path):
    voice = speech.Speaker(tmp_path)
    part = SimpleNamespace(
        sample_rate=22050, sample_channels=1, sample_width=2, audio_int16_bytes=PCM
    )
    voice._engine = Mock()
    voice._engine.synthesize.return_value = [part]
    with patch.object(speech, "process", side_effect=lambda x: x):
        raw = voice.render("Una. Otra.")
        assert raw == b"".join(out.joined([PCM, PCM]))
        with wave.open(io.BytesIO(speech.wav(raw)), "rb") as wav:
            assert wav.getframerate() == 22050
        part.sample_rate = 24000
        with pytest.raises(ValueError, match="Formato"):
            voice.render("Prueba.")
