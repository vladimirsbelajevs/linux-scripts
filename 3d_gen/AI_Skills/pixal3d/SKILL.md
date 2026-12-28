---
name: pixal3d
description: Use the local Pixal3D CUDA CLI for untextured GLB, OBJ or PLY geometry from one cutout, multiple calibrated views with transforms.json or a four-view orbit. Use for Pixal3D generation, Hi3D refinement of a saved mesh, camera checks and GPU memory troubleshooting.
---

# Pixal3D

For usage questions, explain the relevant command. For generation, run one job at a time on the 16 GB RTX 5080 and verify the mesh. Use the same installed launcher for both backends. Both produce geometry only and require transparent backgrounds.

## Locate the installation

Run the examples in the job directory. Resolve `pixal3d` through Bash’s `PATH` or supply its verified absolute launcher path if it is outside `PATH`. Keep the resolved variables in the same shell for subsequent commands. Follow launcher symlinks to find the managed runtime.

```bash
cli=$(type -P pixal3d) &&
runtime=$(realpath -e -- "$cli") &&
runtime=${runtime%/*} &&
mesh_python="$runtime/.venv/bin/python" &&
hi3d="$runtime/../hi3d-refine/run" &&
[[ -x "$cli" && -x "$mesh_python" ]]
```

If supplying `cli` manually, replace the first assignment and keep the remaining checks. Stop on failure. Verify `"$cli" --help` and use `"$cli" --self-test` for weight-free diagnostics. Before generation, check the configured model mount and library in `$runtime/storage.py` (`SSD` and `BASE`). Reuse the existing model library and verify `"$hi3d"` is executable when refining. Run installation or `--download` only when authorized.

For missing prerequisites, run this check independently of the launcher. Set `skill_file` to the absolute path of the loaded `SKILL.md`. Resolving symlinks finds the checkout above `AI_Skills/pixal3d`. For a detached skill, supply the verified checkout root in `gen_root` from the workspace or user configuration. These variables are local to the example. If the checkout cannot be located, report that and use the installed launcher's diagnostics when available.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
project=${gen_root:-"${skill_path%/*}/../.."} &&
[[ -x "$project/setup.sh" && -f "$project/pixal3d/setup-pixal3d.sh" ]] &&
"$project/setup.sh" pixal3d --check
```

## Check the job

- The default installation covers both modes and the shared Hi3D used by TRELLIS.2. If installed with `--single-only`, the additional multi-view weights need 16.45 GB.
- Check that each image has visible foreground and actual transparency. Preserve the originals. The launcher cannot remove backgrounds. Choose a writable output directory and unused filenames. With refinement, reserve both the output and its sibling `.coarse.glb`.
- Choose inputs by camera information. Prefer calibrated poses when available. For arbitrary photos without poses, ask for camera data or confirmation of a matching orbit. Never silently assign arbitrary angles, merge images into a collage or drop views.

## Multiple views of one object

Use consistent square cutouts of the same subject, appearance and scale. Preserve framing and padding. Do not recrop each camera independently. Place the front view first. Tencent's multi-view pipeline combines all selected views for geometry. Shared Hi3D uses only the first image to refine that mesh.

For two or more calibrated views, use a folder containing `transforms.json` and the images. Require a `frames` array with relative `file_path` and a rigid 4×4 Blender camera-to-world `transform_matrix` for each frame. Use Z-up world coordinates, camera looking along local −Z with +Y up, front camera at (0,−d,0). Set horizontal `camera_angle_x` in radians globally or per frame. Optional positive `mesh_scale` defaults to 1. Use `--num-views N` to select the first N only when intended.

```bash
"$cli" --check-views --views-dir "renders"
"$cli" --views-dir "renders" "chair.glb"
```

For `--orbit`, keep the camera level (0° elevation) and supply the views in this order, measuring azimuth around the object from the front.

| Input | View | Azimuth |
| --- | --- | ---: |
| 1 | Front | 0° |
| 2 | Right | 90° |
| 3 | Back | 180° |
| 4 | Left | 270° |

This shortcut assumes a 20° horizontal field of view, camera distance 3.1192 and mesh scale 1. It does not estimate camera poses.

```bash
"$cli" --check-views --orbit "front.png" "right.png" "back.png" "left.png"
"$cli" --orbit "front.png" "right.png" "back.png" "left.png" "orbit.glb"
```

Run the matching check first, omitting the output. It verifies files and camera data, but cannot tell whether the images match the poses. Multi-view defaults to the 1024 cascade. For a smaller preview add `--resolution 512 --no-refine`. If decoding runs out of memory, try `--tile 32`. Reserve `--fov` and `--max-tokens` for single-image generation.

## Single image

```bash
"$cli" "cutout.png" "object.glb" --resolution 512 --refine 1024 --seed 42
"$cli" "cutout.png" "preview.ply" --no-refine
```

Default generation is 512. Use `--resolution 1024` for finer geometry. On memory pressure lower `--max-tokens` from 32768 or return to 512. If perspective looks distorted, check framing and `--fov` in degrees (default 49.13). Compare variants with the same seed and new output names.

## Refine and verify

Both modes default to seed 42 and Hi3D at 1024. Use `--no-refine` to save just the requested mesh. Hi3D defaults to 25 steps per pass and 80000 target tokens. Use `--refine 512` for a lighter pass. Treat `--refine 1536` as experimental.

If refinement fails or needs another pass, reuse the coarse mesh with the original first image. Omit multi-view options and `--no-refine`.

```bash
"$cli" "front.png" "retry.obj" --mesh "orbit.coarse.glb" --refine 512 --tokens 50000 --seed 42
```

Pixal3D outputs Y-up meshes. For raw Z-up TRELLIS.2 meshes use the shared `"$hi3d"` launcher with `--z-up`.

Check exit status and expected files. Use `trimesh.load_mesh(path, process=False)` in the resolved `"$mesh_python"` interpreter to verify nonempty faces, finite vertices and positive maximum extent. Report the output paths, face count, selected views, seed and resolutions. If only a coarse file survived, identify it and explain the failed stage.
