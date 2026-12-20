# Friday en la barra hola

Pulsa la píldora para desplegar un panel arriba a la derecha. Otro clic, × o Escape lo ocultan. La interfaz conserva los mensajes mientras siga cargada. La barra crea una superficie de Wayland y abre un proceso Python por tuberías al primer uso. No arranca un emulador de terminal ni necesita tmux. El archivo de Niri ya no inicia Friday al entrar en la sesión.

## Preparación en Arch

Se requiere la barra Quickshell **hola** con su cargador de extras, Qt Quick Controls, una sesión Wayland con soporte para superficies de capa y Python con pip. El programa se instala en modo editable desde el repositorio, que debe mantenerse en la misma ubicación. Cargo es opcional. El laboratorio necesita PortAudio para el micrófono, una cámara V4L2 para el rostro y los adaptadores que se describen en [la guía del laboratorio](docs/research/LABORATORIO.md).

```bash
bash scripts/preparar_panel.sh --simular
bash scripts/preparar_panel.sh
```

El primer comando muestra los enlaces. El segundo repite la simulación, se detiene ante conflictos, prepara .venv-lab, descarga y comprueba unos 154 MB de modelos además de las dependencias, ejecuta una predicción con datos aislados y crea los enlaces. No cambia las radios, no realiza capturas ni inicia Ollama. Recarga la instancia hola tras instalar. Si el escritorio aún utiliza otra copia, consulta [la migración](CONTINUAR_EN_CODEX.md).

| Ruta que gestiona el instalador | Función |
|---|---|
| `~/.config/jarvis/integracion` | Enlace a integracion/ de esta copia |
| `~/.local/share/hola/extras/PildoraJarvis.qml` | Entrada que la barra carga con tema, s y principal |
| `~/.config/niri/extras.kdl` | Fragmento compatible con la inclusión opcional existente, sin arranque |

El instalador conserva la exclusión de privacidad en `~/.config/sincronizar-excluir.txt`. Consulta los enlaces con `integracion/instalar.sh estado`. Para revertir, ejecuta `integracion/instalar.sh quitar --simular` y después `integracion/instalar.sh quitar`. Recarga hola. Esto conserva el entorno, los modelos, las preferencias y los datos personales.

## Desde el panel

| Acción | Resultado |
|---|---|
| Proyecto · `/buscar Kalman` · `/doc 4 2` | Índice local, coincidencias y página de un documento. El texto se muestra sin ejecutarlo ni enviarlo al modelo |
| Friday · Hola, Friday | Respuesta local sin servidor de chat. Activa Voz si quieres escucharla |
| `/llamar` | Tras pulsar Capturar, di «Friday». Se toma una muestra de tres segundos y se descarta. Se busca únicamente el nombre, sin transcribir órdenes ni identificar al hablante |
| Probar voz · `/lab hablar Buenas tardes, señor.` | Reproduce una frase por la salida elegida en el sistema |
| Voz activada | Lee las siguientes respuestas de chat. No habilita escucha |
| Predecir | Selecciona una serie binaria de ejemplo. Sustitúyela o pulsa Enter |
| `/lab tendencia 60 24 31 39 46 53` | Estima la medición siguiente a intervalos constantes y la probabilidad de alcanzar 60 |
| Registrar | Completa el alias. Revisa el consentimiento, define la frase privada y confirma cada toma |
| Rostro · Quién habla | Compara una muestra con perfiles guardados. El resultado es tentativo |
| Wi-Fi · Bluetooth | Lista perfiles guardados o dispositivos emparejados. Usa `/lab wifi UUID` o `/lab bt MAC` y confirma un cambio concreto |
| Estado · Ayuda | Muestra diagnóstico y comandos |
| Texto libre | Usa el servidor de chat configurado. Los comandos locales funcionan por separado |

Las preguntas de autorización usan una respuesta vinculada a la solicitud. Ocultar el panel cancela una solicitud pendiente. Una acción ya iniciada puede continuar. Usa Detener para reiniciar el proceso. El interruptor de voz no silencia el audio que ya esté reproduciéndose. Las operaciones por lotes que piden aprobación quedan denegadas desde esta interfaz. La cámara y el micrófono se usan por toma. Las muestras no se guardan como grabaciones. Las plantillas de perfil son datos biométricos cifrados y siguen siendo sensibles. No uses su coincidencia para desbloquear dispositivos.

## Voz y recursos

El extra voz usa Piper es_MX-claude-high en CPU. La voz femenina tiene base mexicana y usa pronunciación latinoamericana (es-419). Friday usa un registro formal sin voseo. El acento puede percibirse según la frase. No reproduce la voz de un actor. Solo se carga al hablar. Omite enlaces y bloques de código. Las respuestas largas se leen por frases. La salida es PCM mono de 16 bits a 22,05 kHz. El reproductor usa sounddevice y PortAudio. Si no puede abrir el dispositivo, busca pw-play, aplay o paplay. En auriculares Bluetooth, selecciona primero la salida en el escritorio.

El filtro de paso alto, la compresión y el limitador trabajan muestra por muestra. Solo este bucle tiene una versión nativa en Rust, sin dependencias externas ni acceso al hardware. La implementación Python sirve de referencia y respaldo. Para omitir la compilación establece `JARVIS_COMPILAR_RUST=0` al instalar. Los modelos ONNX se descargan fuera del repositorio y se validan con tamaño y SHA-256.

Para actualizar únicamente la voz ejecuta `bash scripts/preparar_voz.sh` y recarga la barra hola para que el proceso use el nuevo modelo. Los archivos de voz anteriores se conservan. Prueba la salida con `.venv-lab/bin/friday --lab hablar` o exporta explícitamente con `.venv-lab/bin/friday --lab hablar "A sus órdenes, señor." --wav > muestra.wav`. La CLI de desarrollo admite `--voz` y `/voz activar`, `/voz desactivar` y `/voz probar`.

### Reproducción continua

El panel y la terminal envían el texto conforme llega. El sintetizador espera frases completas, respeta decimales y abreviaturas comunes y vacía el último fragmento al finalizar. Los delimitadores principales son punto, interrogación, exclamación y punto y coma. Para frases excepcionalmente largas se busca un límite de cláusula o palabra. No se envía cada token por separado.

Un hilo mantiene la sesión de ONNX Runtime en CPU con dos hilos internos, optimizaciones del grafo y la misma voz de un solo hablante. Otro hilo reproduce el PCM. La cola admite tres fragmentos de audio pendientes. El modelo trabaja a su frecuencia nativa de 22 050 Hz y el reproductor solicita bloques de 1024 muestras. Friday no remuestrea. El sistema de sonido puede convertir la señal según el dispositivo.

Las uniones conservan 397 muestras para una mezcla lineal de unos 18 ms. No se añaden los antiguos 160 ms de silencio por oración. Si el modelo de texto tarda más que el audio disponible, se completa el periodo con silencio y se suaviza la siguiente entrada. La exportación WAV aplica la misma mezcla sin esperas de reproducción y admite hasta 90 segundos por archivo.

### Medir la salida en el equipo

Tras actualizar la instalación, ajusta el volumen y ejecuta `.venv-lab/bin/python scripts/probar_continuidad.py`. Se reproduce dos veces un texto de prueba enviado por palabras, primero con arranque en frío y luego con el modelo cargado. La prueba no necesita Ollama ni usa el micrófono.

Comprueba que haya una apertura por respuesta y cero subalimentaciones. El primer envío mide el momento de la primera escritura a PortAudio. La latencia audible también depende de la salida seleccionada y del transporte Bluetooth. Los reproductores externos alternativos carecen de este contador. Si hay pausas, compara la misma frase exportada con `--wav` y mediante los altavoces de la laptop.

## Actualizar una instalación existente

Desde la rama actualizada ejecuta `bash scripts/preparar_panel.sh` y recarga la barra. El paquete se llama friday-joseph y conserva el alias de terminal anterior. Si el TOML especifica JARVIS, se interpreta como Friday sin reescribir el archivo. Los perfiles y recuerdos siguen donde estaban. Los documentos históricos conservan sus autores y su denominación original.

El detector de nombre usa el modelo de palabras clave GigaSpeech en CPU, instalado con el laboratorio. El comando de instalación independiente es `friday --lab instalar-nombre` con el extra sensores. No hay escucha en segundo plano. El detector requiere pruebas con la pronunciación del usuario. No concede permisos ni ejecuta órdenes.

## Integración y pruebas

El IPC de hola expone `qs -c hola ipc call jarvis` seguido de abrir, ocultar, alternar, info o estado pensando. Los estados son reposo, escuchando, pensando, respondiendo y error. La píldora comparte estado en `$XDG_RUNTIME_DIR/jarvis/estado`. El lanzador prefiere .venv-lab y usa .venv como alternativa. Los archivos antiguos de tmux y el marcador quedan fuera de la ruta de ejecución.

La prueba Qt carga PanelJarvis.qml, escribe en el campo real, procesa una predicción con el motor, cancela una autorización y pulsa Escape. Solo el escritorio real permite verificar el cargador de extras, la gestión de foco, el IPC de Quickshell y el comportamiento del selector de ventanas.
