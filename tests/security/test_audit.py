"""Registro de auditoría encadenado."""

from __future__ import annotations

import json
import stat
import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from jarvis.core.exceptions import AuditError
from jarvis.security.audit import GENESIS, AuditLog


@pytest.fixture
def audit(tmp_path: Path) -> AuditLog:
    return AuditLog(tmp_path / "audit" / "audit.jsonl", clock=lambda: 1000.0)


def lines(audit: AuditLog) -> list[str]:
    return audit.path.read_text(encoding="utf-8").splitlines()


def test_entries_are_chained_and_file_is_private(audit: AuditLog) -> None:
    first = audit.record("decision", tool="leer_archivo", outcome="allow")
    second = audit.record("executed", tool="leer_archivo")
    entries = audit.entries()
    assert [e["seq"] for e in entries] == [1, 2]
    assert entries[0]["prev"] == GENESIS and entries[1]["prev"] == first
    assert entries[1]["hash"] == second and entries[0]["ts"] == 1000.0
    assert stat.S_IMODE(audit.path.stat().st_mode) == 0o600
    assert audit.verify().ok and audit.verify().entries == 2


def test_empty_or_missing_log_is_valid(audit: AuditLog) -> None:
    assert audit.entries() == []
    assert audit.verify() == type(audit.verify())(True, 0)


def test_modified_entry_is_detected(audit: AuditLog) -> None:
    for number in range(3):
        audit.record("decision", n=number, outcome="deny")
    rows = lines(audit)
    tampered = json.loads(rows[1])
    tampered["outcome"] = "allow"
    rows[1] = json.dumps(tampered)
    audit.path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    result = audit.verify()
    assert not result.ok and "entrada 2 modificada" in (result.error or "")


def test_deleted_and_reordered_entries_are_detected(audit: AuditLog) -> None:
    for number in range(4):
        audit.record("evento", n=number)
    rows = lines(audit)
    audit.path.write_text("\n".join([rows[0], rows[2], rows[3]]) + "\n", encoding="utf-8")
    assert not audit.verify().ok
    audit.path.write_text("\n".join([rows[1], rows[0], rows[2], rows[3]]) + "\n", encoding="utf-8")
    assert not audit.verify().ok
    audit.path.write_text(rows[0] + "\n{no es json\n", encoding="utf-8")
    assert not audit.verify().ok


def test_write_failure_raises(audit: AuditLog, tmp_path: Path) -> None:
    with (
        patch("jarvis.security.audit.os.fsync", side_effect=OSError("disco")),
        pytest.raises(AuditError),
    ):
        audit.record("evento")
    blocked = AuditLog(tmp_path / "fichero" / "audit.jsonl")
    (tmp_path / "fichero").write_text("no soy un directorio")
    with pytest.raises(AuditError):
        blocked.record("evento")


def test_concurrent_writers_keep_a_valid_chain(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"

    def worker(name: int) -> None:
        log = AuditLog(path)  # instancias distintas: se coordinan por flock
        for number in range(20):
            log.record("evento", worker=name, n=number)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    result = AuditLog(path).verify()
    assert result.ok and result.entries == 100
