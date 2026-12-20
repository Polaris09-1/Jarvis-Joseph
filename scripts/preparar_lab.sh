#!/usr/bin/env bash
# Ejecutar como usuario. No activa servicios, cámaras, radios ni micrófonos.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$EUID" == 0 ]]; then echo "Ejecuta sin sudo." >&2; exit 1; fi
if [[ ! -d .venv-lab ]]; then python3 -m venv .venv-lab; fi
.venv-lab/bin/python -m pip install -e '.[sensores]'
.venv-lab/bin/friday --lab modelos
.venv-lab/bin/friday --lab instalar-nombre
.venv-lab/bin/friday --lab estado
.venv-lab/bin/python scripts/evaluar_lab.py
echo "Revisa el diagnóstico. Para registrar tu perfil usa .venv-lab/bin/friday --lab registrar Joseph"
