# Shared Hi3D v1.0 refinement

Keep the three component folders together under `~/Scripts/3d_gen`. Either generator's setup installs the same `hi3d-refine` command, Python environment, GPU kernels and model library. No separate Hi3D setup is required. Review the [Hi3D license](https://github.com/hi3d-official/Hi3Dv1.0/blob/main/LICENSE) before installing.

## Install

Run either command or both, in any order. Run each as your normal user. Use `--check` for preflight only or `--no-weights` for software and synthetic GPU tests only.

```bash
~/Scripts/3d_gen/setup.sh trellis2
~/Scripts/3d_gen/setup.sh pixal3d
```

The launchers live in `~/.local/bin`. Single-image jobs default to generation at 512, followed by Hi3D at 512 and 1024. Pixal3D multi-view jobs default to generation at 1024 and use frame zero as the reference for the same refinement passes. The coarse mesh stays available if refinement fails. Pass `--no-refine` for generator-only output, `--refine 512` for a lighter refinement or `--refine 1536` for an experimental third pass. Peak VRAM varies with geometry. The synthetic checks do not measure real generation quality or memory.

```bash
trellis2-geometry cutout.png first.obj
pixal3d cutout.png second.glb
```

## Retry without regenerating

Use the original transparent cutout and a matching mesh. Pick a fresh output filename. The refiner keeps the input mesh's bounding-box center and maximum extent. For raw TRELLIS.2 OBJ or PLY meshes, use `--z-up` so the refiner sees the same axes as a Pixal3D GLB. The generator commands handle this automatically.

```bash
hi3d-refine cutout.png first.coarse.ply retry.obj --z-up --refine 512
hi3d-refine cutout.png second.coarse.glb retry.glb --refine 512
```

Use `--tokens 50000` to lower the refinement token target from 80000. Use `--black-bg` for a subject already isolated on black. The standalone command accepts `--steps` for refinement. In the TRELLIS.2 command `--steps` controls generation and `--refine-steps` controls refinement.

## Storage

All weights stay under `/mnt/Samsung_SSD/LLM_Models/3D_Generation/`. Size estimates exclude runtime packages and caches.

| Folder | Contents | Approximate size |
| --- | --- | ---: |
| Hi3D | Shared 512 and 1024 transformers, VAE, DINOv2 Large, CLIP ViT-L/14 and configs | 10.66 GB |
| TRELLIS.2 | PyTorch generator, decoders and timm DINOv3 | 10.06 GB |
| Pixal3D | GGUF generator, decoders, NAF and DINOv3 | 9.94 GB |
| Pixal3D/multiview | Three Tencent multi-view flows and six configurations | 16.45 GB |
| Both generators with shared refinement | Both Pixal3D modes and one Hi3D copy | 47.11 GB |

TRELLIS.2 and Pixal3D have separate generator formats. Both Pixal3D modes share the same four GGUF files for DINOv3, NAF and the two decoders. The multi-view worker reads them in memory. Only the shared runtime reads the Hi3D models. The 1536 pass reuses the 1024 transformer.

Each installer checks the SSD mount. Downloads are serialized and resume from partial files. Hi3D files are checked against the pinned sizes and digests in `models.json` before reuse. Generation runs offline. Run either generator with `--download` after software-only setup, or `hi3d-refine --download` to fetch or verify just the shared files.

## Software and removal

The runtime under `${XDG_DATA_HOME:-$HOME/.local/share}/hi3d-refine` has its own locked Python environment. Both generators use its uv package cache. [Hi3D](https://huggingface.co/hi3d-official/Hi3Dv1.0) uses [visualbruno's tiled decoding and model swapping](https://github.com/visualbruno/ComfyUI-Hi3D) and the pinned PyTorch packed attention kernel. Run `hi3d-refine --self-test` to check the GPU without weights. Run `python3 -B test_shared.py` from this folder to test storage and removal with temporary files.

Close running jobs before updating or removing software. Each generator's uninstaller shows its plan with `--dry-run`. The first removal retains the shared runtime for the other generator. Removing the last generator also removes the managed refiner, launcher and shared uv cache. Both uninstallers preserve SSD weights, source projects and outputs stored outside the managed runtime folders.
