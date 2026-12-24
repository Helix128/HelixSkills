#!/bin/sh

repo=$(CDPATH='' cd -P "$(dirname "$0")" && pwd) || exit 1
install_home=${HELIX_INSTALL_HOME:-${HOME:?HOME no está definido}}
shared="$install_home/.agents/skills"
claude="$install_home/.claude/skills"

choose() {
    printf '\n%s\n' "$1" >&2
    shift
    index=1
    for option do
        printf '  %s. %s\n' "$index" "${option##*/}" >&2
        index=$((index + 1))
    done
    printf '  0. Salir\n' >&2

    while printf 'Elige una opción > ' >&2 && IFS= read -r answer; do
        [ "$answer" != 0 ] || return 1
        index=1
        for option do
            if [ "$answer" = "$index" ]; then
                printf '%s\n' "$option"
                return 0
            fi
            index=$((index + 1))
        done
        printf 'Opción inválida.\n' >&2
    done
    return 1
}

install_to() (
    loader=$1
    destination="$loader/$name"
    mkdir -p "$loader" || exit 1

    lock="$loader/.helix-install.lock"
    if ! mkdir -m 700 "$lock"; then
        printf 'No se pudo bloquear %s. Si quedó una instalación interrumpida, revisa %s.\n' "$loader" "$lock" >&2
        exit 1
    fi

    cleanup() {
        if [ -d "$lock/previous" ] && [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
            if ! mv "$lock/previous" "$destination"; then
                printf 'La copia anterior se conserva en %s/previous.\n' "$lock" >&2
                return
            fi
        fi
        rm -rf "$lock"
    }
    trap cleanup 0
    trap 'exit 1' HUP INT TERM

    if [ -L "$destination" ] || { [ -e "$destination" ] && [ ! -f "$destination/SKILL.md" ]; }; then
        printf 'Ruta ocupada por un enlace o por contenido que no es una skill: %s\n' "$destination" >&2
        exit 1
    fi

    if [ -d "$destination" ]; then
        diff -qr "$source" "$destination" >/dev/null
        case $? in
            0) printf 'Al día   %s\n' "$destination"; exit 0 ;;
            1) ;;
            *) exit 1 ;;
        esac
        printf 'Hay una copia distinta en %s. ¿Actualizar? [s/N] ' "$destination"
        IFS= read -r answer || exit 0
        case "$answer" in
            s|S|sí|Sí|si|Si) ;;
            *) printf 'Se conservó %s\n' "$destination"; exit 0 ;;
        esac
    fi

    cp -R "$source" "$lock/new" || exit 1
    if [ -d "$destination" ]; then
        mv "$destination" "$lock/previous" || exit 1
    fi
    mv "$lock/new" "$destination" || exit 1
    printf 'Instalada  %s\n' "$destination"
)

case "$#:$1" in
    0:) mode=menu ;;
    1:--all) mode=all ;;
    *) printf 'Uso: sh install.sh [--all]\n' >&2; exit 1 ;;
esac

set --
for manifest in "$repo"/skills/*/SKILL.md; do
    [ -f "$manifest" ] || continue
    set -- "$@" "${manifest%/SKILL.md}"
done

if [ "$#" -eq 0 ]; then
    printf 'No hay skills disponibles en %s/skills.\n' "$repo" >&2
    exit 1
fi

printf '\n  HelixSkills · Instalador\n'
if [ "$mode" = all ]; then
    client=Todos
else
    selected=$(choose 'Elige la skill' "$@" 'Todas las skills') || exit 0
    if [ "$selected" != 'Todas las skills' ]; then
        set -- "$selected"
        name=${selected##*/}
        [ ! -f "$shared/$name/SKILL.md" ] || printf 'Ya instalada para Codex y Gemini CLI.\n'
        [ ! -f "$claude/$name/SKILL.md" ] || printf 'Ya instalada para Claude Code.\n'
    fi
    client=$(choose 'Elige el cliente' 'Todos' 'Codex' 'Claude Code' 'Gemini CLI') || exit 0
fi

status=0
for source do
    name=${source##*/}
    case "$client" in
        Todos)
            install_to "$shared" || status=1
            install_to "$claude" || status=1
            ;;
        Codex|'Gemini CLI') install_to "$shared" || status=1 ;;
        'Claude Code') install_to "$claude" || status=1 ;;
    esac
done
exit "$status"
