#!/usr/bin/env bash
# The two entry points supply the action and the absolute project root.
tool_usage() {
    if [[ $1 == setup ]]; then
        cat <<'HELP'
Usage: ./setup.sh trellis2|pixal3d|openclare [options]
  --check           Check requirements without installing or downloading.
  --no-weights      Generators only. Install software and test the GPU without weights.
  --single-only     Pixal3D only. Skip multi-view weight downloads.
  --backend NAME    TRELLIS.2 only. Choose auto, pytorch or flexgemm.

Generator setup includes shared Hi3D and reuses cached models.
OpenClare builds the local retopology CLI with Cargo. It needs no models or GPU.
HELP
    else
        cat <<'HELP'
Usage: ./uninstall.sh trellis2|pixal3d|openclare [options]
  --dry-run         Preview removal without changing anything.
  --yes             Skip the confirmation prompt.
  --keep-models     TRELLIS.2 only. Also preserve its legacy runtime cache.

Removing OpenClare only removes the managed CLI and launcher.
Removing Pixal3D removes both backends. SSD models are always kept.
Removing the last generator also removes the shared Hi3D runtime.
HELP
    fi
    echo "Run without arguments in a terminal to choose a tool."
}

dispatch_tool() {
    local root=$1 action=$2 target
    shift 2
    if (( $# == 0 )); then
        if [[ ! -t 0 ]]; then tool_usage "$action" >&2; return 2; fi
        printf 'Choose a tool for %s\n  1) TRELLIS.2\n  2) Pixal3D\n  3) OpenClare\n  q) Cancel\n> ' "$action" >&2
        read -r target || return 0
        case "$target" in
            1) target=trellis2 ;;
            2) target=pixal3d ;;
            3) target=openclare ;;
            q|Q|'') return 0 ;;
        esac
    else
        target=$1
        shift
    fi
    case "${target,,}" in
        -h|--help) tool_usage "$action"; return 0 ;;
        trellis2|trellis.2) target=trellis2 ;;
        pixal3d) target=pixal3d ;;
        openclare) target=openclare ;;
        *) printf 'Unknown tool %s. Choose trellis2, pixal3d or openclare.\n' "$target" >&2; return 2 ;;
    esac
    exec "$root/$target/$action-$target.sh" "$@"
}
