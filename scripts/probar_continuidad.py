"""Prueba de reproducción local. Solo salida de audio, sin LLM ni micrófono."""

from __future__ import annotations

import json
import time
from unittest.mock import patch

from jarvis.core.config import load_settings
from jarvis.lab import speech, tts_output

TEXT = (
    "Hola, señor. Estoy lista para ayudarle; puedo empezar por el informe. "
    "¿Quiere que lo lea ahora? ¡Todo está preparado!"
)


def measure(speaker: speech.Speaker) -> None:
    open_stream = tts_output._portaudio
    start = time.perf_counter()
    frames = underruns = opens = 0
    first = None

    def monitor():
        nonlocal opens
        stream = open_stream()
        if stream is None:
            return None
        opens += 1
        write = stream.write

        def observed(data):
            nonlocal frames, underruns, first
            if first is None:
                first = time.perf_counter() - start
            underflow = write(data)
            underruns += int(underflow)
            frames += len(data) // 2
            return underflow

        stream.write = observed
        return stream

    with patch.object(tts_output, "_portaudio", monitor), speech.Narration(speaker) as reader:
        for word in TEXT.split():
            reader.feed(word + " ")
            time.sleep(0.080)
        end_text = time.perf_counter() - start

    if first is None:
        print("Reproductor del sistema. No hay contador de subalimentación de PortAudio.")
        return
    print(
        json.dumps(
            {
                "frecuencia_hz": tts_output.RATE,
                "bloque_muestras": tts_output.FRAMES,
                "aperturas": opens,
                "primer_envio_ms": round(1000 * first),
                "fin_texto_ms": round(1000 * end_text),
                "audio_enviado_s": round(frames / tts_output.RATE, 3),
                "subalimentaciones": underruns,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    voice = speech.Speaker(load_settings().paths.data_dir)
    print("Se reproducirá la misma frase dos veces. Ajusta antes el volumen.")
    try:
        for label in ("Primer uso", "Modelo cargado"):
            print(label, flush=True)
            measure(voice)
            time.sleep(0.4)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
