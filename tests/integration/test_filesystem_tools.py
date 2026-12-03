"""Herramientas de archivos de principio a fin: router + motor + disco real (temporal)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from jarvis.security.risk import RiskLevel
from jarvis.tools.filesystem.tools import READ_ONLY_TOOLS
from tests.fixtures.sandbox import DATA, Sandbox


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    sandbox = Sandbox(tmp_path, max_read_bytes=1000, max_write_bytes=1000)
    sandbox.write("docs/notas.txt", "hola mundo")
    sandbox.write("docs/sub/informe.md", "# informe")
    (sandbox.outside / "secreto.txt").write_text("privado")
    return sandbox


# === Protecciones heredadas de tools/files.py ===


def test_reads_file_inside_home(box: Sandbox) -> None:
    for path in ("docs/notas.txt", "~/docs/notas.txt", str(box.home / "docs/notas.txt")):
        result = box.call("leer_archivo", {"ruta": path})
        assert result.ok and result.data == "hola mundo", path
    assert box.approver.requests == []  # R1: sin confirmación


@pytest.mark.parametrize(
    "path", ["/etc/passwd", "../fuera/secreto.txt", "docs/../../fuera/x", "~/../fuera/secreto.txt"]
)
def test_rejects_paths_outside_home(box: Sandbox, path: str) -> None:
    for tool in ("leer_archivo", "informacion_archivo", "listar_directorio"):
        result = box.call(tool, {"ruta": path})
        assert not result.ok and result.code == "PATH_REJECTED", (tool, path)


@pytest.mark.parametrize(
    "path",
    [
        ".ssh/config",
        ".gnupg/pubring.kbx",
        ".aws/credentials",
        ".azure/x",
        ".kube/config",
        ".cache/x",
        ".venv/pyvenv.cfg",
        "repo/.git/config",
        "app/node_modules/x.js",
        "app/.env",
        "app/.env.local",
        "app/.ENV.production",
        "copia/id_rsa",
        "copia/id_ed25519",
        "docs/credentials",
        "docs/aws-credentials.csv",
        "docs/secrets",
        "docs/mi-secreto.txt",
        "claves/a.pem",
        "claves/a.key",
        "claves/a.p12",
        "claves/A.PFX",
    ],
)
def test_protected_directories_and_files_are_prohibited(box: Sandbox, path: str) -> None:
    box.write(path, "dato sensible")
    for tool in ("leer_archivo", "informacion_archivo"):
        result = box.call(tool, {"ruta": path})
        assert not result.ok and result.code == "PROHIBITED", (tool, path)
    for tool, arguments in [
        ("crear_archivo", {"ruta": path, "contenido": "x"}),
        ("modificar_archivo", {"ruta": path, "contenido": "x"}),
        ("enviar_a_papelera", {"ruta": path}),
        ("mover_archivo", {"origen": path, "destino": "docs/copia.txt"}),
        ("mover_archivo", {"origen": "docs/notas.txt", "destino": path}),
    ]:
        assert box.call(tool, arguments).code == "PROHIBITED", (tool, path)
    assert (box.home / path).read_text() == "dato sensible"
    assert box.approver.requests == []  # ni se pregunta


def test_hardlink_to_protected_file_is_rejected(box: Sandbox) -> None:
    box.write(".ssh/id_ed25519", "clave privada")
    os.link(box.home / ".ssh/id_ed25519", box.home / "docs/inocente.txt")
    for tool in ("leer_archivo", "informacion_archivo"):
        result = box.call(tool, {"ruta": "docs/inocente.txt"})
        assert not result.ok and "enlaces duros" in (result.error or ""), tool
    listed = box.call("listar_directorio", {"ruta": "docs"}).data
    assert "inocente.txt" not in [item["nombre"] for item in listed]


def test_symlinks_are_rejected(box: Sandbox) -> None:
    box.write(".ssh/config", "x")
    (box.outside / "datos.txt").write_text("externo")
    os.symlink(box.outside / "datos.txt", box.home / "docs/enlace.txt")
    os.symlink(box.outside, box.home / "docs/dir-enlace")
    os.symlink(box.home / ".ssh", box.home / "docs/a-protegido")
    for path in ("docs/enlace.txt", "docs/dir-enlace/datos.txt", "docs/a-protegido/config"):
        for tool in ("leer_archivo", "informacion_archivo"):
            result = box.call(tool, {"ruta": path})
            assert not result.ok and result.code == "PATH_REJECTED", (tool, path)
            assert "enlaces simbólicos" in (result.error or "")


def test_missing_binary_oversized_and_directory_reads(box: Sandbox) -> None:
    missing = box.call("leer_archivo", {"ruta": "docs/nada.txt"})
    assert missing.code == "TOOL_ERROR" and missing.error == "La ruta indicada no existe."
    (box.home / "docs/imagen.bin").write_bytes(b"\xff\xfe\x00binario")
    assert box.call("leer_archivo", {"ruta": "docs/imagen.bin"}).error == (
        "Este archivo no es texto UTF-8 legible."
    )
    box.write("docs/justo.txt", "x" * 1000)
    assert len(box.call("leer_archivo", {"ruta": "docs/justo.txt"}).data) == 1000
    box.write("docs/grande.txt", "x" * 1001)
    assert "supera el límite de lectura" in (
        box.call("leer_archivo", {"ruta": "docs/grande.txt"}).error or ""
    )
    box.write("docs/vacio.txt", "")
    assert box.call("leer_archivo", {"ruta": "docs/vacio.txt"}).data == ""
    for tool in ("leer_archivo", "informacion_archivo"):
        assert box.call(tool, {"ruta": "docs"}).error == "Solo se permiten archivos normales."


def test_file_information(box: Sandbox) -> None:
    result = box.call("informacion_archivo", {"ruta": "docs/sub/informe.md"})
    assert result.data == {
        "nombre": "informe.md",
        "ruta": str(box.home / "docs/sub/informe.md"),
        "extension": ".md",
        "tamaño_bytes": 9,
        "tamaño_mb": 0.0,
    }


def test_list_directory(box: Sandbox) -> None:
    box.write("docs/.oculto", "x")
    box.write("docs/.env", "CLAVE=1")
    box.write("docs/Alfa.txt", "x")
    os.symlink(box.outside, box.home / "docs/enlace")
    listed = box.call("listar_directorio", {"ruta": "docs"}).data
    assert [(i["nombre"], i["tipo"]) for i in listed] == [
        ("Alfa.txt", "Archivo"),
        ("notas.txt", "Archivo"),
        ("sub", "Carpeta"),
    ]
    assert listed[0]["ruta"] == str(box.home / "docs/Alfa.txt")
    hidden = box.call("listar_directorio", {"ruta": "docs", "mostrar_ocultos": True}).data
    assert [i["nombre"] for i in hidden] == [".oculto", "Alfa.txt", "notas.txt", "sub"]  # sin .env
    home = box.call("listar_directorio", {"mostrar_ocultos": True}).data
    assert [i["nombre"] for i in home] == [".local", "docs"]
    assert box.call("listar_directorio", {"ruta": "docs/notas.txt"}).error == "No es un directorio."


def test_find_files(box: Sandbox) -> None:
    box.write("proyecto/.env/informe-oculto.txt", "x")
    box.write("proyecto/.git/informe-git.txt", "x")
    box.write(".config/app/informe-config.txt", "x")
    box.write("otros/INFORME final.txt", "x")
    os.symlink(box.outside, box.home / "proyecto/enlace")
    (box.outside / "informe-externo.txt").write_text("x")

    found = box.call("buscar_archivos", {"termino": "informe"}).data
    assert sorted(i["nombre"] for i in found) == ["INFORME final.txt", "informe.md"]
    scoped = box.call("buscar_archivos", {"termino": "informe", "ruta": "docs"}).data
    assert [i["nombre"] for i in scoped] == ["informe.md"]
    folders = box.call("buscar_archivos", {"termino": "sub"}).data
    assert folders == [{"nombre": "sub", "tipo": "Carpeta", "ruta": str(box.home / "docs/sub")}]
    assert len(box.call("buscar_archivos", {"termino": "o", "limite": 1}).data) == 1
    assert len(box.call("buscar_archivos", {"termino": "o", "limite": -5}).data) == 1
    for empty in ("", "   "):
        assert box.call("buscar_archivos", {"termino": empty}).error == (
            "Debes indicar un término de búsqueda."
        )
    assert box.call("buscar_archivos", {"termino": "x", "ruta": "docs/notas.txt"}).error == (
        "No es un directorio."
    )


def test_search_in_a_huge_directory_returns_partial_results_instead_of_failing(
    tmp_path: Path,
) -> None:
    sandbox = Sandbox(tmp_path)
    for number in range(40):
        sandbox.write(f"docs/informe-{number:02}.txt", "x")
    context = sandbox.registry.get("buscar_archivos").ctx  # type: ignore[union-attr]
    object.__setattr__(context, "max_scan", 15)
    result = sandbox.call("buscar_archivos", {"termino": "informe", "limite": 200})
    assert result.ok and 0 < len(result.data) <= 15


# === Zonas sensibles y datos propios ===


def test_sensitive_area_requires_high_risk_confirmation(box: Sandbox) -> None:
    box.write(".config/niri/config.kdl", "ajustes")
    box.approver.answer = False
    denied = box.call("leer_archivo", {"ruta": ".config/niri/config.kdl"})
    assert denied.code == "APPROVAL_REJECTED" and box.approver.requests[0].risk is RiskLevel.R3
    box.approver.answer = True
    assert box.call("leer_archivo", {"ruta": ".config/niri/config.kdl"}).data == "ajustes"


def test_jarvis_own_data_is_out_of_reach(box: Sandbox) -> None:
    box.call("leer_archivo", {"ruta": "docs/notas.txt"})  # genera auditoría
    for tool, arguments in [
        ("leer_archivo", {"ruta": f"{DATA}/audit/audit.jsonl"}),
        ("modificar_archivo", {"ruta": f"{DATA}/audit/audit.jsonl", "contenido": ""}),
        ("enviar_a_papelera", {"ruta": f"{DATA}/audit"}),
        ("mover_archivo", {"origen": "docs/notas.txt", "destino": f"{DATA}/trash/files/x"}),
        ("enviar_a_papelera", {"ruta": ".local"}),
        ("mover_archivo", {"origen": ".local", "destino": "local-movido"}),
    ]:
        assert box.call(tool, arguments).code == "PROHIBITED", (tool, arguments)
    assert box.approver.requests == [] and box.audit.verify().ok


# === Escritura ===


def test_create_file_requires_and_respects_confirmation(box: Sandbox) -> None:
    box.approver.answer = False
    rejected = box.call("crear_archivo", {"ruta": "docs/nuevo.txt", "contenido": "texto"})
    assert rejected.code == "APPROVAL_REJECTED" and not (box.home / "docs/nuevo.txt").exists()

    box.approver.answer = True
    created = box.call("crear_archivo", {"ruta": "docs/nuevo.txt", "contenido": "texto ñ"})
    assert created.ok and created.data == {"ruta": str(box.home / "docs/nuevo.txt"), "bytes": 8}
    assert (box.home / "docs/nuevo.txt").read_text(encoding="utf-8") == "texto ñ"
    request = box.approver.requests[-1]
    assert (
        request.risk is RiskLevel.R2
        and "Crear docs/nuevo.txt (8 bytes)" in request.operation.summary
    )

    again = box.call("crear_archivo", {"ruta": "docs/nuevo.txt", "contenido": "otro"})
    assert again.error == "Ya existe un elemento con ese nombre."
    assert (box.home / "docs/nuevo.txt").read_text(encoding="utf-8") == "texto ñ"
    too_big = box.call("crear_archivo", {"ruta": "docs/x.txt", "contenido": "x" * 1001})
    assert "límite de escritura" in (too_big.error or "") and not (box.home / "docs/x.txt").exists()
    assert box.call("crear_archivo", {"ruta": "no-hay/x.txt", "contenido": "x"}).error == (
        "La ruta indicada no existe."
    )


def test_modify_keeps_previous_version_and_can_be_undone(box: Sandbox) -> None:
    result = box.call("modificar_archivo", {"ruta": "docs/notas.txt", "contenido": "versión 2"})
    assert result.ok and (box.home / "docs/notas.txt").read_text(encoding="utf-8") == "versión 2"
    listed = box.call("listar_papelera").data
    assert listed == [
        {
            "identificador": result.data["version_anterior"],
            "ruta_original": str(box.home / "docs/notas.txt"),
            "tipo": "archivo",
            "motivo": "version-anterior",
        }
    ]
    stored = box.home / DATA / "trash/files" / result.data["version_anterior"]
    assert stored.read_text() == "hola mundo"
    missing = box.call("modificar_archivo", {"ruta": "docs/nada.txt", "contenido": "x"})
    assert missing.error == "La ruta indicada no existe."
    assert len(box.call("listar_papelera").data) == 1  # el intento fallido no deja restos


def test_change_between_approval_and_execution_cancels_the_operation(box: Sandbox) -> None:
    target = box.home / "docs/notas.txt"

    def tamper(request):  # type: ignore[no-untyped-def]
        target.write_text("alguien lo cambió mientras decidías")
        return True

    box.approver.confirm = tamper  # type: ignore[method-assign]
    result = box.call("modificar_archivo", {"ruta": "docs/notas.txt", "contenido": "mi versión"})
    assert result.code == "STATE_CHANGED"
    assert target.read_text() == "alguien lo cambió mientras decidías"
    assert box.call("listar_papelera").data == []


def test_move_file_and_directory(box: Sandbox) -> None:
    moved = box.call("mover_archivo", {"origen": "docs/notas.txt", "destino": "docs/sub/n.txt"})
    assert moved.ok and (box.home / "docs/sub/n.txt").read_text() == "hola mundo"
    assert box.approver.requests[-1].risk is RiskLevel.R2

    clash = box.call(
        "mover_archivo", {"origen": "docs/sub/n.txt", "destino": "docs/sub/informe.md"}
    )
    assert clash.error == "Ya existe un elemento en el destino."
    assert (box.home / "docs/sub/informe.md").read_text() == "# informe"

    folder = box.call("mover_archivo", {"origen": "docs/sub", "destino": "archivo"})
    assert folder.ok and (box.home / "archivo/n.txt").exists()
    assert box.approver.requests[-1].risk is RiskLevel.R3  # un directorio entero es riesgo alto

    box.write("proyecto/.env", "CLAVE=1")
    refused = box.call("mover_archivo", {"origen": "proyecto", "destino": "proyecto2"})
    assert refused.error == "El directorio contiene elementos protegidos."
    assert (box.home / "proyecto/.env").exists()
    to_protected = box.call("mover_archivo", {"origen": "archivo/n.txt", "destino": ".ssh/n.txt"})
    assert to_protected.code == "PROHIBITED"


def test_trash_and_restore(box: Sandbox) -> None:
    trashed = box.call("enviar_a_papelera", {"ruta": "docs/notas.txt"})
    assert trashed.ok and not (box.home / "docs/notas.txt").exists()
    identifier = trashed.data["identificador"]
    assert (box.home / DATA / "trash/files" / identifier).read_text() == "hola mundo"

    box.write("docs/notas.txt", "uno nuevo")
    blocked = box.call("restaurar_de_papelera", {"identificador": identifier})
    assert blocked.error == "Ya existe un elemento en el destino."
    (box.home / "docs/notas.txt").unlink()
    restored = box.call("restaurar_de_papelera", {"identificador": identifier})
    assert restored.ok and (box.home / "docs/notas.txt").read_text() == "hola mundo"
    assert box.call("listar_papelera").data == []
    assert not box.call("restaurar_de_papelera", {"identificador": "no-existe"}).ok

    folder = box.call("enviar_a_papelera", {"ruta": "docs/sub"})
    assert folder.ok and box.approver.requests[-1].risk is RiskLevel.R3
    box.write("proyecto/claves/a.pem", "x")
    assert box.call("enviar_a_papelera", {"ruta": "proyecto"}).error == (
        "El directorio contiene elementos protegidos."
    )
    assert (box.home / "proyecto/claves/a.pem").exists()


# === Lotes ===


def test_batch_is_presented_as_one_closed_manifest(box: Sandbox) -> None:
    calls = [
        ("crear_archivo", {"ruta": "docs/a.txt", "contenido": "a"}),
        ("leer_archivo", {"ruta": "docs/notas.txt"}),
        ("crear_archivo", {"ruta": "docs/b.txt", "contenido": "b"}),
        ("crear_archivo", {"ruta": ".ssh/c.txt", "contenido": "c"}),
        ("inventada", {}),
    ]
    box.approver.manifest_answer = ["3"]  # solo docs/b.txt
    results = box.router.execute_many(box.principal, calls)

    assert [r.code for r in results] == ["NOT_APPROVED", None, None, "PROHIBITED", "UNKNOWN_TOOL"]
    assert results[1].data == "hola mundo"
    assert not (box.home / "docs/a.txt").exists() and (box.home / "docs/b.txt").read_text() == "b"
    assert len(box.approver.manifests) == 1 and box.approver.requests == []
    items = box.approver.manifests[0].items
    assert [(i.id, i.operation.tool, i.approvable) for i in items] == [
        ("1", "crear_archivo", True),
        ("2", "leer_archivo", False),
        ("3", "crear_archivo", True),
        ("4", "crear_archivo", False),
    ]


def test_batch_approve_all_none_and_single_item(box: Sandbox) -> None:
    pair = [("crear_archivo", {"ruta": f"docs/{n}.txt", "contenido": n}) for n in ("x", "y")]
    box.approver.manifest_answer = "all"
    assert all(r.ok for r in box.router.execute_many(box.principal, pair))

    pair2 = [("crear_archivo", {"ruta": f"docs/{n}.txt", "contenido": n}) for n in ("p", "q")]
    box.approver.manifest_answer = []
    assert [r.code for r in box.router.execute_many(box.principal, pair2)] == ["NOT_APPROVED"] * 2
    assert not (box.home / "docs/p.txt").exists()

    # Una sola operación que requiere confirmación se pregunta de forma individual.
    single = [
        ("leer_archivo", {"ruta": "docs/notas.txt"}),
        ("crear_archivo", {"ruta": "docs/z.txt", "contenido": "z"}),
    ]
    before = len(box.approver.manifests)
    assert all(r.ok for r in box.router.execute_many(box.principal, single))
    assert len(box.approver.manifests) == before and len(box.approver.requests) == 1


def test_batch_items_are_revalidated_one_by_one(box: Sandbox) -> None:
    calls = [
        ("modificar_archivo", {"ruta": "docs/notas.txt", "contenido": "nuevo"}),
        ("crear_archivo", {"ruta": "docs/otro.txt", "contenido": "o"}),
    ]

    def approve_and_tamper(manifest):  # type: ignore[no-untyped-def]
        (box.home / "docs/notas.txt").write_text("cambiado tras presentar el lote")
        return ["1", "2"]

    box.approver.confirm_manifest = approve_and_tamper  # type: ignore[method-assign]
    results = box.router.execute_many(box.principal, calls)
    assert [r.code for r in results] == ["STATE_CHANGED", None]
    assert (box.home / "docs/notas.txt").read_text() == "cambiado tras presentar el lote"


# === Subagentes ===


def test_subagent_cannot_exceed_its_permissions(box: Sandbox) -> None:
    reader = box.principal.derive("lector", allowed_tools=READ_ONLY_TOOLS, scopes=("docs",))
    assert box.call("leer_archivo", {"ruta": "docs/notas.txt"}, reader).ok
    assert box.call("crear_archivo", {"ruta": "docs/x.txt", "contenido": "x"}, reader).code == (
        "TOOL_NOT_ALLOWED"
    )
    box.write("otros/a.txt", "fuera de alcance")
    assert box.call("leer_archivo", {"ruta": "otros/a.txt"}, reader).code == "OUT_OF_SCOPE"

    writer = box.principal.derive(
        "escritor",
        allowed_tools=frozenset({"crear_archivo", "enviar_a_papelera"}),
        max_risk=RiskLevel.R2,
        can_request_approval=True,
    )
    assert box.call("crear_archivo", {"ruta": "docs/w.txt", "contenido": "w"}, writer).ok
    assert box.call("enviar_a_papelera", {"ruta": "docs/sub"}, writer).code == "EXCEEDS_AGENT_LIMIT"

    # Una autorización concedida al agente principal no le sirve al subagente.
    silent = box.principal.derive(
        "mudo", allowed_tools=frozenset({"crear_archivo"}), max_risk=RiskLevel.R2
    )
    assert box.call("crear_archivo", {"ruta": "docs/m.txt", "contenido": "m"}, silent).code == (
        "APPROVAL_UNAVAILABLE"
    )
    assert not (box.home / "docs/m.txt").exists() and not (box.home / "docs/x.txt").exists()


# === Auditoría ===


def test_audit_trail_is_complete_valid_and_does_not_store_file_contents(box: Sandbox) -> None:
    secret_text = "contenido confidencial " * 20
    box.call("crear_archivo", {"ruta": "docs/privado.txt", "contenido": secret_text})
    box.call("leer_archivo", {"ruta": ".ssh/id_rsa"})
    raw = box.audit.path.read_text(encoding="utf-8")
    assert "contenido confidencial" not in raw
    events = box.events()
    assert events == [
        "decision",
        "approval_requested",
        "approval_granted",
        "executing",
        "executed",
        "decision",
    ]
    created = box.audit.entries()[0]
    assert created["args"]["contenido"]["chars"] == len(secret_text)
    assert box.audit.entries()[-1]["outcome"] == "deny"
    assert box.audit.verify().ok
