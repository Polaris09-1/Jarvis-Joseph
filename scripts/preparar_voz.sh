#!/usr/bin/env bash
# No toca la configuración de los dispositivos ni requiere permisos administrativos.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$EUID" == 0 ]]; then echo "Ejecuta sin sudo." >&2; exit 1; fi
if [[ ! -d .venv-lab ]]; then python3 -m venv .venv-lab; fi
.venv-lab/bin/python -m pip install -e '.[voz]'
.venv-lab/bin/jarvis --lab instalar-voz
if command -v cargo >/dev/null && [[ "${JARVIS_COMPILAR_RUST:-1}" == 1 ]]; then
    if ! cargo install --locked --offline --path native/audio --root "$PWD/.venv-lab" --force; then
        echo "No se compiló el filtro de Rust. Se mantiene la versión disponible." >&2
    fi
fi
echo "Prueba de altavoces con .venv-lab/bin/jarvis --lab hablar"
echo "Para leer las respuestas del chat usa .venv-lab/bin/jarvis --voz"
