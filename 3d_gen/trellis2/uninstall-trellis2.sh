#!/usr/bin/env bash
# Remove only the local installation created by setup-trellis2.sh.
set -euo pipefail
root="${XDG_DATA_HOME:-$HOME/.local/share}/trellis2-geometry"
launcher="$HOME/.local/bin/trellis2-geometry"
marker="$root/.managed-trellis2"
archive=microsoft-75fbf0183001ed9876c8dbb35de6b68552ee08bd.tar.gz
dry=false
yes=false
keep=false
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
for opt in "$@"; do
    case "$opt" in
        --dry-run) dry=true ;;
        --keep-models) keep=true ;;
        --yes) yes=true ;;
        --help|-h)
            cat <<EOF
Usage: $0 [--dry-run] [--keep-models] [--yes]
Remove TRELLIS.2 geometry installed in $root and its launcher.
  --dry-run       List removal targets without making changes.
  --keep-models   Also keep any legacy model cache under the runtime directory.
  --yes           Proceed without the interactive confirmation.
The external SSD model library is always preserved. Default removal includes the
managed app, FlexGEMM build, private uv cache and any legacy runtime model cache.
The last generator removes the shared Hi3D runtime and uv cache. SSD weights stay.
EOF
            exit 0 ;;
        *) fail "Unknown option $opt. Use --help." ;;
    esac
done
[[ $EUID != 0 && $HOME == /* && $root == /* ]] || fail 'Use an absolute home and data directory without sudo.'
# shellcheck source=../hi3d/lifecycle.sh
source "$(dirname -- "$(realpath -- "$0")")/../hi3d/lifecycle.sh"
hi_lock remove
is_managed() {
    [[ -d $root && ! -L $root && -O $root && -f $marker && ! -L $marker && -O $marker ]]
}
owns_link() {
    [[ -L $launcher && $(readlink -- "$launcher") == "$root/run" ]]
}
printf 'External SSD models are preserved.\n'
targets=()
installed=false
if [[ -e $root || -L $root ]]; then
    is_managed || fail "No safe installer marker. Leaving $root untouched."
    installed=true
    # Delete only named application directories and files. Avoid following links.
    for name in .uses-hi3d .venv uv-cache trellis2 app native geometry.py run LICENSE "$archive" "$archive.part" models; do
        if [[ $name == models && $keep == true ]]; then continue; fi
        if [[ -e $root/$name || -L $root/$name ]]; then targets+=("$root/$name"); fi
    done
    if [[ -d $root/assets && ! -L $root/assets && -e $root/assets/example_image ]]; then
        targets+=("$root/assets/example_image")
    fi
fi
linked=false
if owns_link; then
    linked=true
elif [[ -e $launcher || -L $launcher ]]; then
    printf 'Leaving unrelated launcher %s untouched.\n' "$launcher"
fi
if ! $linked && ! $installed; then
    printf 'No managed TRELLIS.2 installation found.\n'
    exit 0
fi
printf 'Removal plan (listed directories include their contents)\n'
if $linked; then printf '  %s (symlink)\n' "$launcher"; fi
for path in "${targets[@]}"; do printf '  %s\n' "$path"; done
if $installed; then
    if $keep; then
        printf 'Keeping the model cache and installer marker in %s\n' "$root"
    else
        printf '  %s\n  %s (if empty)\n' "$marker" "$root"
    fi
fi
hi_removal trellis2-geometry pixal3d-geometry preview
if $dry; then printf 'Dry run complete. No changes made.\n'; exit 0; fi
if ! $yes; then
    printf 'Remove the listed files? [y/N] '
    if ! read -r answer || [[ ! $answer =~ ^([Yy]|[Yy][Ee][Ss])$ ]]; then
        printf 'Cancelled.\n'
        exit 0
    fi
fi
if $installed; then
    is_managed || fail 'Installation directory changed. Run again.'
    [[ ! -L $root/assets ]] || fail 'Unexpected assets symlink. Refusing to follow it.'
    hi_removal trellis2-geometry pixal3d-geometry remove
    if (( ${#targets[@]} )); then rm -rf --one-file-system -- "${targets[@]}"; fi
    if [[ -d $root/assets ]]; then rmdir --ignore-fail-on-non-empty -- "$root/assets"; fi
    if ! $keep; then
        rm -- "$marker"
        rmdir --ignore-fail-on-non-empty -- "$root"
        if [[ -d $root ]]; then printf 'Preserved unrecognized files in %s\n' "$root"; fi
    fi
fi
if $linked && owns_link; then unlink -- "$launcher"; fi
printf 'TRELLIS.2 geometry uninstalled.\n'
