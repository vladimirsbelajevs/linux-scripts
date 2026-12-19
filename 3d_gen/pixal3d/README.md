# Pixal3D with Hi3D refinement on an RTX 5080

Turn one transparent cutout or several posed views of one object into untextured geometry. Single-image generation defaults to 512 and multi-view generation to 1024. After the generator exits, Hi3D v1.0 refines the mesh at 512 and 1024 using the first image. It keeps both outputs so you can compare them. Keep the sibling [hi3d](../hi3d/README.md) folder beside this project. TRELLIS.2 and Pixal3D can each be installed first. Both use the same refiner.

## Install

Review the [Hi3D Open License Agreement](https://github.com/hi3d-official/Hi3Dv1.0/blob/main/LICENSE) before installing. The [Pixal3D project](https://github.com/TencentARC/Pixal3D), [DINOv3 encoder](https://huggingface.co/timm/vit_large_patch16_dinov3.lvd1689m/blob/main/LICENSE.md) and other components have their own terms.

Use a normal user account on Linux x86-64 with an NVIDIA driver supporting CUDA 13, uv, Python 3, gcc, flock, curl, tar and coreutils. Allow about 20 GiB on the runtime drive and 36 GiB on the Samsung SSD for weights. The first GPU test can take several minutes while CUDA compiles kernels.

```bash
cd ~/Scripts/3d_gen
./setup.sh pixal3d --check
./setup.sh pixal3d
```

The check prints the detected GPU, paths and required model space without installing. Normal setup installs software, tests kernels and downloads the models. Use `--no-weights` to skip model downloads and run normal setup later. Rerunning setup checks existing files and resumes partial downloads. Setup never asks for a Hugging Face login. Generation runs offline.

| Storage under /mnt/Samsung_SSD/LLM_Models/3D_Generation/ | Contents | Decimal GB |
| --- | --- | ---: |
| Pixal3D/ | Three geometry flows, NAF upsampler, shared decoders and public DINOv3 GGUF | 9.94 |
| Hi3D/ | Hi3D v1.0, DINOv2 Large and CLIP ViT-L/14 | 10.66 |
| Pixal3D/multiview/ | Three Tencent multi-view flows and six JSON configurations | 16.45 |
| Total from exact file sizes | 28 files including configurations | 37.05 |

The default installation covers both modes. With Hi3D already present, Pixal3D adds 26.39 GB. To download just the single-image models and Hi3D (20.59 GB), use `./setup.sh pixal3d --single-only`. This still installs and tests both backends. Later run `~/.local/bin/pixal3d --download` to add missing weights. Repeating setup reuses verified files.

Both modes use the same DINOv3, NAF and two decoder GGUF files. The multi-view worker reads those tensors into memory without saving conversions. It only adds the files in [mv_models.json](mv_models.json). The shared Hi3D runtime and weights also serve TRELLIS.2. No texture, automatic masking or camera estimation models are fetched.

## Generate from multiple views

Use transparent square cutouts of the same object with consistent framing. Keep the original camera framing and padding. Use the front view first. Choose a new output name. The generator combines the selected views into one coarse mesh. Hi3D uses frame zero for the refinement pass.

### Calibrated views

Put two or more images and `transforms.json` in a folder like `renders/`. Follow [Tencent's example](https://github.com/TencentARC/Pixal3D/blob/f7cf38429b0bd264f1995f0f8743a88b1c728b94/assets/mv_images/example/transforms.json). Each entry in `frames` needs a relative `file_path` inside the folder and a rigid 4×4 Blender camera-to-world `transform_matrix` (Z-up world, camera looks along local −Z with +Y up). The canonical front camera is at (0,−d,0). Set horizontal `camera_angle_x` in radians globally or per frame. Positive `mesh_scale` defaults to 1. All frames are used unless you select the first N with `--num-views N`.

```bash
~/.local/bin/pixal3d --check-views --views-dir renders
~/.local/bin/pixal3d --views-dir renders model.glb
```

### Four-view shortcut

For level views spaced 90° apart, the shortcut assumes Tencent's example rig with a 20° horizontal field of view, distance 3.1192 and mesh scale 1. Use front, right, back and left, in that order. For different cameras use calibrated views. Neither mode estimates poses from ordinary photos.

```bash
~/.local/bin/pixal3d --check-views --orbit front.png right.png back.png left.png
~/.local/bin/pixal3d --orbit front.png right.png back.png left.png orbit.glb
```

The check takes no output path or weights. It checks the files and camera data, but cannot verify that each pose matches the photo. For a smaller preview add `--resolution 512 --no-refine`. If decoding runs out of GPU memory try `--tile 32`. To retry refinement alone use `~/.local/bin/pixal3d front.png retry.obj --mesh orbit.coarse.glb --refine 512`.

## Generate from one cutout

Run the following from the directory containing the cutout. Choose unused names. Replace `~/.local/bin/pixal3d` with `pixal3d` if that directory is on PATH.

```bash
~/.local/bin/pixal3d cutout.png object.glb
```

Compare `object.coarse.glb` with `object.glb`. Both generators can also use the standalone command `hi3d-refine cutout.png object.coarse.glb retry.glb --refine 512`. Hi3D may add plausible details or remove small parts. It relies on the coarse silhouette, so check the first mesh before spending more time refining it. Use a single centered object with a transparent background. The final output can also be OBJ or PLY.

| Goal | Command after the launcher name |
| --- | --- |
| Preview only | `cutout.png preview.glb --no-refine` |
| Retry Hi3D with less VRAM | `cutout.png retry.ply --mesh object.coarse.glb --refine 512 --tokens 50000` |
| Refine a matching external mesh | `cutout.png refined.obj --mesh input.glb` |
| Higher resolution first stage | `cutout.png detailed.glb --resolution 1024` |
| Inspect GPU support without weights | `--self-test` |

If Pixal3D at 1024 runs out of memory, return to 512 or lower `--max-tokens` from 32768. Hi3D has its own `--tokens` setting and an experimental `--refine 1536` third pass. Peak VRAM varies with geometry. The 16 GB target is experimental until tested with real weights. A wrong perspective can distort the shape. Set `--fov` in degrees to change the default 49.13° horizontal field of view.

## Implementation and tests

- The pinned Linux CUDA build of [trellis.cpp v0.8.1](https://github.com/pwilkin/trellis.cpp/releases/tag/v0.8.1) runs its [Pixal3D backend](https://github.com/pwilkin/trellis.cpp/blob/main/docs/pixal3d/README.md) with [Pixal3D GGUFs](https://huggingface.co/vegax87/Pixal3D) and [shared GGUFs](https://huggingface.co/ilintar/trellis2-gguf). This handles single images. The generator uses ggml CUDA. FlexGEMM and the earlier Python timm loader remain in the separate TRELLIS.2 project.
- Multi-view uses [Tencent's Pixal3D pipeline](https://github.com/TencentARC/Pixal3D/tree/f7cf38429b0bd264f1995f0f8743a88b1c728b94) and [NAF](https://github.com/valeoai/NAF). Setup adapts a private copy for offline geometry inference, local GGUF loading, PyTorch attention and sparse convolution, and tiled mesh decoding. The 512 preview exits before the high-resolution stage. These local adaptations have synthetic tests. Trained-weight output and memory usage still need verification on this GPU.
- [Hi3D v1.0](https://huggingface.co/hi3d-official/Hi3Dv1.0) uses [visualbruno's tiled decoder and model swapping](https://github.com/visualbruno/ComfyUI-Hi3D). The launcher imports just the inference code without installing ComfyUI. The private source copy uses the pinned PyTorch build's packed CUDA attention kernel to avoid compiling flash-attn. Changes to PyTorch require retesting this interface.
- The runtime uses Python 3.11 and `uv.lock`. The synthetic GPU check exercises attention, voxelization and tiled decoding. Test the file handling and retry logic with `"${XDG_DATA_HOME:-$HOME/.local/share}/pixal3d-geometry/.venv/bin/python" -B test_workflow.py` from this folder. These checks do not measure generation quality or actual model memory requirements.

## Remove software

Close running jobs, then preview and confirm removal.

```bash
cd ~/Scripts/3d_gen
./uninstall.sh pixal3d --dry-run
./uninstall.sh pixal3d
```

Removal covers both Pixal3D backends, the managed launcher and private runtime under `${XDG_DATA_HOME:-$HOME/.local/share}/pixal3d-geometry`. The Hi3D runtime, launcher and shared uv cache remain while TRELLIS.2 is installed. The last generator removes them. Keep personal files outside the runtime. The SSD model library, source scripts, shared Python installation and separate TRELLIS.2 project are preserved.
