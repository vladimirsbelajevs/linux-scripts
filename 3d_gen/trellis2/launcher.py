"""Start the CLI, isolating native CUDA errors from the fallback process."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys

APP = Path(__file__).resolve().parent
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
ROOT = Path(os.environ.get("TRELLIS2_ROOT", DATA_HOME / "trellis2-geometry"))
NATIVE_FAILURE = 70


def run_worker(backend, args):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.update(
        TRELLIS2_ROOT=str(ROOT),
        SPARSE_CONV_BACKEND=backend,
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTORCH_ALLOC_CONF="expandable_segments:True",
        HF_HUB_DISABLE_TELEMETRY="1",
        HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
        HF_HUB_DISABLE_XET="1",
    )
    if backend == "flexgemm":
        native = ROOT / "native"
        env.update(
            PYTHONPATH=str(native / "site"),
            TRITON_CACHE_DIR=str(native / "triton-cache"),
            FLEX_GEMM_AUTOTUNE_CACHE_PATH=str(native / ".flex_gemm/autotune_cache.json"),
        )
    return subprocess.run([sys.executable, str(APP / "geometry.py"), *args], env=env).returncode


def launch(mode, args):
    native = mode == "flexgemm" or (mode == "auto" and (ROOT / "native/ready").is_file())
    if not native or "--download" in args or "--help" in args or "-h" in args:
        return run_worker("pytorch", args)
    result = run_worker("flexgemm", args)
    failed = result in (NATIVE_FAILURE, -signal.SIGSEGV, -signal.SIGABRT, -signal.SIGILL)
    if mode == "auto" and (failed or ("--self-test" in args and result == 1)):
        print("Retrying once with PyTorch in a fresh process.", file=sys.stderr)
        return run_worker("pytorch", args)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--backend", choices=("auto", "flexgemm", "pytorch"), default="auto")
    options, rest = parser.parse_known_args()
    status = launch(options.backend, rest)
    sys.exit(status if status >= 0 else 128 - status)
