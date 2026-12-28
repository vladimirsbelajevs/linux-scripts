#!/usr/bin/env bash
set -euo pipefail
dry=false
yes=false
for opt in "$@"; do
    case "$opt" in
        --dry-run) dry=true ;;
        --yes) yes=true ;;
        -h|--help) echo "Usage: $0 [--dry-run] [--yes]"; exit 0 ;;
        *) echo "Unknown option: $opt" >&2; exit 2 ;;
    esac
done
# shellcheck source=lifecycle.sh
source "$(dirname -- "$(realpath -- "$0")")/lifecycle.sh"
lock_runtime
check_runtime
if [[ ! -d $root ]] && ! managed_link; then
    echo 'No managed OpenClare installation found.'
    exit 0
fi
if managed_link; then echo "Remove launcher at $bin"; fi
if [[ -d $root ]]; then echo "Remove managed OpenClare files in $root"; fi
if $dry; then echo 'Dry run complete. No changes made.'; exit 0; fi
if ! $yes; then
    read -r -p 'Remove the listed software? [y/N] ' answer || exit 0
    [[ $answer == [yY] ]] || exit 0
fi
if managed_link; then unlink "$bin"; fi
if [[ -d $root ]]; then
    rm -f -- "$root"/{openclare,version} "$marker"
    rmdir --ignore-fail-on-non-empty -- "$root"
fi
echo 'Managed OpenClare removed.'
