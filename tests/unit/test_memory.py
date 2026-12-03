"""Pruebas de la capa de memoria: almacenamiento, administrador e importación."""

from __future__ import annotations

import json
import multiprocessing
import os
import stat
from pathlib import Path
from unittest.mock import patch

import pytest

from jarvis.core.exceptions import MemoryCorruptionError, MemoryStoreError, MemoryValidationError
from jarvis.memory.manager import MemoryManager
from jarvis.memory.models import MemoryRecord, Message
from jarvis.memory.storage import JsonFileStorage


@pytest.fixture
def manager(tmp_path: Path) -> MemoryManager:
    return MemoryManager(tmp_path / "datos/recuerdos.json", tmp_path / "datos/historial.json")


# --- almacenamiento ---------------------------------------------------------


def test_storage_roundtrip_and_permissions(tmp_path: Path) -> None:
    storage = JsonFileStorage(tmp_path / "d/x.json", schema="prueba")
    assert storage.read() is None
    storage.write({"a": ["ñ", 1]})
    assert storage.read() == {"a": ["ñ", 1]}
    assert stat.S_IMODE(storage.path.stat().st_mode) == 0o600
    assert stat.S_IMODE(storage.path.parent.stat().st_mode) == 0o700


def test_failed_write_keeps_previous_content_and_leaves_no_temp(tmp_path: Path) -> None:
    storage = JsonFileStorage(tmp_path / "x.json", schema="prueba")
    storage.write(["anterior"])
    with (
        patch("jarvis.memory.storage.os.replace", side_effect=OSError("disco lleno")),
        pytest.raises(MemoryStoreError),
    ):
        storage.write(["nuevo"])
    assert storage.read() == ["anterior"]
    assert [p.name for p in tmp_path.iterdir()] == ["x.json"]


@pytest.mark.parametrize(
    "content",
    [
        "{no es json",
        json.dumps(["lista"]),
        json.dumps({"schema": "otro", "version": 1, "data": [], "checksum": "x"}),
        json.dumps({"schema": "prueba", "version": 2, "data": [], "checksum": "x"}),
        json.dumps({"schema": "prueba", "version": 1, "data": ["a"], "checksum": "mal"}),
    ],
)
def test_corrupted_or_foreign_files_are_detected(tmp_path: Path, content: str) -> None:
    path = tmp_path / "x.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(MemoryCorruptionError):
        JsonFileStorage(path, schema="prueba").read()


def test_tampered_data_fails_checksum(tmp_path: Path) -> None:
    storage = JsonFileStorage(tmp_path / "x.json", schema="prueba")
    storage.write(["original"])
    document = json.loads(storage.path.read_text())
    document["data"] = ["manipulado"]
    storage.path.write_text(json.dumps(document))
    with pytest.raises(MemoryCorruptionError, match="integridad"):
        storage.read()


def _append_many(path: str, start: int) -> None:
    storage = JsonFileStorage(Path(path), schema="prueba")
    for number in range(start, start + 25):
        with storage.transaction():
            storage.write([*(storage.read() or []), number])


def test_concurrent_processes_do_not_lose_updates(tmp_path: Path) -> None:
    path = tmp_path / "x.json"
    context = multiprocessing.get_context("fork")
    workers = [context.Process(target=_append_many, args=(str(path), n * 100)) for n in range(4)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(30)
        assert worker.exitcode == 0
    data = JsonFileStorage(path, schema="prueba").read()
    assert sorted(data) == sorted(n * 100 + i for n in range(4) for i in range(25))


# --- recuerdos ----------------------------------------------------------------


def test_remember_recall_forget(manager: MemoryManager) -> None:
    first = manager.remember("  Mi cumpleaños es en mayo  ")
    assert first.text == "Mi cumpleaños es en mayo"
    assert manager.remember("Mi cumpleaños es en mayo") == first  # sin duplicados
    second = manager.remember("Prefiero respuestas cortas")
    assert [r.text for r in manager.recall()] == [first.text, second.text]
    assert manager.forget(first.id) is True
    assert manager.forget(first.id) is False
    assert [r.id for r in manager.recall()] == [second.id]
    manager.forget_all()
    assert manager.recall() == []


@pytest.mark.parametrize("text", ["", "   ", "x" * 2001, "a\x00b", None, 3])
def test_invalid_memories_are_rejected(manager: MemoryManager, text: object) -> None:
    with pytest.raises(MemoryValidationError):
        manager.remember(text)  # type: ignore[arg-type]
    assert manager.recall() == []


# --- historial ------------------------------------------------------------------


def test_history_is_trimmed_and_kept_separate_from_memories(tmp_path: Path) -> None:
    manager = MemoryManager(tmp_path / "r.json", tmp_path / "h.json", max_history_messages=4)
    manager.remember("dato")
    for number in range(5):
        manager.append_exchange(f"pregunta {number}", f"respuesta {number}")
    assert [m.content for m in manager.history()] == [
        "pregunta 3",
        "respuesta 3",
        "pregunta 4",
        "respuesta 4",
    ]
    manager.clear_history()
    assert manager.history() == []
    assert [r.text for r in manager.recall()] == ["dato"]  # /nuevo conserva los recuerdos
    assert "pregunta" not in (tmp_path / "r.json").read_text()


def test_only_user_and_assistant_roles_are_stored() -> None:
    with pytest.raises(MemoryValidationError):
        Message("tool", "resultado")
    with pytest.raises(MemoryValidationError):
        Message.from_dict({"role": "user", "content": "x", "extra": 1})
    with pytest.raises(MemoryValidationError):
        MemoryRecord.from_dict({"id": "a", "text": "b"})


def test_damaged_file_is_set_aside_not_overwritten(tmp_path: Path) -> None:
    seen: list[tuple[Path, Path | None]] = []
    manager = MemoryManager(
        tmp_path / "r.json",
        tmp_path / "h.json",
        on_corruption=lambda path, moved: seen.append((path, moved)),
    )
    (tmp_path / "r.json").write_text("{dañado", encoding="utf-8")
    assert manager.recall() == []
    assert len(seen) == 1 and seen[0][1] is not None
    assert seen[0][1].read_text(encoding="utf-8") == "{dañado"  # el original se conserva
    manager.remember("nuevo")
    assert [r.text for r in manager.recall()] == ["nuevo"]


# --- importación de memoria.json ---------------------------------------------------


def test_legacy_file_is_imported_once_and_left_untouched(
    tmp_path: Path, manager: MemoryManager
) -> None:
    legacy = tmp_path / "memoria.json"
    original = json.dumps(
        {
            "recuerdos": ["uno", "dos", "uno", "  "],
            "historial": [
                {"role": "user", "content": "hola"},
                {"role": "assistant", "content": "Buenos días, Señor."},
            ],
        },
        ensure_ascii=False,
    )
    legacy.write_text(original, encoding="utf-8")
    before = os.stat(legacy).st_mtime_ns

    result = manager.import_legacy(legacy)
    assert result is not None and (result.memories, result.messages) == (2, 2)
    assert [r.text for r in manager.recall()] == ["uno", "dos"]
    assert {r.source for r in manager.recall()} == {"memoria.json"}
    assert [m.content for m in manager.history()] == ["hola", "Buenos días, Señor."]
    assert legacy.read_text(encoding="utf-8") == original
    assert os.stat(legacy).st_mtime_ns == before
    assert manager.import_legacy(legacy) is None  # no se repite


@pytest.mark.parametrize(
    "content",
    [
        "{roto",
        "[]",
        '{"recuerdos": "x", "historial": []}',
        '{"recuerdos": [1], "historial": []}',
        '{"recuerdos": [], "historial": [{"role": "system", "content": "x"}]}',
        '{"recuerdos": [], "historial": ["x"]}',
    ],
)
def test_invalid_legacy_file_is_not_imported(
    tmp_path: Path, manager: MemoryManager, content: str
) -> None:
    legacy = tmp_path / "memoria.json"
    legacy.write_text(content, encoding="utf-8")
    assert manager.import_legacy(legacy) is None
    assert manager.import_legacy(tmp_path / "no-existe.json") is None
    assert manager.recall() == [] and manager.history() == []
    assert legacy.read_text(encoding="utf-8") == content
