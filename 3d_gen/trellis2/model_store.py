"""TRELLIS.2 weights live on the mounted Samsung SSD, separately from the runtime."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

SSD = Path("/mnt/Samsung_SSD")
MODEL_SUBDIR = Path("LLM_Models/3D_Generation/TRELLIS.2")

REPO = 'microsoft/TRELLIS.2-4B'
OLD = 'microsoft/TRELLIS-image-large'
DINO_NAME = 'vit_large_patch16_dinov3.lvd1689m'
DINO = 'timm/' + DINO_NAME
DINO_SHA256 = '45172f209c9583c40538afc26b60a07033e6fcc2e8c30228338e6b2e932e7941'
REVISIONS = {
    REPO: 'af44b45f2e35a493886929c6d786e563ec68364d',
    OLD: '25e0d31ffbebe4b5a97464dd851910efc3002d96',
    DINO: '30c1109559f65dea34316b0d4842d35c5771fe11',
}
NAMES = ('sparse_structure_decoder', 'sparse_structure_flow_model',
         'shape_slat_decoder', 'shape_slat_flow_model_512', 'shape_slat_flow_model_1024')


def model_directory(*, download=False, check=False):
    """Check the mount before allowing the Hub to create any directories."""
    if not SSD.is_mount() or SSD.is_symlink():
        raise SystemExit(f"Model SSD unavailable. Mount {SSD} before accessing weights.")
    library = SSD / "LLM_Models"
    cache = SSD / MODEL_SUBDIR
    if not library.is_dir():
        raise SystemExit(f"Model library not found at {library}. Check the SSD mount.")
    parent = library
    for directory in (library, cache.parent, cache):
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise SystemExit(f"Expected a real directory at {directory}.")
        if directory.is_dir():
            parent = directory
    if download or check:
        if not os.access(parent, os.W_OK | os.X_OK):
            raise SystemExit(f"Model directory is not writable: {parent}")
        if download and not check:
            cache.mkdir(parents=True, exist_ok=True)
    elif not cache.is_dir():
        raise SystemExit("Missing model directory. Run trellis2-geometry --download first.")
    return cache


def files(download=False):
    from huggingface_hub import hf_hub_download

    cache = model_directory(download=download)
    print(f'Model cache: {cache}', flush=True)

    def fetch(repo, filename, *, refresh=False):
        kw = dict(repo_id=repo, filename=filename, revision=REVISIONS[repo],
                  cache_dir=str(cache), token=False)
        if not refresh:
            try:
                return Path(hf_hub_download(**kw, local_files_only=True))
            except FileNotFoundError:
                if not download:
                    raise SystemExit('Missing model files. Run trellis2-geometry --download first.')
        print('Downloading', repo, filename, flush=True)
        return Path(hf_hub_download(**kw, force_download=refresh))

    dino = fetch(DINO, 'model.safetensors')
    if download:
        for attempt in range(2):
            with dino.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() == DINO_SHA256:
                    break
            if attempt:
                raise SystemExit('timm DINOv3 checksum failed twice. Check your connection.')
            print('Retrying after a DINOv3 checksum mismatch.')
            dino = fetch(DINO, 'model.safetensors', refresh=True)
        print('Verified timm DINOv3 weights.')
    cfg = json.loads(fetch(REPO, 'pipeline.json').read_text())['args']
    paths = {}
    for key in NAMES:
        rel = cfg['models'][key]
        repo = OLD if rel.startswith(OLD + '/') else REPO
        stem = rel.removeprefix(OLD + '/')
        paths[key] = (fetch(repo, stem + '.json'), fetch(repo, stem + '.safetensors'))
    return dino, cfg, paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check SSD storage without writing any files.")
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    path = model_directory(check=True)
    print(f"Model cache: {path}")
    print(f"Model SSD: {shutil.disk_usage(SSD).free / 2**30:.1f} GiB free, "
          "9.37 GiB of weights for a fresh download.")
