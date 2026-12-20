"""El CI básico no descarga modelos ni abre conexiones o sensores."""

import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from jarvis.lab import cli, identity, links, probability, senses, storage
from jarvis.main import main


def test_beta():
    prior = probability.Bernoulli()
    posterior = prior.update(1).update(0).update(1)
    assert posterior.p == 0.6
    assert prior.p == 0.5
    assert posterior.sd == pytest.approx(0.2)


def test_prequential():
    metrics = probability.evaluate([1, 1])
    assert metrics["brier"] == pytest.approx((0.25 + 1 / 9) / 2)
    assert metrics["brier_persistencia"] == 0.125
    assert metrics["siguiente"] == 0.75


def test_kalman_reference():
    state = probability.Trend(2, 3).predict(2, 0)
    assert (state.level, state.xx, state.xv, state.vv) == (8, 5, 2, 1)
    updated = state.correct(11, 1)
    assert updated.level == pytest.approx(10.5)
    assert updated.rate == 4
    assert updated.xx == pytest.approx(5 / 6)
    assert updated.exceedance(10.5) == 0.5


def test_forecast_ramp():
    metrics = probability.forecast(list(range(100)), 99)
    assert metrics["siguiente"] == pytest.approx(100, abs=0.01)
    assert metrics["rmse"] < metrics["rmse_persistencia"]


@pytest.mark.parametrize(
    "action",
    [
        lambda: probability.Bernoulli(0, 1),
        lambda: probability.evaluate([2]),
        lambda: probability.evaluate([]),
        lambda: probability.Trend(math.inf),
        lambda: probability.Trend(0, xv=10),
        lambda: probability.forecast([0], 2),
        lambda: probability.forecast([0, 1], math.nan),
        lambda: probability.forecast([0, 1], 1, dt=0),
        lambda: probability.forecast([0, 1], 1, q=-1),
        lambda: probability.forecast([0, 1], 1, variance=-1),
        lambda: probability.wilson(5, 2),
    ],
)
def test_reject_invalid(action):
    with pytest.raises(ValueError):
        action()


def test_sparse_validation():
    low, high = probability.wilson(0, 2)
    assert low == 0 and high > 0.6


def test_gallery_open_set():
    a = [1.0, 0.0]
    b = [0.0, 1.0]
    people = {"A": {"voz": a}, "B": {"voz": b}}
    assert identity.identify([3.0, 0.0], people, "voz").alias == "A"
    assert identity.identify([1.0, 1.0], people, "voz").reason == "ambiguo"
    assert identity.identify([-1.0, 0.0], people, "voz").reason == "desconocido"
    assert identity.identify(a, people, "cara").alias is None
    assert identity.template([a, a, a], "cara") == a
    with pytest.raises(ValueError):
        identity.template([a, a, b], "voz")


@pytest.mark.parametrize("x", [[], [0, 0], [math.inf], [math.nan]])
def test_invalid_vectors(x):
    with pytest.raises(ValueError):
        identity.unit(x)


def test_disagreement():
    a = identity.Match("A", 0.9, "")
    b = identity.Match("B", 0.9, "")
    assert "conflicto" in identity.agreement(a, b)
    assert "insuficiente" in identity.agreement(a, identity.Match(None, 0.2, ""))


def test_profile_privacy(tmp_path):
    root = storage.private(tmp_path)
    f = root / "perfiles.enc"
    password = "solo para pruebas"
    data = {"ejemplo_privado": {"voz": [1.0, 0.0]}}
    storage.write(f, password, data)
    assert f.stat().st_mode & 0o777 == 0o600
    assert b"ejemplo_privado" not in f.read_bytes()
    assert storage.read(f, password) == data
    with pytest.raises(ValueError):
        storage.read(f, "otra frase larga")
    f.write_bytes(f.read_bytes()[:-4] + b"0000")
    with pytest.raises(ValueError):
        storage.read(f, password)
    storage.write(f, password, {})
    assert not f.exists()


def test_lock(tmp_path):
    with storage.locked(tmp_path), pytest.raises(BlockingIOError), storage.locked(tmp_path):
        pass


def test_symlink(tmp_path):
    (tmp_path / "laboratorio").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        storage.private(tmp_path)


def test_bad_weights(tmp_path, monkeypatch):
    f = tmp_path / "voz.onnx"
    f.write_bytes(b"bad")
    with pytest.raises(ValueError):
        storage.model(tmp_path, "voz")

    class Fake:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def geturl(self):
            return "https://example.org"

        def read(self, n):
            return b"corrupt"

    monkeypatch.setattr(storage.urllib.request, "urlopen", lambda *a, **kw: Fake())
    with pytest.raises(ValueError):
        storage.model(tmp_path, "voz", True)
    assert f.read_bytes() == b"bad"


def test_camera_closes_on_failure(tmp_path, monkeypatch):
    released = []
    video = SimpleNamespace(
        isOpened=lambda: True, read=lambda: (False, None), release=lambda: released.append(1)
    )
    monkeypatch.setattr(
        senses.importlib,
        "import_module",
        lambda n: SimpleNamespace(VideoCapture=lambda *a: video, CAP_V4L2=1),
    )
    with pytest.raises(ValueError):
        senses.camera(tmp_path, 0)
    assert released == [1]


def test_mic_overflow(tmp_path, monkeypatch):
    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, frames):
            assert frames == 192000
            return [], True

    fake = SimpleNamespace(
        query_devices=lambda *a: {"default_samplerate": 48000}, InputStream=lambda **kw: Stream()
    )
    monkeypatch.setattr(senses.importlib, "import_module", lambda n: fake)
    with pytest.raises(ValueError, match="Pérdida"):
        senses.microphone(tmp_path, None)


def test_refuse_without_keyboard(monkeypatch):
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    with pytest.raises(ValueError):
        cli.confirm("acción")


def test_registration_atomic_and_local(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "confirm", lambda _: None)
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: "ejemplo de prueba")
    monkeypatch.setattr("builtins.input", lambda _: "")
    monkeypatch.setattr(storage, "model", lambda *_: "")
    monkeypatch.setattr(senses, "capture", lambda *a: [1.0, 0.0])
    assert cli.run(["registrar", "Alias"], tmp_path) == 0
    assert cli.run(["registrar", "Alias"], tmp_path) == 1
    assert cli.run(["reconocer"], tmp_path) == 0
    assert "ambas señales con Alias" in capsys.readouterr().out
    assert cli.run(["perfiles"], tmp_path) == 0
    assert cli.run(["borrar", "Alias"], tmp_path) == 0
    assert list((tmp_path / "laboratorio").iterdir()) == []

    def fail_audio(directory, kind, index):
        if kind == "voz":
            raise ValueError("Fallo simulado")
        return [1.0, 0.0]

    monkeypatch.setattr(senses, "capture", fail_audio)
    assert cli.run(["registrar", "Alias"], tmp_path) == 1
    assert list((tmp_path / "laboratorio").iterdir()) == []


UID = "c023c4b9-cfd7-49b1-8d87-8e071c28db83"
MAC = "01:23:45:67:89:AB"


def test_radio_commands(monkeypatch):
    commands = []

    def fake(*args):
        commands.append(args)
        if args[-1] == "show":
            return UID + ":802-11-wireless:Casa\nother:ethernet:Otro"
        if args[-1] == "--active":
            return UID
        if args[-1] == "Paired":
            return "Device " + MAC + " Prueba"
        return "  Connected: yes"

    monkeypatch.setattr(links, "run", fake)
    links.connect("wifi", UID)
    links.connect("bt", MAC.lower())
    assert ("nmcli", "--wait", "18", "connection", "up", "uuid", UID) in commands
    assert ("bluetoothctl", "--timeout", "18", "connect", MAC) in commands


@pytest.mark.parametrize(
    "kind,target",
    [("wifi", UID), ("wifi", "--help"), ("bt", MAC), ("bt", "; echo bad"), ("otro", "x")],
)
def test_no_unknown_connection(kind, target, monkeypatch):
    calls = []

    def fake(*args):
        calls.append(args)
        return ""

    monkeypatch.setattr(links, "run", fake)
    with pytest.raises(ValueError):
        links.connect(kind, target)
    assert all("up" not in c and "connect" not in c for c in calls)


def test_failed_verification(monkeypatch):
    monkeypatch.setattr(links, "run", lambda *a: "Device " + MAC + " Foo")
    with pytest.raises(ValueError, match="confirmó"):
        links.connect("bt", MAC)


def test_timeout(monkeypatch, tmp_path):
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("adaptor", 25)

    monkeypatch.setattr(links, "run", fail)
    assert cli.run(["bt"], tmp_path) == 1


def test_main_offline(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.setenv("JARVIS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    assert main(["--lab", "eventos", "101"]) == 0
    assert json.loads(capsys.readouterr().out)["siguiente"] == 0.6
    assert main(["--lab", "eventos", "x"]) == 1
    assert main(["--lab", "inexistente"]) == 2
    assert not list(tmp_path.iterdir())


def test_markov_alternating():
    result = probability.evaluate([0, 1] * 50)
    assert result["siguiente_markov"] == pytest.approx(1 / 51)
    assert result["brier_markov"] < result["brier"] < result["brier_persistencia"]


def test_markov_cold_start():
    result = probability.evaluate([1, 0])
    assert result["brier_markov"] == 0.25
    assert result["siguiente_markov"] == 0.5


def test_lab_does_not_load_chat(tmp_path: Path):
    command = """
import sys
from jarvis.main import main
assert main(["--lab", "tasa", "0", "9"]) == 0
assert "ollama" not in sys.modules
assert "cv2" not in sys.modules
assert "sherpa_onnx" not in sys.modules
"""
    subprocess.run(
        [cli.sys.executable, "-c", command],
        env={"HOME": str(tmp_path), "PYTHONPATH": str(Path("src").resolve())},
        check=True,
    )
