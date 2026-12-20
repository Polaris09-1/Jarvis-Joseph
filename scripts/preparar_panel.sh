#!/usr/bin/env bash
# Instalar desde la raíz del repositorio o desde cualquier otra carpeta.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
if [[ "$EUID" == 0 ]]; then echo "Ejecuta sin sudo." >&2; exit 1; fi
case "${1:-}" in
    --simular) exec bash integracion/instalar.sh --simular ;;
    "") ;;
    *) echo "Uso: preparar_panel.sh [--simular]" >&2; exit 2 ;;
esac
bash integracion/instalar.sh --simular
bash scripts/preparar_voz.sh
bash scripts/preparar_lab.sh
# Comprueba el mismo canal que utilizará Quickshell sin tocar los datos del usuario.
tempdir="$(mktemp -d)"
trap 'rm -rf -- "$tempdir"' EXIT
printf '%s\n' '{"kind":"request","text":"/lab eventos 110101"}' |
  JARVIS_DATA_DIR="$tempdir" integracion/bin/jarvis-lanzar --panel |
  .venv-lab/bin/python -c '
import json, sys
rows = [json.loads(line) for line in sys.stdin]
if [row["kind"] for row in rows] != ["ready","state","message","done"]:
    sys.exit("El panel no respondió correctamente. No se modifican enlaces.")
'
bash integracion/instalar.sh instalar
echo 'Recarga la barra hola y pulsa la píldora de JARVIS.'
