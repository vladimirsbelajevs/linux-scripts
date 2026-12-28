# Local 3D generation

Run either script from `~/Scripts/3d_gen`. With no arguments, each script offers a choice of TRELLIS.2, Pixal3D or OpenClare. You can also name the tool directly.

| Task | TRELLIS.2 | Pixal3D | OpenClare |
| --- | --- | --- | --- |
| Check requirements | `./setup.sh trellis2 --check` | `./setup.sh pixal3d --check` | `./setup.sh openclare --check` |
| Install | `./setup.sh trellis2` | `./setup.sh pixal3d` | `./setup.sh openclare` |
| Preview removal | `./uninstall.sh trellis2 --dry-run` | `./uninstall.sh pixal3d --dry-run` | `./uninstall.sh openclare --dry-run` |
| Uninstall | `./uninstall.sh trellis2` | `./uninstall.sh pixal3d` | `./uninstall.sh openclare` |

Generator setup downloads the selected generator and shared Hi3D models. Review the [Hi3D license](https://github.com/hi3d-official/Hi3Dv1.0/blob/main/LICENSE) before installing. Use `--no-weights` for software and GPU checks only. Rerun normal setup to finish downloading later. For a list of options, use `./setup.sh --help` or `./uninstall.sh --help`.

Install both generators in either order. The second setup verifies and reuses the shared Hi3D weights. Pixal3D includes both the single-image and Tencent multi-view geometry backends. Allow 37.05 GB for Pixal3D with Hi3D, 20.72 GB for TRELLIS.2 with Hi3D, or about 47.11 GB for everything. To defer the extra 16.45 GB of multi-view weights, run `./setup.sh pixal3d --single-only`. Software and build files use additional space on the runtime drive.

## Generate from a transparent cutout

Run the installed command from a directory where you want the output saved. Each command saves a coarse mesh and a refined mesh. Add `--no-refine` to skip Hi3D.

```bash
~/.local/bin/trellis2-geometry cutout.png first.obj
~/.local/bin/pixal3d cutout.png second.glb
```

## Generate from multiple views

Use a folder of transparent images with known camera poses in `transforms.json`. Check the inputs first. See the [Pixal3D guide](pixal3d/README.md) for the camera format and four-view shortcut. Hi3D refines the combined mesh with the first image.

```bash
~/.local/bin/pixal3d --check-views --views-dir renders
~/.local/bin/pixal3d --views-dir renders combined.glb
```

## Retopologize with OpenClare

Run `./setup.sh openclare --check` for an offline prerequisite check. It also checks the executable and presets when installed. Run `./setup.sh openclare` to build the [OpenClare 0.44.0 CLI](https://github.com/marcgardent/openclare/releases/tag/v0.44.0) from a pinned Git commit with Cargo's locked dependencies. On Arch, use Rust 1.88 or later with Cargo, plus base-devel, CMake and Clang with libclang. The build needs network access on the first run. A healthy current build is reused.

The installer links `~/.local/bin/openclare` directly to the binary under `${XDG_DATA_HOME:-$HOME/.local/share}/openclare-cli`. The adjacent `version` file records the release and commit. No Blender extension, GPU, SSD model mount or Hi3D setup is needed. Use `openclare --help` and `openclare presets` to inspect the available options.

For production, fit the high-poly master in Blender first. See the [OpenClare skill](AI_Skills/openclare/SKILL.md) for guide files, remeshing and validation before UVs and baking.

## What stays after removal

Removing OpenClare leaves the project skills, Cargo caches, any separately installed Blender extension and both generators untouched.

Removing Pixal3D removes both of its backends together.

Both uninstallers keep all models in `/mnt/Samsung_SSD/LLM_Models/3D_Generation/`. Removing one generator keeps the other working. Removing the last one also removes the shared Hi3D software and uv cache. Close active jobs before uninstalling.

Keep this folder together. The separate uv projects preserve each component's dependency versions. See the [TRELLIS.2 guide](trellis2/README.md), [Pixal3D guide](pixal3d/README.md) and [shared Hi3D guide](hi3d/README.md) for generation settings, prerequisites and tests.

Run `python3 openclare/test_workflow.py` for offline OpenClare lifecycle tests in a temporary home. The tests simulate Cargo so they can exercise build failures without downloading dependencies.
