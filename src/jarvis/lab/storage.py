"""Modelos de solo lectura y perfiles cifrados fuera del repositorio."""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import stat
import tempfile
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import cast

from .identity import Gallery

MODELS = {
    "yunet": (
        "https://huggingface.co/opencv/face_detection_yunet/resolve/main/"
        "face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
        232589,
    ),
    "sface": (
        "https://huggingface.co/opencv/face_recognition_sface/resolve/main/"
        "face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
        38696353,
    ),
    "voz": (
        "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
        "3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx",
        "98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5",
        29596979,
    ),
}


def private(root: Path) -> Path:
    directory = root / "laboratorio"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    meta = directory.lstat()
    if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_mode & 0o077:
        raise ValueError("El directorio laboratorio debe ser propio, real y privado (0700).")
    return directory


@contextmanager
def locked(directory: Path) -> Iterator[None]:
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def atomic(path: Path, data: bytes) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def model(directory: Path, key: str, download: bool = False) -> str:
    return verified_file(directory / (key + ".onnx"), MODELS[key], download, "modelos")


def verified_file(path: Path, spec: tuple[str, str, int], download: bool, command: str) -> str:
    url, expected, size = spec
    key = path.name
    if path.is_symlink():
        raise ValueError("Enlace simbólico en el almacén de modelos.")
    if path.is_file():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == expected:
                return str(path)
    if not download:
        raise ValueError(f"Modelo {key} ausente o alterado. Ejecuta «{command}».")
    with urllib.request.urlopen(url, timeout=60) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("Se requiere HTTPS.")
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Descarga de {key} no verificada. No se instaló.")
    atomic(path, data)
    return str(path)


def crypt(password: str, salt: bytes, payload: bytes, *, decrypt: bool) -> bytes:
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    if len(password) < 12:
        raise ValueError("Utiliza una frase de al menos 12 caracteres.")
    key = Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode())
    box = Fernet(base64.urlsafe_b64encode(key))
    try:
        return box.decrypt(payload) if decrypt else box.encrypt(payload)
    except InvalidToken as exc:
        raise ValueError("Frase incorrecta o archivo alterado.") from exc


def read(path: Path, password: str) -> Gallery:
    if path.is_symlink():
        raise ValueError("Perfil enlazado rechazado.")
    if not path.exists():
        if len(password) < 12:
            raise ValueError("Utiliza al menos 12 caracteres.")
        return {}
    data = path.read_bytes()
    if not data.startswith(b"JLB1") or len(data) < 21:
        raise ValueError("Formato de perfiles inválido.")
    plain = crypt(password, data[4:20], data[20:], decrypt=True)
    return cast(Gallery, json.loads(plain))


def write(path: Path, password: str, people: Gallery) -> None:
    if not people:
        path.unlink(missing_ok=True)
        return
    salt = os.urandom(16)
    packed = json.dumps(people, allow_nan=False).encode()
    atomic(path, b"JLB1" + salt + crypt(password, salt, packed, decrypt=False))


def bundle(
    directory: Path,
    archive: tuple[str, str, int],
    prefix: str,
    members: dict[str, tuple[str, int]],
    download: bool,
    command: str,
) -> None:
    """Instala solo los archivos previstos de una distribución verificada."""
    import tarfile

    def valid() -> bool:
        for name, (digest, size) in members.items():
            file = directory / name
            if file.is_symlink():
                raise ValueError("Enlace simbólico en el almacén de modelos.")
            if not file.is_file() or file.stat().st_size != size:
                return False
            with file.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    return False
        return True

    if valid():
        return
    if not download:
        raise ValueError(f"Faltan archivos verificados. Ejecuta «friday --lab {command}».")
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        compressed = Path(tmp) / "model.tar.bz2"
        verified_file(compressed, archive, True, command)
        pending = {f"{prefix}/{name}": name for name in members}
        with tarfile.open(compressed, mode="r|bz2") as tar:
            for member in tar:
                name = pending.pop(member.name, None)
                if name is None:
                    continue
                digest, size = members[name]
                if not member.isfile() or member.size != size:
                    raise ValueError(f"Archivo inválido en la descarga de {name}.")
                source = tar.extractfile(member)
                if source is None:
                    raise ValueError(f"No se pudo leer {name}.")
                with source:
                    data = source.read(size + 1)
                if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError(f"No se verificó {name}.")
                atomic(Path(tmp) / name, data)
                if not pending:
                    break
        if pending:
            raise ValueError("La descarga está incompleta.")
        for name in members:
            (Path(tmp) / name).replace(directory / name)
