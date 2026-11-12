"""OllamaClient contra un servidor HTTP falso: biblioteca, red y streaming reales."""

from __future__ import annotations

import dataclasses
import socket
from collections.abc import Iterator

import pytest

from jarvis.ai.model_client import ChatChunk, OllamaClient, ToolCall
from jarvis.core.config import ModelSettings
from jarvis.core.exceptions import (
    ModelError,
    ModelNotFoundError,
    ModelStreamError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from tests.fixtures.fake_ollama import FakeOllama, chunk, running_fake_ollama, tool_call


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    with running_fake_ollama() as server:
        yield server


def settings(fake: FakeOllama, **changes: object) -> ModelSettings:
    base = ModelSettings(host=fake.host, model="prueba:1b", timeout_s=2.0, max_retries=0)
    return dataclasses.replace(base, **changes)  # type: ignore[arg-type]


def test_streams_content_and_sends_configured_parameters(fake: FakeOllama) -> None:
    fake.reply(chunk("Buenos "), chunk("días."), chunk("", done=True))
    client = OllamaClient(settings(fake, num_ctx=2048, keep_alive="5m", temperature=0.1))
    chunks = list(client.chat([{"role": "user", "content": "hola"}]))

    assert "".join(c.content for c in chunks) == "Buenos días."
    assert chunks[-1].done is True
    sent = fake.requests[0]
    assert sent["path"] == "/api/chat"
    assert sent["model"] == "prueba:1b"
    assert sent["stream"] is True and sent["think"] is False
    assert sent["keep_alive"] == "5m"
    assert sent["options"] == {"num_ctx": 2048, "temperature": 0.1}
    assert sent["messages"] == [{"role": "user", "content": "hola"}]
    assert not sent.get("tools")


def test_tool_calls_in_intermediate_chunks_are_reported(fake: FakeOllama) -> None:
    fake.reply(
        chunk("", tool_calls=[tool_call("leer_archivo", {"ruta": "notas.txt"})]),
        chunk("", done=True),
    )
    tools = [{"type": "function", "function": {"name": "leer_archivo", "parameters": {}}}]
    chunks = list(
        OllamaClient(settings(fake)).chat([{"role": "user", "content": "x"}], tools=tools)
    )

    assert chunks[0].tool_calls == (ToolCall("leer_archivo", {"ruta": "notas.txt"}),)
    assert chunks[-1].tool_calls == ()  # no basta con mirar el último fragmento
    assert fake.requests[0]["tools"][0]["function"]["name"] == "leer_archivo"


def test_missing_model_is_reported_as_not_found(fake: FakeOllama) -> None:
    fake.reply(("status", 404, {"error": "model 'prueba:1b' not found"}))
    with pytest.raises(ModelNotFoundError, match="prueba:1b"):
        list(OllamaClient(settings(fake)).chat([]))


def test_server_error_is_reported(fake: FakeOllama) -> None:
    fake.reply(("status", 500, {"error": "sin memoria"}))
    with pytest.raises(ModelError, match="sin memoria"):
        list(OllamaClient(settings(fake)).chat([]))


def test_slow_server_times_out(fake: FakeOllama) -> None:
    fake.reply(chunk("empieza"), ("sleep", 1.5), chunk("tarde", done=True))
    received: list[ChatChunk] = []
    with pytest.raises(ModelTimeoutError):
        for item in OllamaClient(settings(fake, timeout_s=0.3)).chat([]):
            received.append(item)
    assert [c.content for c in received] == ["empieza"]


def test_dropped_connection_mid_stream_is_not_retried(fake: FakeOllama) -> None:
    fake.reply(chunk("a medias"), ("drop",))
    fake.reply(chunk("no debería pedirse", done=True))
    received: list[str] = []
    with pytest.raises(ModelStreamError):
        for item in OllamaClient(settings(fake, max_retries=3)).chat([]):
            received.append(item.content)
    assert received == ["a medias"]
    assert len(fake.requests) == 1


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_unreachable_server_retries_then_fails() -> None:
    waits: list[float] = []
    config = ModelSettings(
        host=f"http://127.0.0.1:{_closed_port()}", max_retries=2, connect_timeout_s=0.5
    )
    client = OllamaClient(config, sleep=waits.append)
    with pytest.raises(ModelUnavailableError, match="no se pudo conectar"):
        list(client.chat([]))
    assert waits == [0.5, 1.0]
    with pytest.raises(ModelUnavailableError):
        client.check()


def test_retry_succeeds_when_server_comes_back() -> None:
    class Flaky:
        def __init__(self) -> None:
            self.calls = 0

        def chat(self, **request: object) -> Iterator[dict]:
            self.calls += 1
            if self.calls == 1:
                raise ConnectionError("rechazada")
            yield chunk("recuperado", done=True)

    flaky = Flaky()
    client = OllamaClient(ModelSettings(max_retries=1), client=flaky, sleep=lambda _: None)
    assert [c.content for c in client.chat([])] == ["recuperado"]
    assert flaky.calls == 2


def test_check_passes_when_server_and_model_are_available(fake: FakeOllama) -> None:
    OllamaClient(settings(fake)).check()
    assert fake.requests[-1]["path"] == "/api/show"
