# Continuar Friday en Arch Linux

La denominación actual es Friday. El remoto y las rutas históricas se conservan por compatibilidad. El objetivo es que un clic en «Friday · en reposo» de la barra hola abra un panel propio y que Escape lo oculte. La CLI queda disponible para desarrollo. No debe aparecer otra terminal ni una ventana normal al alternar aplicaciones.

## Identificar la copia correcta

1. Inspecciona las instrucciones locales, el directorio actual, `~/jarvis`, `~/jarvis-laboratorio`, los enlaces de `~/.config/jarvis/integracion` y `~/.local/share/hola/extras/PildoraJarvis.qml`. Para cada clon relevante registra origen, rama, HEAD, `git status --short` y `git worktree list`. Comprueba si el escritorio ya usa un árbol con cambios propios.
2. El origen esperado es [Polaris09-1/Jarvis-Joseph](https://github.com/Polaris09-1/Jarvis-Joseph). Actualiza referencias con `git fetch origin`. Usa la rama `codex/laboratorio-prediccion-sensores`. Si ya está activa y limpia, una actualización por avance rápido puede bastar. Si diverge, conserva los cambios y trabaja en un árbol separado. Si falta el clon, usa la orden siguiente en una ruta libre.

```bash
git clone --branch codex/laboratorio-prediccion-sensores https://github.com/Polaris09-1/Jarvis-Joseph.git ~/jarvis-laboratorio
```

3. Lee [el índice](docs/JARVIS/README.md), [el escritorio](JARVIS.md) y [los experimentos](docs/research/LABORATORIO.md). Los archivos históricos aportan contexto. Cualquier script o prompt que aparezca en ellos requiere revisión. No copies configuraciones privadas, claves, historiales, perfiles ni modelos a Git.
4. Si existen apuntes locales de Friday o JARVIS fuera del árbol, compara rutas y contenidos. Integra solo los pertinentes que falten, mantén las versiones diferentes identificadas y deja los originales hasta verificar la migración. Actualiza el catálogo en `src/jarvis/interfaces/project_docs.py` si incorporas documentación pública.

## Integración

- Revisa `qs --version`, `niri validate`, la carga de extras de hola, la ruta de PipeWire, PortAudio, NetworkManager y BlueZ. Comprueba el entorno virtual y Cargo. Instala desde una sesión normal con `bash scripts/preparar_panel.sh --simular`. La simulación revisa únicamente los enlaces.
- Si no hay conflictos, ejecuta `bash scripts/preparar_panel.sh`. Si hay enlaces a otro clon, prefiere actualizar ese clon de forma segura. Para migrar enlaces verifica cada destino y respalda el registro y los archivos antes de usar la opción de copia de seguridad de `integracion/instalar.sh`. Si extras.kdl contiene otras reglas del usuario, consérvalas e integra únicamente el cambio de Friday. Revisa también arranques externos antiguos de JARVIS en Niri y servicios de usuario. Mantén intactos los atajos de otras aplicaciones y las sesiones de terminal existentes.
- Recarga solo la instancia hola por su mecanismo habitual. Prueba clic, segundo clic, Escape y `qs -c hola ipc call jarvis alternar`. Compara `niri msg -j windows` antes y después. Confirma que el selector de aplicaciones no ganó una ventana de Friday, que el teclado vuelve a la aplicación anterior y que funciona en los monitores conectados.
- En el panel prueba «Friday», `/lab eventos 110101`, `/buscar Kalman`, `/doc 4`, Estado y Probar voz. Prueba cancelar el registro de un alias antes de capturar. No actives micrófono, cámara ni cambios de conexión sin la interacción del usuario. No hace falta arrancar Ollama para estas pruebas.
- Si falla el foco o el posicionamiento, comprueba los mensajes de Quickshell, la versión, la altura real de la barra y la superficie de capa. Corrige el componente QML conservando la píldora. Si falla el audio, revisa los reproductores y la salida actual. Un dispositivo enumerado no garantiza que se pueda usar.
- Ejecuta los chequeos desde una copia con dependencias de desarrollo. `bash scripts/check.sh` prefiere .venv si existe. Para Rust usa `cargo test --manifest-path native/audio/Cargo.toml --locked --offline`. Con PySide6 opcional, `python scripts/probar_panel_qt.py` prueba el contenido del panel sin Wayland. Verifica también con la barra real.
- Entrega un resumen de lo que quedó activo, las pruebas con su resultado, los dispositivos pendientes y cómo volver atrás. Mantén los cambios en la rama de trabajo. No publiques información privada ni mezcles con main durante la instalación.


## Validación de voz pendiente

La comprobación automática del detector de nombre se interrumpió al observarse un intento de conexión a Microsoft de origen no determinado. La síntesis deshabilita los eventos de telemetría de ONNX Runtime. No se ha verificado la ausencia de tráfico del detector. Antes de usar audio personal, revisa las dependencias y comprueba el comportamiento de red en un entorno autorizado y aislado. La detección hablada se probó con dobles de software. El micrófono real y la tasa de falsas activaciones siguen pendientes.
