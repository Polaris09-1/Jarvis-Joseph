"""Sin periféricos, descargas ni modelo generativo real."""

import io
import json
import subprocess
import wave
from pathlib import Path
from unittest.mock import patch

import pytest

from jarvis.interfaces.panel import Bridge
from jarvis.lab import speech
from tests.unit.test_cli import make_app


def request(text, voice=False):
    return json.dumps(dict(kind="request", text=text, voice=voice)) + "\n"


def run(app, lines):
    output = io.StringIO()
    Bridge(io.StringIO(lines), output).serve(app)
    return [json.loads(x) for x in output.getvalue().splitlines()]


def test_prediction_is_local(tmp_path):
    app = make_app(tmp_path)
    rows = run(app, request("/lab eventos 110101"))
    assert [r["kind"] for r in rows] == ["ready", "state", "message", "done"]
    assert "62,5 %" in rows[2]["text"]
    assert "40,0 %" in rows[2]["text"]
    assert not app.model.calls


def test_recovers_bad_input(tmp_path):
    rows = run(make_app(tmp_path), "x\n{}\n" + request("/lab eventos 1A") + request("/ayuda"))
    assert [r["kind"] for r in rows].count("error") == 3
    assert "/lab" in rows[-2]["text"]


def test_chat_stream_and_opt_in_voice(tmp_path):
    app = make_app(tmp_path, ["Buenos", " días."], "Otra frase.")
    with patch.object(speech.Speaker, "say") as say:
        rows = run(app, request("Hola", True) + request("Otra"))
    assert "".join(r["text"] for r in rows if r["kind"] == "delta") == "Buenos días.Otra frase."
    say.assert_called_once_with("Buenos días.")


def test_no_implicit_consent(tmp_path):
    app = make_app(tmp_path)
    app.memory.remember("dato")
    reply = '{"kind":"reply","token":"otro","text":"confirmo"}\n'
    rows = run(app, request("/olvida") + reply + request("/memoria"))
    assert rows[2]["kind"] == "confirm"
    assert rows[-2]["text"] == "dato"


def test_wifi_canceled(tmp_path):
    with patch("jarvis.lab.links.connect") as connect:
        rows = run(make_app(tmp_path), request("/lab wifi ABC"))
    assert rows[2]["kind"] == "confirm"
    connect.assert_not_called()


def test_profile_cancel_before_capture(tmp_path):
    secret = "prueba privada local"
    lines = request("/lab registrar Prueba --modo cara")
    for value in ("confirmo", secret, secret, None):
        lines += json.dumps(dict(kind="reply", token="abc", text=value)) + "\n"
    with (
        patch("jarvis.interfaces.panel.secrets.token_hex", return_value="abc"),
        patch("jarvis.lab.storage.model"),
        patch("jarvis.lab.senses.capture") as capture,
    ):
        rows = run(make_app(tmp_path), lines)
    assert [r["kind"] for r in rows][2:6] == ["confirm", "secret", "secret", "capture"]
    assert secret not in str(rows)
    capture.assert_not_called()
    assert not list(tmp_path.rglob("perfiles.enc"))


def test_spoken():
    assert speech.spoken("Jarvis 60°C `x` https://test.test") == "Yárvis 60 grados Celsius"
    assert not speech.spoken("```python\nprint('oculto')\n```")
    assert len(speech.spoken("x" * 800)) <= 420


@pytest.mark.parametrize(
    "bad", [b"", b"A", bytes(speech.MAX_PCM + 2)], ids=["empty", "odd", "limit"]
)
def test_invalid_audio(bad):
    with pytest.raises(ValueError):
        speech.process(bad)


def test_pcm_fallback_and_wav(tmp_path):
    pcm = bytes.fromhex("ff7f0080") * 400
    with patch.object(speech, "binary", return_value=tmp_path / "missing"):
        filtered = speech.process(pcm)
    assert filtered == speech.reference(pcm) and filtered != pcm
    with wave.open(io.BytesIO(speech.wav(filtered))) as reader:
        assert reader.getframerate() == speech.RATE
        assert reader.readframes(800) == filtered


def test_audio_timeout(tmp_path):
    exe = tmp_path / "filter"
    exe.touch()
    with (
        patch.object(speech, "binary", return_value=exe),
        patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("audio", 4)),
    ):
        assert speech.process(bytes(200)) == bytes(200)


def test_bar_has_no_terminal_launchers():
    folder = Path(__file__).resolve().parents[2] / "integracion"
    files = [
        "quickshell/PildoraJarvis.qml",
        "niri/jarvis.kdl",
        "bin/jarvis-abrir",
        "bin/jarvis-ocultar",
        "bin/jarvis-lanzar",
    ]
    text = "\n".join((folder / file).read_text() for file in files)
    for name in ("alacritty", "tmux", "spawn-at-startup"):
        assert name not in text.lower()
    assert "PanelWindow" in text and "--panel" in text


def test_project_reader(tmp_path):
    app = make_app(tmp_path)
    rows = run(app, request("/proyecto") + request("/buscar kalman") + request("/doc 4"))
    messages = [r["text"] for r in rows if r["kind"] == "message"]
    assert len(messages) == 3 and "/doc 4 " in messages[1]
    assert "Probabilidad" in messages[2]
    assert not app.model.calls


@pytest.mark.parametrize("name", ["../secret", "0", "2 -1", "400", "1 9999", "1 0"])
def test_invalid_doc_id(tmp_path, name):
    rows = run(make_app(tmp_path), request("/doc " + name))
    assert rows[-2]["kind"] == "error"
