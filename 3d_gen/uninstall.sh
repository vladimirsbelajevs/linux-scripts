#!/usr/bin/env bash
set -euo pipefail
root=$(dirname -- "$(realpath -- "$0")")
# shellcheck source=lib/dispatch.sh
source "$root/lib/dispatch.sh"
dispatch_generator "$root" uninstall "$@"
