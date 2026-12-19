#!/usr/bin/env bash
set -euo pipefail
umask 077
src=$(dirname -- "$(realpath -- "$0")")
root="${XDG_DATA_HOME:-$HOME/.local/share}/pixal3d-geometry"
bin="$HOME/.local/bin/pixal3d"
mode=install
selection=()
manifests=(--manifest "$src/models.json")
for arg in "$@"; do
    case "$arg" in
        --help|-h)
            echo "Usage: $0 [--check | --no-weights] [--single-only]"
            echo 'Both backends share Hi3D. --single-only skips the extra 16.45 GB of multi-view weights.'
            exit 0 ;;
        install) ;;
        --check|--no-weights)
            [[ $mode == install ]] || { echo 'Choose one setup mode.' >&2; exit 2; }
            mode=$arg ;;
        --single-only) selection=(--single-only) ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done
if (( ! ${#selection[@]} )); then manifests+=(--manifest "$src/mv_models.json"); fi
[[ $EUID != 0 && $(uname -sm) == 'Linux x86_64' && $root == /* ]] || {
    echo 'Run as your regular Linux x86-64 user with absolute XDG paths.' >&2; exit 1;
}
for tool in uv python3 curl tar sha256sum nvidia-smi gcc; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
# shellcheck source=../hi3d/lifecycle.sh
source "$src/../hi3d/lifecycle.sh"
if [[ $mode != --check ]]; then hi_lock setup; fi
if [[ -L $root || -L $root/.managed-pixal3d || ( -e $root && ! -f $root/.managed-pixal3d ) ]] ||
   [[ -f $root/.managed-pixal3d && $(cat "$root/.managed-pixal3d") != pixal3d-geometry-v1 ]]; then
    echo "Unmanaged runtime at $root. Stopping." >&2; exit 1
fi
if [[ -e $bin || -L $bin ]]; then
    [[ -L $bin && $(readlink -- "$bin") == "$root/run" ]] || {
        echo "Existing unrelated launcher at $bin" >&2; exit 1;
    }
fi
echo "Runtime: $root"
echo "Launcher: $bin"
echo 'Review the model licenses in README.md before installation.'
hi_check "$mode"
for file in ../lib/dual_grid.py ../trellis2/backends/pytorch.py prepare_mv.py mv_backend.py mv_attention.py mv_test.py views.py mv_models.json; do
    [[ -f $src/$file ]] || { echo "Missing file: $src/$file" >&2; exit 1; }
done
if [[ $mode != --no-weights ]]; then
    echo "Combined download for selected Pixal3D models and shared Hi3D"
    python3 -I -B "$hi_src/storage.py" "${manifests[@]}" --manifest "$hi_src/models.json"
fi
if [[ $mode == --check ]]; then exit 0; fi
mkdir -p "$root" "$(dirname "$bin")"
printf '%s\n' pixal3d-geometry-v1 > "$root/.managed-pixal3d"
touch "$root/.uses-hi3d"
hi_install
export UV_PROJECT_ENVIRONMENT="$root/.venv" UV_CACHE_DIR="$hi_root/cache/uv"
uv sync --locked --project "$src" --python 3.11
stage=$(mktemp -d "$root/stage.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
fetch() {
    local url=$1 hash=$2 file=$3
    curl -q --proto '=https' -fL --retry 3 --progress-bar -o "$file" "$url"
    printf '%s  %s\n' "$hash" "$file" | sha256sum -c
}
if [[ ! -f $root/engine/.v0.8.1 || ! -x $root/engine/trellis-cli ]]; then
    fetch https://github.com/pwilkin/trellis.cpp/releases/download/v0.8.1/trellis-cuda-linux-x64.tar.gz \
        5257d222a7a4becb9a125aa80b24328f91da22987777d86b312bad4ab237edae "$stage/cuda.tar.gz"
    mkdir "$stage/engine"
    tar -xzf "$stage/cuda.tar.gz" -C "$stage/engine"
    touch "$stage/engine/.v0.8.1"
    if [[ -d $root/engine ]]; then mv "$root/engine" "$stage/previous-engine"; fi
    mv "$stage/engine" "$root/engine"
fi
# Only the private runtime is modified. Keep both upstream notices alongside the code.
pix_rev=f7cf38429b0bd264f1995f0f8743a88b1c728b94
naf_rev=37f2dfc180f2de53d98bd601109c0da0dd6b0f43
cache_source() {
    local file=$1 url=$2 hash=$3
    if ! printf '%s  %s\n' "$hash" "$root/$file" | sha256sum -c --status 2>/dev/null; then
        fetch "$url" "$hash" "$stage/$file"
        mv "$stage/$file" "$root/$file"
    fi
}
cache_source pixal-source.tar.gz "https://codeload.github.com/TencentARC/Pixal3D/tar.gz/$pix_rev" \
    0eeeb947f0657d56a6b96fe873049b226a6e46e6e2060d904c57ae4ea6f2a2ec
cache_source naf-source.tar.gz "https://codeload.github.com/valeoai/NAF/tar.gz/$naf_rev" \
    2afa7c146823a4518b7885418f1aabf537b0d8492d07dd60a98bf34333b21e47
mkdir "$stage/mv"
tar -xzf "$root/pixal-source.tar.gz" --strip-components=1 -C "$stage/mv" \
    "Pixal3D-$pix_rev"/{pixal3d,inference_mv.py,LICENSE,NOTICE}
tar -xzf "$root/naf-source.tar.gz" --strip-components=1 -C "$stage/mv" \
    "NAF-$naf_rev"/{src/layers,src/model/naf.py}
tar -xOf "$root/naf-source.tar.gz" "NAF-$naf_rev/LICENSE" > "$stage/mv/NAF-LICENSE"
"$root/.venv/bin/python" -B "$src/prepare_mv.py" "$stage/mv"
install -m 600 "$src"/{mv_backend.py,mv_attention.py,mv_test.py,../lib/dual_grid.py} "$stage/mv/"
"$root/.venv/bin/python" -B "$stage/mv/mv_test.py"
if [[ -d $root/mv ]]; then mv "$root/mv" "$stage/previous-mv"; fi
mv "$stage/mv" "$root/mv"
install -m 600 "$hi_src/storage.py" "$src"/{models.json,mv_models.json,views.py,geometry.py} "$root/"
install -m 700 "$src/run" "$root/run"
help=$(LD_LIBRARY_PATH="$root/engine" "$root/engine/trellis-cli" --help 2>&1) || true
[[ $help == *pixal3d* ]] || { echo "Pixal3D CLI unavailable" >&2; exit 1; }
if [[ $mode == install ]]; then "$root/run" --download "${selection[@]}"; fi
if [[ ! -L $bin ]]; then ln -s "$root/run" "$bin"; fi
echo "Ready. Run $bin --help"
