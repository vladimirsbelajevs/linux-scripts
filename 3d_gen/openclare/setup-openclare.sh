#!/usr/bin/env bash
set -euo pipefail
umask 077
check=false
for opt in "$@"; do
    case "$opt" in
        -h|--help) echo "Usage: $0 [--check]"; echo 'Check build tools and any managed installation offline, or install the pinned OpenClare CLI.'; exit 0 ;;
        --check) check=true ;;
        *) echo "Unknown option: $opt" >&2; exit 2 ;;
    esac
done
src=$(dirname -- "$(realpath -- "$0")")
# shellcheck source=lifecycle.sh
source "$src/lifecycle.sh"
rev=f46ae56ad282102d6bb457ddc492f6cef538fabd
release="openclare 0.44.0 ($rev)"
echo "Target: $release"
echo "Launcher: $bin"
for tool in cargo rustc cmake cc c++ make clang flock; do
    command -v "$tool" >/dev/null || { echo "Missing $tool for OpenClare." >&2; exit 1; }
done
rust=$(rustc --version)
cargo --version
echo "$rust"
if [[ $(printf '%s\n' 1.88.0 "${rust#rustc }" | sort -V | head -1) != 1.88.0 ]]; then
    echo 'OpenClare needs Rust 1.88 or newer.' >&2
    exit 1
fi
if ! $check; then mkdir -p "$data"; lock_runtime; fi
check_runtime
if [[ -e $bin || -L $bin ]] && ! managed_link; then
    echo "Existing unrelated launcher at $bin. Stopping." >&2
    exit 1
fi
probe() {
    local presets
    "$1" --help >/dev/null || return 1
    presets=$("$1" presets) || return 1
    [[ $presets == *animation* && $presets == *organic* && $presets == *hard-surface* ]]
}
if [[ -x $root/openclare && -f $root/version ]] &&
   [[ $(cat "$root/version") == "$release" ]] && probe "$root/openclare"; then
    echo 'Managed OpenClare build verified.'
elif $check; then
    if [[ ! -e $root ]] && ! managed_link; then
        echo 'Build tools available. OpenClare is not installed by 3d_gen.'
        exit 0
    fi
    echo 'Incomplete or outdated OpenClare. Rerun setup without --check.' >&2
    exit 1
else
    stage=$(mktemp -d "$data/.openclare-build.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    echo "Building OpenClare in a temporary directory. The final link will be $bin."
    PATH="$(realpath -- "$stage")/bin:$PATH" cargo install --locked --git https://github.com/marcgardent/openclare.git \
        --rev "$rev" --root "$stage" openclare-cli
    probe "$stage/bin/openclare" || { echo 'OpenClare CLI test failed.' >&2; exit 1; }
    printf '%s\n' "$release" > "$stage/version"
    if [[ ! -d $root ]]; then
        mkdir "$root"
        printf '%s\n' 3d-gen-openclare-v1 > "$marker"
    fi
    mv -fT "$stage/bin/openclare" "$root/openclare"
    mv -fT "$stage/version" "$root/version"
fi
if ! managed_link; then
    if $check; then echo 'Missing launcher. Rerun setup without --check.' >&2; exit 1; fi
    mkdir -p "$(dirname -- "$bin")"
    ln -sT "$root/openclare" "$bin"
fi
cat "$root/version"
if [[ $(command -v openclare || true) != "$bin" ]]; then
    echo "Use $bin directly or put its directory first on PATH."
fi
