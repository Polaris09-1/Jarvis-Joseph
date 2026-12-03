#!/usr/bin/env bash
# Comprobaciones de calidad: lint, tipos y pruebas.
# Uso: scripts/check.sh [argumentos extra para pytest]
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv/bin ] && PATH="$PWD/.venv/bin:$PATH"
ruff check src tests
mypy
python -m pytest "$@"
