#!/usr/bin/env bash
# Sourced by the two generators. The installation markers are the consumer list.
hi_src=$(dirname -- "$(realpath -- "${BASH_SOURCE[0]}")")
hi_data=${XDG_DATA_HOME:-$HOME/.local/share}
hi_root=$hi_data/hi3d-refine
hi_bin=$HOME/.local/bin/hi3d-refine
hi_marker=$hi_root/.managed-hi3d

hi_lock() {
    # Serialize both installers and removers without creating a persistent lockfile.
    if [[ $1 == setup ]]; then mkdir -p "$hi_data"; fi
    if [[ -d $hi_data ]]; then
        exec 9< "$hi_data"
        flock -x 9
    fi
}

hi_owned() {
    [[ -d $hi_root && ! -L $hi_root && -O $hi_root && -f $hi_marker &&
       ! -L $hi_marker && -O $hi_marker && $(cat "$hi_marker") == hi3d-refine-v1 ]]
}

hi_linked() {
    [[ -L $hi_bin && $(readlink -- "$hi_bin") == "$hi_root/run" ]]
}

hi_check() {
    local tool file
    for tool in flock gcc python3; do
        command -v "$tool" >/dev/null || { echo "Missing $tool for Hi3D." >&2; return 1; }
    done
    for file in pyproject.toml uv.lock prepare.py models.json storage.py run refine.py packed_attention.py self_test.py; do
        [[ -f $hi_src/$file ]] || { echo "Missing $hi_src/$file" >&2; return 1; }
    done
    if [[ -e $hi_root || -L $hi_root ]]; then
        hi_owned || { echo "Unmanaged Hi3D runtime at $hi_root" >&2; return 1; }
    fi
    for file in .venv cache cache/uv hi_runner run .managed-hi3d source.tar.gz; do
        [[ ! -L $hi_root/$file ]] || { echo "Unexpected link at $hi_root/$file" >&2; return 1; }
    done
    if [[ -e $hi_bin || -L $hi_bin ]]; then
        hi_linked || { echo "Existing unrelated launcher at $hi_bin" >&2; return 1; }
    fi
    echo "Shared Hi3D runtime: $hi_root"
    echo "Review the Hi3D license in $hi_src/README.md before installing."
    if [[ $1 != --no-weights ]]; then python3 -I -B "$hi_src/storage.py"; fi
}

hi_install() (
    set -euo pipefail
    local hi_rev=03dea7e366ba951d7475f3f1c8a71596a87f913c
    local hash=5660f0886ef3738aa7b094ca01003ecaf7e52dba826576fac2594e51ab71955a
    local hi_archive=$hi_root/source.tar.gz stage
    mkdir -p "$hi_root" "$(dirname "$hi_bin")"
    printf '%s\n' hi3d-refine-v1 > "$hi_marker"
    unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
    export UV_PROJECT_ENVIRONMENT="$hi_root/.venv" UV_CACHE_DIR="$hi_root/cache/uv"
    uv sync --locked --project "$hi_src" --python 3.11
    stage=$(mktemp -d "$hi_root/stage.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    if ! printf '%s  %s\n' "$hash" "$hi_archive" | sha256sum -c --status 2>/dev/null; then
        curl -q --proto '=https' -fL --retry 3 --progress-bar -o "$stage/source.tar.gz" \
            "https://codeload.github.com/visualbruno/ComfyUI-Hi3D/tar.gz/$hi_rev"
        printf '%s  %s\n' "$hash" "$stage/source.tar.gz" | sha256sum -c
        mv "$stage/source.tar.gz" "$hi_archive"
    fi
    mkdir "$stage/hi_runner"
    tar -xzf "$hi_archive" --strip-components=1 -C "$stage/hi_runner"
    "$hi_root/.venv/bin/python" -B "$hi_src/prepare.py" "$stage/hi_runner"
    if [[ -d $hi_root/hi_runner ]]; then mv "$hi_root/hi_runner" "$stage/old"; fi
    mv "$stage/hi_runner" "$hi_root/hi_runner"
    install -m 600 "$hi_src"/{storage.py,models.json,packed_attention.py,refine.py,self_test.py} "$hi_root/"
    install -m 700 "$hi_src/run" "$hi_root/run"
    "$hi_root/run" --self-test
    if [[ ! -L $hi_bin ]]; then ln -s "$hi_root/run" "$hi_bin"; fi
)

hi_removal() {
    local app=$1 other=$2 action=$3
    [[ -f $hi_data/$app/.uses-hi3d && ! -L $hi_data/$app/.uses-hi3d ]] || return 0
    if [[ -e $hi_data/$other/.uses-hi3d || -L $hi_data/$other/.uses-hi3d ]]; then
        if [[ $action == preview ]]; then echo "Keeping shared Hi3D for $other."; fi
        return 0
    fi
    if ! hi_owned; then
        echo "Leaving missing or unmanaged Hi3D runtime untouched."
        return 0
    fi
    if [[ $action == preview ]]; then
        echo "Last generator. Remove shared Hi3D runtime and cache at $hi_root"
        if hi_linked; then echo "Remove $hi_bin"; fi
    elif [[ $action == remove ]]; then
        if hi_linked; then unlink -- "$hi_bin"; fi
        rm -rf --one-file-system -- "$hi_root"
    fi
}
