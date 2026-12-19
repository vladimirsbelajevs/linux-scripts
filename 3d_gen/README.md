# Local 3D generation

Run either script from `~/Scripts/3d_gen`. With no arguments, each script offers a choice of TRELLIS.2 or Pixal3D. You can also name the generator directly.

| Task | TRELLIS.2 | Pixal3D |
| --- | --- | --- |
| Check requirements | `./setup.sh trellis2 --check` | `./setup.sh pixal3d --check` |
| Install | `./setup.sh trellis2` | `./setup.sh pixal3d` |
| Preview removal | `./uninstall.sh trellis2 --dry-run` | `./uninstall.sh pixal3d --dry-run` |
| Uninstall | `./uninstall.sh trellis2` | `./uninstall.sh pixal3d` |

Normal setup downloads the selected generator and shared Hi3D models. Review the [Hi3D license](https://github.com/hi3d-official/Hi3Dv1.0/blob/main/LICENSE) before installing. Use `--no-weights` for software and GPU checks only. Rerun normal setup to finish downloading later. For a list of options, use `./setup.sh --help` or `./uninstall.sh --help`.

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

## What stays after removal

Removing Pixal3D removes both of its backends together.

Both uninstallers keep all models in `/mnt/Samsung_SSD/LLM_Models/3D_Generation/`. Removing one generator keeps the other working. Removing the last one also removes the shared Hi3D software and uv cache. Close active jobs before uninstalling.

Keep this folder together. The separate uv projects preserve each component's dependency versions. See the [TRELLIS.2 guide](trellis2/README.md), [Pixal3D guide](pixal3d/README.md) and [shared Hi3D guide](hi3d/README.md) for generation settings, prerequisites and tests.
