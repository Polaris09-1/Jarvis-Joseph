#!/usr/bin/env bash
# instalar.sh — engancha Jarvis al escritorio (barra "hola" y niri) mediante enlaces. No copia nada.
#
#   ./instalar.sh [instalar] [--simular] [--forzar]   crea los enlaces que falten
#   ./instalar.sh quitar [--simular]                  quita SOLO lo que este script instaló
#   ./instalar.sh estado                              muestra qué hay instalado
#
#   --simular   dice lo que haría y no cambia nada
#   --forzar    si en el destino hay algo ajeno, lo aparta como copia de seguridad antes de enlazar
#               (sin --forzar, lo ajeno no se toca y se avisa)
#
# Enlaces que gestiona:
#   ~/.config/jarvis/integracion                  -> esta carpeta (ruta estable para la píldora y niri)
#   ~/.local/share/hola/extras/PildoraJarvis.qml  -> quickshell/PildoraJarvis.qml
#   ~/.config/niri/extras.kdl                     -> niri/jarvis.kdl
#
# Es idempotente: ejecutarlo dos veces deja lo mismo. Lo que instala queda anotado en
# ~/.local/state/jarvis/instalacion.tsv; "quitar" solo deshace lo anotado ahí y solo si el enlace
# sigue apuntando a donde este script lo dejó. Restaura las copias de seguridad que hizo.
# Códigos de salida: 0 bien · 2 uso incorrecto · 3 hay conflictos sin resolver.
# Después: reinicia la barra (ver JARVIS.md). niri recarga solo.
set -eu

I="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ESTADO="${XDG_STATE_HOME:-$HOME/.local/state}/jarvis/instalacion.tsv"
EXCLUIR="$HOME/.config/sincronizar-excluir.txt"

# destino <tab> origen
ENLACES="$HOME/.config/jarvis/integracion	$I
$HOME/.local/share/hola/extras/PildoraJarvis.qml	$I/quickshell/PildoraJarvis.qml
$HOME/.config/niri/extras.kdl	$I/niri/jarvis.kdl"

accion=instalar
simular=0
forzar=0
for argumento in "$@"; do
    case "$argumento" in
        instalar | quitar | estado) accion="$argumento" ;;
        --simular) simular=1 ;;
        --forzar) forzar=1 ;;
        -h | --help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Argumento desconocido: $argumento (prueba --help)" >&2; exit 2 ;;
    esac
done

conflictos=0
decir() { if [ "$simular" = 1 ]; then echo "[simulación] $*"; else echo "$*"; fi; }
hacer() { if [ "$simular" = 0 ]; then "$@"; fi; }

# anotar <destino> <origen> <copia>: deja una sola línea por destino en el fichero de estado.
anotar() {
    [ "$simular" = 1 ] && return 0
    mkdir -p "$(dirname "$ESTADO")"
    if [ -f "$ESTADO" ]; then
        awk -F '\t' -v d="$1" '$1 != d' "$ESTADO" > "$ESTADO.tmp"
    else
        : > "$ESTADO.tmp"
    fi
    printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$ESTADO.tmp"
    mv "$ESTADO.tmp" "$ESTADO"
}

# copia_anotada <destino>: copia de seguridad ya registrada para ese destino, si la hay.
copia_anotada() {
    [ -f "$ESTADO" ] || return 0
    awk -F '\t' -v d="$1" '$1 == d { print $3 }' "$ESTADO"
}

instalar_enlace() {
    destino="$1"; origen="$2"
    if [ ! -e "$origen" ]; then
        echo "Falta $origen en el repositorio; no se instala $destino." >&2
        conflictos=$((conflictos + 1))
        return 0
    fi
    if [ -L "$destino" ] && [ "$(readlink "$destino")" = "$origen" ]; then
        echo "Ya instalado: $destino"
        anotar "$destino" "$origen" "$(copia_anotada "$destino")"
        return 0
    fi
    copia=""
    if [ -e "$destino" ] || [ -L "$destino" ]; then
        if [ -L "$destino" ]; then
            actual="enlace a $(readlink "$destino")"
        else
            actual="archivo o carpeta que no es de este instalador"
        fi
        if [ "$forzar" = 0 ]; then
            echo "CONFLICTO: $destino ya existe ($actual). No se toca; usa --forzar para apartarlo." >&2
            conflictos=$((conflictos + 1))
            return 0
        fi
        copia="$destino.copia-jarvis-$(date +%Y%m%d-%H%M%S)"
        decir "Aparto $destino ($actual) en $copia"
        hacer mv "$destino" "$copia"
    fi
    decir "Enlazo $destino -> $origen"
    hacer mkdir -p "$(dirname "$destino")"
    hacer ln -s "$origen" "$destino"
    anotar "$destino" "$origen" "$copia"
}

instalar() {
    while IFS='	' read -r destino origen; do
        instalar_enlace "$destino" "$origen"
    done << LISTA
$ENLACES
LISTA

    # Lista privada de exclusión del repositorio público niri-kde: solo se añade una línea, una vez.
    if ! grep -qix 'jarvis' "$EXCLUIR" 2>/dev/null; then
        decir "Añado 'jarvis' a $EXCLUIR"
        if [ "$simular" = 0 ]; then
            mkdir -p "$(dirname "$EXCLUIR")"
            [ -e "$EXCLUIR" ] || printf '# Textos que nunca deben ir al repositorio niri-kde (lo leen sincronizar.sh y revisar-privacidad.sh).\n# Uno por línea, sin distinguir mayúsculas. Este archivo no está en el repositorio.\n' > "$EXCLUIR"
            echo jarvis >> "$EXCLUIR"
        fi
    fi

    if [ "$simular" = 0 ] && command -v niri > /dev/null 2>&1; then
        if niri validate > /dev/null 2>&1; then
            echo "niri: configuración válida"
        else
            echo "niri: revisa la configuración (niri validate)"
        fi
    fi
    if [ "$conflictos" -gt 0 ]; then
        echo "Terminado con $conflictos conflicto(s) sin resolver." >&2
        exit 3
    fi
    decir "Listo. Reinicia la barra para ver la píldora."
}

quitar() {
    if [ ! -f "$ESTADO" ]; then
        echo "No hay nada instalado por este script."
        return 0
    fi
    while IFS='	' read -r destino origen copia; do
        [ -n "$destino" ] || continue
        if [ -L "$destino" ] && [ "$(readlink "$destino")" = "$origen" ]; then
            decir "Quito el enlace $destino"
            hacer rm "$destino"
        elif [ -e "$destino" ] || [ -L "$destino" ]; then
            echo "No toco $destino: ya no es el enlace que instalé." >&2
            continue
        fi
        if [ -n "$copia" ] && { [ -e "$copia" ] || [ -L "$copia" ]; }; then
            decir "Restauro $copia en $destino"
            hacer mv "$copia" "$destino"
        fi
    done < "$ESTADO"
    decir "Borro el registro de instalación"
    hacer rm "$ESTADO"
    echo "La línea 'jarvis' de $EXCLUIR se conserva a propósito: protege el repositorio público."
    decir "Hecho. Reinicia la barra para que desaparezca la píldora."
}

estado() {
    while IFS='	' read -r destino origen; do
        if [ -L "$destino" ] && [ "$(readlink "$destino")" = "$origen" ]; then
            echo "instalado   $destino"
        elif [ -L "$destino" ]; then
            echo "ajeno       $destino -> $(readlink "$destino")"
        elif [ -e "$destino" ]; then
            echo "ajeno       $destino (no es un enlace)"
        else
            echo "sin instalar $destino"
        fi
    done << LISTA
$ENLACES
LISTA
}

"$accion"
