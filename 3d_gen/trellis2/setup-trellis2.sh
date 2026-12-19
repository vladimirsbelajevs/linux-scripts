#!/usr/bin/env bash
# TRELLIS.2 geometry only. Linux x86_64, NVIDIA Blackwell. No sudo.
set -Eeuo pipefail
umask 077
root="${XDG_DATA_HOME:-$HOME/.local/share}/trellis2-geometry"
launcher="$HOME/.local/bin/trellis2-geometry"
rev=75fbf0183001ed9876c8dbb35de6b68552ee08bd
digest=65729b2e0d6a96b429379e4cf04c67be38880fcca57e4673e94f300854e75389
project=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
backend=auto
mode=install
help_text() {
    cat <<EOF
Usage: $0 [--check | --no-weights] [--backend auto|flexgemm|pytorch]
  No arguments   Install the CLI, run CUDA checks and cache geometry and shared Hi3D models.
  --check        Inspect prerequisites only. No downloads or changes.
  --no-weights   Install and test the CLI without downloading model weights.
  --backend auto       Try FlexGEMM and fall back to PyTorch (default).
  --backend pytorch    Skip native compilation and use PyTorch.
  --backend flexgemm   Require a working FlexGEMM build during installation.
  --help               Show this message.

Install directory  $root
Command            $launcher
Model folders      /mnt/Samsung_SSD/LLM_Models/3D_Generation/{TRELLIS.2,Hi3D}
Allow about 30 GiB for the runtime and build cache, plus 21 GiB on the SSD.
Re-run to resume or refresh the managed files. Uninstall preserves SSD weights.
Uses public timm DINOv3 ViT-L/16 weights. No account or token required.
DINOv3 license: https://huggingface.co/timm/vit_large_patch16_dinov3.lvd1689m/blob/main/LICENSE.md
Preview removal with ~/Scripts/3d_gen/uninstall.sh trellis2 --dry-run.
No texture models, automatic background removal, server or system packages.
Use transparent cutouts. Run the installed command with --help for examples.
EOF
}
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
while (( $# )); do
    case "$1" in
        --help|-h) help_text; exit 0 ;;
        install) ;;
        --check|--no-weights) [[ $mode == install ]] || fail "Choose one setup mode."; mode=$1 ;;
        --backend) (( $# > 1 )) || fail "Missing backend name."; backend=$2; shift ;;
        --backend=*) backend=${1#*=} ;;
        *) fail "Unknown option $1. See --help." ;;
    esac
    shift
done
case "$backend" in auto|pytorch|flexgemm) ;; *) fail "Invalid backend $backend." ;; esac
for file in pyproject.toml uv.lock .python-version prepare.py geometry.py ../lib/dual_grid.py model_store.py launcher.py run \
            backends/{__init__,pytorch,flexgemm}.py build-flexgemm.sh; do
    [[ -f $project/$file ]] || fail "Missing project file $file. Keep the trellis2 folder together."
done
[[ $EUID != 0 ]] || fail "Run as your normal user, without sudo."
[[ $(uname -sm) == 'Linux x86_64' ]] || fail "This installer targets Linux x86_64."
for cmd in uv nvidia-smi curl tar sha256sum; do
    command -v "$cmd" >/dev/null || fail "Missing $cmd. Install it first."
done
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv ||
    fail "The NVIDIA driver is unavailable."
uv --version
df -h "$HOME"
printf 'Destination: %s\n' "$root"
[[ $root == /* ]] || fail "Set XDG_DATA_HOME to an absolute path."
# shellcheck source=../hi3d/lifecycle.sh
source "$project/../hi3d/lifecycle.sh"
if [[ $mode != --check ]]; then hi_lock setup; fi
if [[ -e $root || -L $root ]]; then
    [[ -d $root && ! -L $root && -O $root && -O $root/.managed-trellis2 && -f $root/.managed-trellis2 && ! -L $root/.managed-trellis2 ]] || fail "Refusing to overwrite $root"
fi
if [[ -e $launcher || -L $launcher ]]; then
    [[ -L $launcher && $(readlink "$launcher") == "$root/run" ]] || fail "Already exists: $launcher"
fi
for item in app app/backends native assets trellis2 .venv uv-cache run models; do
    [[ ! -L $root/$item ]] || fail "Refusing to overwrite a link at $root/$item."
done
hi_check "$mode"
if [[ $mode != --no-weights ]]; then
    command -v python3 >/dev/null || fail "python3 is required for the SSD preflight."
    python3 -I -B "$project/model_store.py" --check
fi
if [[ $backend != pytorch ]]; then
    if [[ -x ${CUDA_HOME:-/opt/cuda}/bin/nvcc ]] || command -v nvcc >/dev/null; then
        printf 'Found the CUDA compiler for the optional FlexGEMM build.\n'
    elif [[ $backend == flexgemm ]]; then
        fail 'FlexGEMM requires nvcc. Set CUDA_HOME or choose --backend auto.'
    else
        printf 'No CUDA compiler detected. PyTorch is available as the fallback.\n'
    fi
fi
if [[ $mode == --check ]]; then
    printf 'Preflight passed. Allow about 30 GiB for software and 21 GiB on the model SSD.\n'
    exit 0
fi
mkdir -p "$root" "$(dirname "$launcher")"
touch "$root/.managed-trellis2" "$root/.uses-hi3d"
hi_install
cd "$root"
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
export PYTHONNOUSERSITE=1 UV_HTTP_TIMEOUT=180
export UV_CACHE_DIR="$hi_root/cache/uv"
trap 'printf "Setup stopped on line %s. Resolve the error and rerun the installer.\n" "$LINENO" >&2' ERR
export UV_PROJECT_ENVIRONMENT="$root/.venv"
py="$root/.venv/bin/python"
archive="microsoft-$rev.tar.gz"
if ! printf '%s  %s\n' "$digest" "$archive" | sha256sum -c --status 2>/dev/null; then
    curl -fL --retry 4 "https://codeload.github.com/microsoft/TRELLIS.2/tar.gz/$rev" -o "$archive.part"
    printf '%s  %s\n' "$digest" "$archive.part" | sha256sum -c - ||
        fail "Source checksum mismatch. The archive was not unpacked."
    mv "$archive.part" "$archive"
fi
printf '\nInstalling CUDA PyTorch and Python packages in %s\n' "$root"
uv sync --locked --project "$project" --python 3.11
uv pip check --python "$py"
# Always regenerate our private copy from the verified archive.
tar -xzf "$archive" --strip-components=1 "TRELLIS.2-$rev/trellis2" \
    "TRELLIS.2-$rev/assets/example_image" "TRELLIS.2-$rev/LICENSE"
"$py" "$project/prepare.py"
mkdir -p app/backends
install -m 600 "$project/../lib/dual_grid.py" "$project/geometry.py" "$project/model_store.py" "$project/launcher.py" app/
install -m 600 "$project"/backends/*.py app/backends/
install -m 700 "$project/run" run

# Verify the fallback independently before trying any optional CUDA build.
./run --backend pytorch --self-test
if [[ -f native/ready ]]; then unlink native/ready; fi
if [[ $backend != pytorch ]]; then
    mkdir -p native
    printf 'Checking FlexGEMM. The initial CUDA build can take several minutes.\n'
    try_native() {
        local arch
        arch=$("$py" -c 'import torch; print("%d.%d" % torch.cuda.get_device_capability())') || return 1
        uv sync --locked --project "$project" --python 3.11 --group native || return 1
        bash "$project/build-flexgemm.sh" "$root" "$arch" || return 1
        ./run --backend flexgemm --self-test || return 1
    }
    if try_native >native/build.log 2>&1; then
        printf 'verified\n' > native/ready
        printf 'FlexGEMM passed the CUDA check and is enabled.\n'
    else
        tail -n 12 native/build.log >&2
        printf 'See %s/native/build.log for diagnostics.\n' "$root" >&2
        if [[ $backend == flexgemm ]]; then fail 'Required FlexGEMM backend failed.'; fi
        printf 'FlexGEMM unavailable. Continuing with PyTorch.\n' >&2
    fi
fi
if [[ ! -L $launcher ]]; then
    ln -s "$root/run" "$launcher"
fi
printf '\nInstalled %s\n' "$launcher"
if [[ $mode == --no-weights ]]; then
    printf 'When ready, download the geometry models with\n  %q --download\n' "$launcher"
else
    if ! ./run --download; then
        printf 'The CLI is installed. Retry model downloads with\n  %q --download\n' "$launcher" >&2
        exit 1
    fi
fi
printf 'Run in a writable directory with\n  %q --demo\n  %q cutout.png mesh.ply --mode 1024\n' "$launcher" "$launcher"
printf 'Try 512 first. Higher resolutions are experimental on 16 GB.\n'
