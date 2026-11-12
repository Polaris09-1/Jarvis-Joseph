#!/usr/bin/env bash
# instalar.sh — engancha Jarvis al escritorio (barra "hola" y niri) con enlaces. No copia nada fuera de ~/jarvis.
#   ./instalar.sh          crea los enlaces y la lista privada de exclusión del repo público
#   ./instalar.sh quitar   quita los enlaces (el escritorio sigue igual, sin Jarvis)
# Después: reinicia la barra (ver JARVIS.md). niri recarga solo.
set -eu
I="$(cd "$(dirname "$0")" && pwd)"
EXTRAS="$HOME/.local/share/hola/extras"
NIRI="$HOME/.config/niri/extras.kdl"
EXCLUIR="$HOME/.config/sincronizar-excluir.txt"

if [ "${1:-}" = quitar ]; then
    rm -f "$EXTRAS/PildoraJarvis.qml" "$NIRI"
    echo "Enlaces quitados. Reinicia la barra para que desaparezca la píldora."
    exit 0
fi

mkdir -p "$EXTRAS"
ln -sfn "$I/quickshell/PildoraJarvis.qml" "$EXTRAS/PildoraJarvis.qml"
ln -sfn "$I/niri/jarvis.kdl" "$NIRI"
if ! grep -qix 'jarvis' "$EXCLUIR" 2>/dev/null; then
    [ -e "$EXCLUIR" ] || printf '# Textos que nunca deben ir al repositorio niri-kde (lo leen sincronizar.sh y revisar-privacidad.sh).\n# Uno por línea, sin distinguir mayúsculas. Este archivo no está en el repositorio.\n' > "$EXCLUIR"
    echo jarvis >> "$EXCLUIR"
fi
niri validate >/dev/null 2>&1 && echo "niri: configuración válida" || echo "niri: revisa $NIRI (niri validate)"
echo "Listo. Reinicia la barra para ver la píldora."
