"""Servidor HTTP local que imita el endpoint ``/api/chat`` de Ollama.

Permite probar :class:`jarvis.ai.model_client.OllamaClient` de extremo a
extremo (biblioteca ``ollama`` real, HTTP real, streaming real) sin Ollama.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class FakeOllama:
    """Guion de respuestas y registro de peticiones recibidas."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        # Cada elemento es el guion de una petición: lista de fragmentos (dict),
        # o una tupla ("status", código, cuerpo) / ("sleep", segundos) / ("drop",).
        self.script: list[list[Any]] = []
        self.host = ""

    def reply(self, *steps: Any) -> None:
        self.script.append(list(steps))


def chunk(content: str = "", *, done: bool = False, tool_calls: list[Any] | None = None) -> dict:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {
        "model": "falso",
        "created_at": "2026-01-01T00:00:00Z",
        "message": message,
        "done": done,
    }


def tool_call(name: str, arguments: dict[str, Any]) -> dict:
    return {"function": {"name": name, "arguments": arguments}}


@contextmanager
def running_fake_ollama() -> Iterator[FakeOllama]:
    fake = FakeOllama()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:  # silencio en las pruebas
            pass

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            fake.requests.append({"path": self.path, **body})
            if self.path == "/api/show":
                self._json(200, {"details": {}, "model_info": {}})
                return
            steps = fake.script.pop(0) if fake.script else [chunk("", done=True)]
            first = steps[0]
            if isinstance(first, tuple) and first[0] == "status":
                self._json(first[1], first[2])
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            for step in steps:
                if isinstance(step, tuple) and step[0] == "sleep":
                    time.sleep(step[1])
                elif isinstance(step, tuple) and step[0] == "drop":
                    self.wfile.flush()
                    self.connection.close()
                    return
                else:
                    self.wfile.write(json.dumps(step).encode() + b"\n")
                    self.wfile.flush()

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fake.host = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
