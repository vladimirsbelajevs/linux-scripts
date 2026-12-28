---
name: trellis2
description: Use the local TRELLIS.2 or trellis2-geometry CLI to generate untextured OBJ or PLY meshes, refine TRELLIS.2 geometry with Hi3D, or diagnose FlexGEMM, PyTorch fallback and decoder memory problems.
---

# TRELLIS.2

Use the installed `trellis2-geometry` launcher for the local geometry pipeline. Explain the command for usage questions. For a generation request, run it and verify the requested deliverable. This runner accepts a single image and writes untextured OBJ or PLY. Treat any requested format conversion or texturing as a separate task.

## Locate the installation

Run the examples in the job directory. Resolve `trellis2-geometry` through Bash’s `PATH` or supply its verified absolute launcher path if it is outside `PATH`. Keep the resolved variables in the same shell for subsequent commands. Follow launcher symlinks to find the managed runtime.

```bash
cli=$(type -P trellis2-geometry) &&
runtime=$(realpath -e -- "$cli") &&
runtime=${runtime%/*} &&
mesh_python="$runtime/.venv/bin/python" &&
hi3d="$runtime/../hi3d-refine/run" &&
[[ -x "$cli" && -x "$mesh_python" ]]
```

If supplying `cli` manually, replace the first assignment and keep the remaining checks. Stop on failure. Verify `"$cli" --help` and use `"$cli" --self-test` for weight-free diagnostics. Before generation, check the configured model mount and library in `$runtime/app/model_store.py` (`SSD` and `MODEL_SUBDIR`) and `$runtime/../hi3d-refine/storage.py`. Reuse the existing model library and verify `"$hi3d"` is executable when refining. Run installation or `--download` only when authorized.

For missing prerequisites, run this check independently of the launcher. Set `skill_file` to the absolute path of the loaded `SKILL.md`. Resolving symlinks finds the checkout above `AI_Skills/trellis2`. For a detached skill, supply the verified checkout root in `gen_root` from the workspace or user configuration. These variables are local to the example. If the checkout cannot be located, report that and use the installed launcher's diagnostics when available.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
project=${gen_root:-"${skill_path%/*}/../.."} &&
[[ -x "$project/setup.sh" && -f "$project/trellis2/setup-trellis2.sh" ]] &&
"$project/setup.sh" trellis2 --check
```

## Check the job

- Prefer a transparent cutout with a clearly opaque subject. For a subject already isolated on pure black, add `--black-bg`. This flag cannot remove a general background.
- Use an existing writable directory. Reserve an unused output path and, for refinement, a matching `.coarse.ply` path. For example, `chair.obj` produces `chair.coarse.ply` before refinement. Use a new stem to avoid collisions.

## Generate

Substitute the actual paths. On the 16 GB RTX 5080, run jobs sequentially. Start with 512 generation, 1024 Hi3D refinement and seed 42 unless the user specifies otherwise.

```bash
"$cli" "cutout.png" "chair.obj" --mode 512 --refine 1024 --seed 42
```

For a preview or a request for the original geometry, skip Hi3D. Only the requested file is written.

```bash
"$cli" "cutout.png" "preview.ply" --mode 512 --no-refine
```

- `--mode` controls generation. Alternatives are `1024`, `1024_cascade` and `1536_cascade`. For memory pressure during sampling, lower the mode. In cascade modes, reducing `--max-tokens` from 32768 can reduce effective resolution. For decoder memory pressure, try `--tile 32`. Zero disables tiling.
- `--steps` controls TRELLIS.2 sampling, default 12. `--refine-steps` controls Hi3D steps per pass, default 25. Hi3D takes `--refine 512`, `1024` or experimental `1536`. Its separate `--tokens` target defaults to 80000.
- Leave `--backend auto` enabled normally. It selects a verified FlexGEMM build when available and retries certain native failures once in a fresh PyTorch process. For persistent native errors, check `"$cli" --backend pytorch --self-test` and use `--backend pytorch` to isolate the problem. Both backends require CUDA.

## Resume and verify

If refinement fails after the coarse mesh is saved, reuse it with the original reference. For a standalone retry without the generator, resolve the installed refiner with `hi3d=$(type -P hi3d-refine)` and stop if unavailable. Preserve Z-up coordinates using `--z-up`. Repeat `--black-bg` if used originally. The standalone command's `--steps` now controls Hi3D.

```bash
"$hi3d" "cutout.png" "chair.coarse.ply" "retry.obj" --z-up --refine 512 --tokens 50000 --seed 42
```

Check exit status and output paths. Load each deliverable with `trimesh.load_mesh(path, process=False)` in the resolved `"$mesh_python"` interpreter. Verify nonempty faces, finite vertices and positive maximum extent. Report paths, face count, seed, mode and refinement settings. Distinguish partial coarse output from a successful refinement.
