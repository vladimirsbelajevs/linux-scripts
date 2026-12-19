---
name: trellis2
description: Use the local TRELLIS.2 or trellis2-geometry CLI to generate untextured OBJ or PLY meshes, refine TRELLIS.2 geometry with Hi3D, or diagnose FlexGEMM, PyTorch fallback and decoder memory problems.
---

# TRELLIS.2

Use `~/.local/bin/trellis2-geometry` for the local geometry pipeline. Explain the command for usage questions. For a generation request, run it and verify the requested deliverable. This runner accepts a single image and writes untextured OBJ or PLY. Treat any requested format conversion or texturing as a separate task.

## Check the job

- Prefer a transparent cutout with a clearly opaque subject. For a subject already isolated on pure black, add `--black-bg`. This flag cannot remove a general background.
- Use an existing writable directory. Reserve an unused output path and, for refinement, a matching `.coarse.ply` path. For example, `chair.obj` produces `chair.coarse.ply` before refinement. Use a new stem to avoid collisions.
- Check the launcher and mount at `/mnt/Samsung_SSD`. For missing prerequisites, run `~/Scripts/3d_gen/setup.sh trellis2 --check`. The installed launcher supports `--help` and a weight-free `--self-test`. Run normal setup or `--download` only when installation or downloads are requested. The SSD stores `TRELLIS.2` and shared `Hi3D` under `LLM_Models/3D_Generation/`.

## Generate

Substitute the actual paths. On the 16 GB RTX 5080, run jobs sequentially. Start with 512 generation, 1024 Hi3D refinement and seed 42 unless the user specifies otherwise.

```bash
~/.local/bin/trellis2-geometry "cutout.png" "chair.obj" --mode 512 --refine 1024 --seed 42
```

For a preview or a request for the original geometry, skip Hi3D. Only the requested file is written.

```bash
~/.local/bin/trellis2-geometry "cutout.png" "preview.ply" --mode 512 --no-refine
```

- `--mode` controls generation. Alternatives are `1024`, `1024_cascade` and `1536_cascade`. For memory pressure during sampling, lower the mode. In cascade modes, reducing `--max-tokens` from 32768 can reduce effective resolution. For decoder memory pressure, try `--tile 32`. Zero disables tiling.
- `--steps` controls TRELLIS.2 sampling, default 12. `--refine-steps` controls Hi3D steps per pass, default 25. Hi3D takes `--refine 512`, `1024` or experimental `1536`. Its separate `--tokens` target defaults to 80000.
- Leave `--backend auto` enabled normally. It selects a verified FlexGEMM build when available and retries certain native failures once in a fresh PyTorch process. For persistent native errors, check `~/.local/bin/trellis2-geometry --backend pytorch --self-test` and use `--backend pytorch` to isolate the problem. Both backends require CUDA.

## Resume and verify

If refinement fails after the coarse mesh is saved, reuse it with the original reference. Preserve Z-up coordinates using `--z-up`. Repeat `--black-bg` if used originally. The standalone command's `--steps` now controls Hi3D.

```bash
~/.local/bin/hi3d-refine "cutout.png" "chair.coarse.ply" "retry.obj" --z-up --refine 512 --tokens 50000 --seed 42
```

Check exit status and output paths. Load each deliverable with `trimesh.load_mesh(path, process=False)` in `${XDG_DATA_HOME:-$HOME/.local/share}/trellis2-geometry/.venv/bin/python`. Verify nonempty faces, finite vertices and positive maximum extent. Report paths, face count, seed, mode and refinement settings. Distinguish partial coarse output from a successful refinement.
