#!/usr/bin/env bash
set -euo pipefail
dry=false
yes=false
for opt in "$@"; do
    case "$opt" in
        --dry-run) dry=true ;;
        --yes) yes=true ;;
        --help|-h) echo "Usage: $0 [--dry-run] [--yes]"; exit 0 ;;
        *) echo "Unknown option: $opt" >&2; exit 2 ;;
    esac
done
root="${XDG_DATA_HOME:-$HOME/.local/share}/pixal3d-geometry"
bin="$HOME/.local/bin/pixal3d"
[[ $EUID != 0 && $root == /* && ! -L $root ]] || exit 1
# shellcheck source=../hi3d/lifecycle.sh
source "$(dirname -- "$(realpath -- "$0")")/../hi3d/lifecycle.sh"
hi_lock remove
if [[ -e $root ]]; then
    [[ -f $root/.managed-pixal3d && ! -L $root/.managed-pixal3d && $(cat "$root/.managed-pixal3d") == pixal3d-geometry-v1 ]] || {
        echo "Unmanaged runtime. Leaving $root untouched." >&2; exit 1;
    }
    echo "Remove both Pixal3D backends, source archives and private caches at $root"
fi
owned=false
if [[ -L $bin && $(readlink -- "$bin") == "$root/run" ]]; then
    owned=true
    echo "Remove launcher at $bin"
fi
hi_removal pixal3d-geometry trellis2-geometry preview
echo 'Single-view, multi-view and Hi3D weights on the SSD are preserved, along with source scripts and TRELLIS.2.'
if $dry; then echo 'Dry run complete. No changes made.'; exit 0; fi
if ! $yes; then
    read -r -p 'Remove the listed software? [y/N] ' answer || exit 0
    [[ $answer == [yY] ]] || exit 0
fi
hi_removal pixal3d-geometry trellis2-geometry remove
if $owned; then unlink "$bin"; fi
if [[ -d $root ]]; then rm -rf --one-file-system -- "$root"; fi
