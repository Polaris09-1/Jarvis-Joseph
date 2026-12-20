"""Solo conexiones ya conocidas por el equipo. No maneja contraseñas ni empareja."""

from __future__ import annotations

import os
import re
import subprocess
from uuid import UUID


def run(program: str, *args: str) -> str:
    if program not in ("nmcli", "bluetoothctl"):
        raise ValueError("Adaptador no admitido.")
    try:
        proc = subprocess.run(
            ["/usr/bin/" + program, *args],
            timeout=25,
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            env={**os.environ, "LC_ALL": "C", "NO_COLOR": "1"},
        )
    except FileNotFoundError as exc:
        raise ValueError(f"Falta {program} en /usr/bin.") from exc
    if proc.returncode:
        raise ValueError(f"Falló {program}. Comprueba servicio, radio y permisos.")
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", proc.stdout)


def wifi() -> dict[str, str]:
    lines = run("nmcli", "-t", "-f", "UUID,TYPE,NAME", "connection", "show")
    profiles = {}
    for line in lines.splitlines():
        parts = line.split(":", 2)
        if len(parts) == 3 and parts[1] in ("wifi", "802-11-wireless"):
            profiles[parts[0]] = parts[2]
    return profiles


def bluetooth() -> dict[str, str]:
    lines = run("bluetoothctl", "devices", "Paired")
    return {
        m[1].upper(): m[2]
        for m in re.finditer(r"^Device ((?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}) +(.*)$", lines, re.M)
    }


def connect(kind: str, address: str) -> None:
    if kind == "wifi":
        if str(UUID(address)) != address or address not in wifi():
            raise ValueError("Se requiere el UUID de un perfil Wi-Fi guardado.")
        run("nmcli", "--wait", "18", "connection", "up", "uuid", address)
        if address not in run("nmcli", "-g", "UUID", "connection", "show", "--active").splitlines():
            raise ValueError("NetworkManager no confirmó la conexión.")
    elif kind == "bt":
        address = address.upper()
        if (
            not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address)
            or address not in bluetooth()
        ):
            raise ValueError("Se requiere la MAC de un dispositivo ya emparejado.")
        run("bluetoothctl", "--timeout", "18", "connect", address)
        if not re.search(r"^\s*Connected: yes\s*$", run("bluetoothctl", "info", address), re.M):
            raise ValueError("BlueZ no confirmó la conexión.")
    else:
        raise ValueError("Conexión desconocida.")
