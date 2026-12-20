"""Prueba opcional del panel con PySide6, sin Quickshell, Ollama ni dispositivos."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QObject, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

repo = Path(__file__).resolve().parents[1]
app = QGuiApplication([])
view = QQuickView()
view.setColor(Qt.transparent)
view.setSource(QUrl.fromLocalFile(str(repo / "integracion/quickshell/PanelJarvis.qml")))
panel = view.rootObject()
assert panel, view.errors()
view.show()
edit = panel.findChild(QObject, "consulta")
assert edit
sent = []
dismissed = []
panel.dispatch.connect(sent.append)
panel.dismiss.connect(lambda: dismissed.append(True))


def receive(row):
    panel.receive(json.dumps(row))
    QTest.qWait(35)


def shot(name):
    if dest := os.getenv("JARVIS_CAPTURAS_QT"):
        QTest.qWait(140)
        assert view.grabWindow().save(str(Path(dest) / f"{name}.png"))


with tempfile.TemporaryDirectory() as data:
    with subprocess.Popen(
        [str(repo / "integracion/bin/jarvis-lanzar"), "--panel"],
        env={**os.environ, "JARVIS_DATA_DIR": data},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    ) as child:
        try:
            first = json.loads(child.stdout.readline())
            assert first["kind"] == "ready"
            receive(first)
            shot("inicio")
            for text in ("Friday", "/lab eventos 110101", "/olvida"):
                edit.setProperty("text", text)
                QTest.keyClick(view, Qt.Key_Return)
                assert sent and json.loads(sent[0])["text"] == text
                child.stdin.write(sent.pop(0))
                child.stdin.flush()
                while True:
                    row = json.loads(child.stdout.readline())
                    receive(row)
                    assert row["kind"] != "error", row
                    if text == "Friday" and row["kind"] == "delta":
                        assert "Aquí estoy" in row["text"]
                    if row["kind"] == "message":
                        assert "62,5 %" in row["text"]
                    if row["kind"] == "confirm":
                        assert panel.property("challenge") == "confirm"
                        panel.reply(True)
                        child.stdin.write(sent.pop(0))
                        child.stdin.flush()
                    if row["kind"] == "done":
                        break
                assert not panel.property("busy")
                if text == "Friday":
                    shot("Friday")
                if text.startswith("/lab"):
                    shot("prediccion")
            QTest.keyClick(view, Qt.Key_Escape)
            assert dismissed
        finally:
            child.stdin.close()
            child.wait(timeout=5)
view.close()
print("Qt y el motor respondieron. Predicción, cancelación y Escape correctos.")
