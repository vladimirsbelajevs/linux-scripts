"""Prepare the pinned Hi3D inference files in the private runtime."""
from pathlib import Path
import sys

folder = Path(sys.argv[1])
# Only the two pipeline modules are needed. Do not execute ComfyUI's node registration.
(folder / "__init__.py").write_text("")
lib = folder / "Hi3D-1.0/sparc3d"
for name in ("nn/sparse/attention/full_attn.py", "models/autoencoders/blocks.py"):
    source = lib / name
    original = source.read_text()
    if original.count("import flash_attn") != 1:
        raise SystemExit(f"Unexpected attention API in {source}")
    source.write_text(original.replace("import flash_attn", "import packed_attention as flash_attn"))
