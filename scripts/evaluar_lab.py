"""Experimentos reproducibles en CPU, sin red. Requiere JARVIS instalado."""

import argparse
import json
import random
import wave
from pathlib import Path

from jarvis.lab import identity, probability, senses


def series():
    rng = random.Random(347)
    for name, events in [
        ("estacionaria", [int(rng.random() < 0.8) for _ in range(300)]),
        ("cambio", [0] * 150 + [1] * 150),
    ]:
        print(name, json.dumps(probability.evaluate(events)))
    for name, data in [
        ("rampa", [20 + 0.3 * i + rng.gauss(0, 1) for i in range(100)]),
        ("alternante", [20, 25] * 50),
    ]:
        print(name, json.dumps(probability.forecast(data, 50)))


def samples(folder: Path, models: Path):
    import cv2
    import numpy as np

    # Una foto de prueba, sin alta de un perfil ni inferencia de identidad.
    image = cv2.imread(str(folder / "test.jpg"))
    if image is None:
        raise ValueError("Falta test.jpg")
    a = senses.face_features(image, models)
    b = senses.face_features(cv2.convertScaleAbs(image, alpha=0.8), models)
    print(
        "cara · dimensiones y coseno de la misma imagen con cambio de brillo",
        len(a),
        identity.cosine(a, b),
    )

    if (folder / "other.jpg").is_file():
        other = cv2.imread(str(folder / "other.jpg"))
        enlarged = cv2.resize(other, None, fx=4, fy=4)
        print("cara · otro ejemplo", identity.cosine(a, senses.face_features(enlarged, models)))

    def extract(f):
        with wave.open(str(f)) as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2:
                raise ValueError("Se espera PCM mono 16 bits.")
            data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32768
            return senses.voice_features(data, w.getframerate(), models)

    enrollment = [extract(folder / f"fangjun-sr-{i}.wav") for i in (1, 2, 3)]
    gallery = {"A": {"voz": identity.template(enrollment, "voz")}}
    for pattern in ["fangjun-test-*.wav", "leijun-*.wav", "liudehua-*.wav"]:
        outputs = [
            identity.identify(extract(f), gallery, "voz") for f in sorted(folder.glob(pattern))
        ]
        print(
            pattern,
            "n",
            len(outputs),
            "coincidencias",
            sum(bool(x.alias) for x in outputs),
            "cosenos",
            [round(x.score, 3) for x in outputs],
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--muestras", type=Path)
    cli.add_argument("--modelos", type=Path)
    args = cli.parse_args()
    series()
    if args.muestras and args.modelos:
        samples(args.muestras, args.modelos)
    elif args.muestras or args.modelos:
        cli.error("Indica --muestras y --modelos juntos")
