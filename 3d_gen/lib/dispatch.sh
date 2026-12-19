#!/usr/bin/env bash
# The two entry points supply the action and the absolute project root.
generator_usage() {
    if [[ $1 == setup ]]; then
        cat <<'HELP'
Usage: ./setup.sh trellis2|pixal3d [options]
  --check           Check requirements without installing or downloading.
  --no-weights      Install software and run GPU tests without model downloads.
  --single-only     Pixal3D only. Skip multi-view weight downloads.
  --backend NAME    TRELLIS.2 only. Choose auto, pytorch or flexgemm.

Normal setup installs the selected generator and shared Hi3D, reusing cached models.
HELP
    else
        cat <<'HELP'
Usage: ./uninstall.sh trellis2|pixal3d [options]
  --dry-run         Preview removal without changing anything.
  --yes             Skip the confirmation prompt.
  --keep-models     TRELLIS.2 only. Also preserve its legacy runtime cache.

Removing Pixal3D removes both backends. SSD models are always kept.
Removing the last generator also removes the shared Hi3D runtime.
HELP
    fi
    echo "Run without arguments in a terminal to choose a generator."
}

dispatch_generator() {
    local root=$1 action=$2 target
    shift 2
    if (( $# == 0 )); then
        if [[ ! -t 0 ]]; then generator_usage "$action" >&2; return 2; fi
        printf 'Choose a generator for %s\n  1) TRELLIS.2\n  2) Pixal3D\n  q) Cancel\n> ' "$action" >&2
        read -r target || return 0
        case "$target" in
            1) target=trellis2 ;;
            2) target=pixal3d ;;
            q|Q|'') return 0 ;;
        esac
    else
        target=$1
        shift
    fi
    case "${target,,}" in
        -h|--help) generator_usage "$action"; return 0 ;;
        trellis2|trellis.2) target=trellis2 ;;
        pixal3d) target=pixal3d ;;
        *) printf 'Unknown generator %s. Choose trellis2 or pixal3d.\n' "$target" >&2; return 2 ;;
    esac
    exec "$root/$target/$action-$target.sh" "$@"
}
