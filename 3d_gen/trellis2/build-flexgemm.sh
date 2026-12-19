#!/usr/bin/env bash
# Called by setup in a separate process. Keep the optional extension out of uv's locked venv.
set -euo pipefail
root=${1:?expected installation directory}
arch=${2:?expected CUDA capability}
[[ $root == /* && $arch =~ ^[0-9]+\.[0-9]+$ ]] || exit 2
revision=6dd94a859c26ee8246888502eada3dd8ad85532e
digest=44f979f4b2686e425a22f022bc8cc438ebe8a0dec48f5585246aeaf73430a5b3
archive="$root/native/flex.tar.gz"
python="$root/.venv/bin/python"
mkdir -p "$root/native"
cd "$root/native"
if [[ -z ${CUDA_HOME:-} && -x /opt/cuda/bin/nvcc ]]; then CUDA_HOME=/opt/cuda; fi
if [[ -z ${CUDA_HOME:-} ]]; then
    nvcc=$(command -v nvcc) || { echo 'nvcc not found. Set CUDA_HOME to the CUDA toolkit directory.' >&2; exit 1; }
    CUDA_HOME=$(dirname "$(dirname "$(readlink -f "$nvcc")")")
fi
export CUDA_HOME
export PATH="$root/.venv/bin:$CUDA_HOME/bin:$PATH"
export TORCH_CUDA_ARCH_LIST="$arch" MAX_JOBS="${MAX_JOBS:-2}"
export BUILD_TARGET=cuda
"$CUDA_HOME/bin/nvcc" --version
if ! printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status 2>/dev/null; then
    curl -fsSL --retry 3 "https://codeload.github.com/JeffreyXiang/FlexGEMM/tar.gz/$revision" -o "$archive.part"
    printf '%s  %s\n' "$digest" "$archive.part" | sha256sum --check -
    mv "$archive.part" "$archive"
fi
mkdir -p src wheels
tar -xzf "$archive" --strip-components=1 -C src
# FlexGEMM's setup.py seeds ~/.flex_gemm. Redirect that write to our own directory.
export HOME="$root/native"
uv build --offline --python "$python" --no-build-isolation --wheel --out-dir "$root/native/wheels" ./src
uv pip install --offline --python "$python" --no-deps --reinstall --target "$root/native/site" wheels/flex_gemm-*.whl
