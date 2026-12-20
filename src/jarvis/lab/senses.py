"""Adaptadores CPU opcionales. La cámara y el micrófono se abren por muestra."""

from __future__ import annotations

import importlib
import math
import multiprocessing as mp
from pathlib import Path
from typing import Any

from .identity import Vector, unit
from .storage import model


def face_features(frame: Any, directory: Path) -> Vector:
    cv = importlib.import_module("cv2")
    height, width = frame.shape[:2]
    detector = cv.FaceDetectorYN.create(model(directory, "yunet"), "", (width, height), 0.85)
    _, faces = detector.detect(frame)
    if faces is None or len(faces) != 1:
        raise ValueError("Debe aparecer un único rostro bien iluminado.")
    if min(faces[0][2:4]) < 80:
        raise ValueError("Acércate un poco a la cámara.")
    net = cv.FaceRecognizerSF.create(model(directory, "sface"), "")
    aligned = net.alignCrop(frame, faces[0])
    return unit(net.feature(aligned).ravel().tolist())


def camera(directory: Path, index: int) -> Vector:
    cv = importlib.import_module("cv2")
    camera = cv.VideoCapture(index, cv.CAP_V4L2)
    try:
        if not camera.isOpened():
            raise ValueError(f"No se puede abrir /dev/video{index}. Comprueba permisos y uso.")
        for _ in range(6):
            ok, frame = camera.read()
            if not ok or frame is None:
                raise ValueError("La cámara no entrega imágenes.")
    finally:
        camera.release()
    return face_features(frame, directory)


def voice_features(samples: Any, rate: int, directory: Path) -> Vector:
    np = importlib.import_module("numpy")
    sherpa = importlib.import_module("sherpa_onnx")
    wave = np.asarray(samples, dtype="float32").reshape(-1)
    if rate < 16000 or len(wave) < rate * 2 or not np.isfinite(wave).all():
        raise ValueError("Audio incompleto o frecuencia inferior a 16 kHz.")
    if math.sqrt(float(np.mean(wave**2))) < 0.003 or np.mean(np.abs(wave) >= 0.999) > 0.01:
        raise ValueError("Señal débil o saturada. Ajusta el micrófono.")
    config = sherpa.SpeakerEmbeddingExtractorConfig(
        model=model(directory, "voz"), num_threads=2, provider="cpu"
    )
    extractor = sherpa.SpeakerEmbeddingExtractor(config)
    stream = extractor.create_stream()
    stream.accept_waveform(sample_rate=rate, waveform=wave)
    stream.input_finished()
    if not extractor.is_ready(stream):
        raise ValueError("Falta voz utilizable.")
    return unit(extractor.compute(stream))


def record(index: int | None, seconds: int) -> tuple[Any, int]:
    sd = importlib.import_module("sounddevice")
    rate = int(sd.query_devices(index, "input")["default_samplerate"])
    if rate < 16000 or rate > 192000:
        raise ValueError("Selecciona una entrada de 16 a 192 kHz.")
    with sd.InputStream(device=index, samplerate=rate, channels=1, dtype="float32") as stream:
        samples, overflow = stream.read(seconds * rate)
    if overflow:
        raise ValueError("Pérdida de audio. Repite la toma.")
    return samples, rate


def microphone(directory: Path, index: int | None) -> Vector:
    samples, rate = record(index, 4)
    return voice_features(samples, rate, directory)


def _worker(sender: Any, directory: Path, kind: str, index: int | None) -> None:
    try:
        if kind == "nombre":
            from .call_name import listen

            sender.send(listen(directory))
            return
        value = camera(directory, index or 0) if kind == "cara" else microphone(directory, index)
        sender.send(value)
    except ValueError as exc:
        sender.send(str(exc))
    except (ImportError, OSError):
        sender.send("Comprueba el extra sensores, PortAudio y permisos del dispositivo.")
    except Exception as exc:
        sender.send(f"Error de captura o inferencia ({type(exc).__name__}).")
    finally:
        sender.close()


def _sample(directory: Path, kind: str, index: int | None) -> Vector | bool:
    """Un proceso efímero por muestra permite cortar controladores bloqueados."""
    ctx = mp.get_context("spawn")
    reader, sender = ctx.Pipe(duplex=False)
    process = ctx.Process(target=_worker, args=(sender, directory, kind, index))
    process.start()
    sender.close()
    try:
        if not reader.poll(25):
            raise TimeoutError("El sensor tardó demasiado.")
        result = reader.recv()
        if isinstance(result, str):
            raise ValueError(result)
        if isinstance(result, bool):
            return result
        return unit(result)
    finally:
        reader.close()
        process.join(0.5)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


def capture(directory: Path, kind: str, index: int | None) -> Vector:
    if kind not in ("cara", "voz"):
        raise ValueError("Modalidad desconocida.")
    result = _sample(directory, kind, index)
    if isinstance(result, bool):
        raise ValueError("Muestra no válida.")
    return result


def hear_name(directory: Path) -> bool:
    return _sample(directory, "nombre", None) is True
