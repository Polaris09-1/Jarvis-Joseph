# Avisos de terceros

## Código de terceros incorporado

Ninguno. Todo el código de `src/`, `tests/` e `integracion/` es propio de este proyecto.

## Dependencias de ejecución

Se instalan desde PyPI; no se redistribuyen en este repositorio.

| Paquete | Licencia | Uso |
|---|---|---|
| [ollama](https://github.com/ollama/ollama-python) | MIT | Cliente del servidor de modelos |
| [rich](https://github.com/Textualize/rich) | MIT | Salida en terminal |
| [httpx](https://github.com/encode/httpx) | BSD-3-Clause | Tiempos de espera y errores de transporte |
| [pydantic](https://github.com/pydantic/pydantic) | MIT | Validación de argumentos de herramientas |

Licencias leídas de los metadatos de las versiones instaladas (ollama 0.6.3, rich 15.0.0,
httpx 0.28.1, pydantic 2.14.3).

## Ideas de diseño tomadas de otros proyectos

No se ha copiado ni portado código. Se reconocen las ideas, reimplementadas desde cero en Python:

| Idea | Origen | Dónde está aquí |
|---|---|---|
| Política de herramientas en la que denegar siempre gana | [OpenClaw](https://github.com/openclaw/openclaw) (MIT) | `security/policy.py` |
| Aprobación ligada a los argumentos exactos y revalidada antes de ejecutar | OpenClaw | `security/approval.py`, `security/engine.py` |
| Corte tras tres fallos idénticos de una herramienta | OpenClaw | `agents/orchestrator.py` |
| Subagentes con sesión propia, sin herramientas de más y que devuelven un resultado | OpenClaw | `agents/` |
| Agente de solo lectura para tratar contenido no confiable | OpenClaw | perfil `lector` |
| Resultados de herramientas tratados como datos, no como instrucciones | OpenClaw y `CONTEXTO_JARVIS.md` | `ai/prompts.py` |
| Envoltorio de contenido externo con identificador aleatorio y saneado de tokens especiales de plantillas de chat | OpenClaw (`src/security/external-content.ts`, según `docs/research/`) | `ai/untrusted.py` |

Diferencias deliberadas respecto a OpenClaw: aquí se deniega por defecto, la política decide por
argumentos y recursos (no solo por nombre de herramienta), los subagentes no heredan permisos y
no existe ejecución de comandos.

Astryx (Meta) se evaluó como posible interfaz y no se usa. Ver `docs/research/`.

## Laboratorio opcional

El extra `sensores` usa NumPy, OpenCV headless, sherpa-onnx, sounddevice y cryptography.
Los pesos no se redistribuyen. El comando `modelos` obtiene archivos de los siguientes proyectos
y verifica los SHA-256 fijados en `src/jarvis/lab/storage.py`.

- [YuNet, repositorio con licencia MIT](https://huggingface.co/opencv/face_detection_yunet/blob/main/LICENSE).
- [SFace, repositorio con licencia Apache 2.0](https://huggingface.co/opencv/face_recognition_sface/blob/main/LICENSE).
- [CAM++ de 3D-Speaker, distribución ONNX de sherpa](https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models).
  Revisar por separado las condiciones de los pesos y del corpus antes de redistribuir o comercializar.
- [PortAudio](https://www.portaudio.com/), [NetworkManager](https://networkmanager.dev/) y
  [BlueZ](https://www.bluez.org/) se usan desde el sistema cuando están disponibles.

## Voz en español

- [Piper](https://github.com/OHF-Voice/piper1-gpl), paquete opcional piper-tts 1.9.2, GPL-3.0-or-later según sus metadatos. Se instala desde PyPI con ONNX Runtime.
- [Voz de Piper es_AR-daniela-high](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-es_AR-daniela-high.tar.bz2). La ficha acredita el entrenamiento a [larcanio](https://huggingface.co/larcanio/piper-voices) y el corpus [OpenSLR 61](https://www.openslr.org/61/) bajo CC BY-SA 4.0. Los pesos se instalan por separado.
- [Detector de palabras clave Zipformer GigaSpeech](https://github.com/k2-fsa/sherpa-onnx/releases/tag/kws-models) con sherpa-onnx. El instalador verifica el paquete y conserva únicamente los tres modelos INT8 y el vocabulario.
- El filtro de audio de native/audio es código del proyecto, sin dependencias de terceros. La reproducción utiliza pw-play, aplay o paplay del sistema.
