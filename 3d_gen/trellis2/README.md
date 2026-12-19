# TRELLIS.2 geometry on CachyOS

Generate an untextured OBJ or PLY from a single cutout on an NVIDIA GPU. This project uses Microsoft's [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) with a public [timm DINOv3 ViT-L/16 checkpoint](https://huggingface.co/timm/vit_large_patch16_dinov3.lvd1689m). Downloads are anonymous. The [DINOv3 license](https://huggingface.co/timm/vit_large_patch16_dinov3.lvd1689m/blob/main/LICENSE.md) applies.

## Install

Keep the sibling [hi3d](../hi3d/README.md) folder beside this project. Both generators use one refiner. Review the [Hi3D license](https://github.com/hi3d-official/Hi3Dv1.0/blob/main/LICENSE) before installing. Run as your normal user. Allow about 30 GiB on the runtime drive for software and build files, plus 21 GiB on the model SSD. You need Linux x86-64, a working NVIDIA driver, Python 3 for preflight, uv, curl, gcc, flock, tar and standard GNU utilities. FlexGEMM also uses a CUDA toolkit with nvcc and a compatible C++ compiler. The fallback runs on the GPU with the PyTorch CUDA runtime.

```bash
cd ~/Scripts/3d_gen
./setup.sh trellis2 --check
./setup.sh trellis2
```

Setup syncs Python 3.11 dependencies from `uv.lock`, verifies the Microsoft source archive, and tests PyTorch on the GPU. It builds [FlexGEMM](https://github.com/JeffreyXiang/FlexGEMM) from a pinned, checksum-verified source archive for the detected GPU. It enables the extension only after its sparse convolution passes a comparison with a dense reference. Compilation and the first Triton runs can take several minutes.

| Setup option | Effect |
| --- | --- |
| `--no-weights` | Install and check the software now. Run `trellis2-geometry --download` later. |
| `--backend auto` | Try FlexGEMM and keep PyTorch available. This is the default. |
| `--backend pytorch` | Skip the native build and select PyTorch. |
| `--backend flexgemm` | Stop setup if the native build or GPU test fails. |

Run setup again after editing the project or changing toolkits. Cached model files are reused. The installed launcher lives in `~/.local/bin`. If this directory is outside your PATH, use `~/.local/bin/trellis2-geometry` directly.

## Model storage

Setup and `trellis2-geometry --download` put the six weights and their configuration files in the same Hugging Face cache that inference reads.

```text
/mnt/Samsung_SSD/LLM_Models/3D_Generation/TRELLIS.2/
```

The two shape flows, sparse structure flow, two decoders and timm DINOv3 encoder total **10.06 GB (9.37 GiB)**. The 1536 cascade reuses the 512 and 1024 weights. This excludes the Python environment, CUDA libraries and build caches, which stay on the runtime drive. No texture checkpoints are downloaded.

Keep the SSD mounted for setup, downloads and generation. If it is unavailable, the program stops before writing model files. You can still run setup with `--no-weights` and use `--self-test` without it. To see the disk usage, run `du -sh /mnt/Samsung_SSD/LLM_Models/3D_Generation/TRELLIS.2`.

Hi3D adds 10.66 GB in the adjacent `Hi3D/` directory, shared with Pixal3D. Both installers and both `--download` commands verify and reuse these files. The Hi3D runtime has its own environment and uses a shared uv package cache.

## Generate a mesh

Work in a directory where you want the output saved. The demo writes `trellis-demo.ply`. Pick unused output names for subsequent jobs.

```bash
trellis2-geometry --demo
trellis2-geometry cutout.png preview.ply --mode 512 --no-refine
trellis2-geometry cutout.png object.obj --mode 1024 --seed 42
trellis2-geometry cutout.png fallback.ply --backend pytorch --refine 512
```

By default `object.obj` is the Hi3D result, with the original TRELLIS.2 mesh saved as `object.coarse.ply`. The generator releases its CUDA context before refinement. Hi3D defaults to 1024. Use `--refine 512` for a lighter run, `--refine 1536` for an experimental extra pass or `--no-refine` to skip Hi3D. Use `--refine-steps` and `--tokens` for the refiner. To retry just Hi3D, run `hi3d-refine cutout.png object.coarse.ply retry.obj --z-up --refine 512`.

Use a transparent cutout, or add `--black-bg` for an opaque image already isolated on black. The runner omits background removal and textures. It offloads models between stages, tiles high-resolution shape decoding and triangulates on the CPU. Generation uses the local model cache.

Start with 512 on a 16 GB GPU. The other modes are `1024`, `1024_cascade` and `1536_cascade`. Memory use depends on the subject. If the decoder runs out of memory, try `--tile 32`. If sampling runs out of memory, lower the resolution. Microsoft lists 24 GB as its hardware minimum.

## Check the backend

```bash
trellis2-geometry --self-test
trellis2-geometry --backend flexgemm --self-test
trellis2-geometry --backend pytorch --self-test
```

The first command reports the automatically selected backend. Auto mode retries a failed native convolution once in a new PyTorch process, which restarts the job. Explicit backend choices disable this retry. Input errors and ordinary CLI failures do not trigger it. Check `native/build.log` under the install directory for build diagnostics. Set `CUDA_HOME` to the toolkit directory or `MAX_JOBS=1` to reduce peak compile memory.

## Maintain the project

The source directory holds the uv project. Runtime files live under `${XDG_DATA_HOME:-$HOME/.local/share}/trellis2-geometry`. The two are separate so uninstallation preserves your project. Python packages are locked. The native extension builds against that exact PyTorch environment and installs into a separate private directory. The native compiler and driver come from your system.

- `model_store.py` checks the drive and manages pinned model downloads and offline lookups.
- `geometry.py` handles conditioning, sampling and mesh export.
- `launcher.py` selects the backend and handles process isolation.
- `backends/` contains the sparse convolution implementations.
- `prepare.py` adapts the private Microsoft source copy for SDPA, geometry-only imports and backend dispatch.
- `build-flexgemm.sh` builds the optional native wheel.

Run these from the TRELLIS.2 component directory. Unit tests use the Python standard library. The optional benchmark needs an installed, verified FlexGEMM backend. It measures two warmed sparse convolutions with cached neighbors, excluding first-run compilation, sampling and mesh processing.

```bash
cd ~/Scripts/3d_gen/trellis2
uv lock --check
python3 -m unittest discover -s tests -v
root="${XDG_DATA_HOME:-$HOME/.local/share}/trellis2-geometry"
"$root/.venv/bin/python" tests/benchmark_sparse.py
```

## Uninstall

Close running jobs first. Preview the paths and run the removal command. It prompts unless you add `--yes`. The external SSD library is always preserved, even if the drive is disconnected. The optional `--keep-models` flag also preserves any legacy cache in the old runtime directory.

```bash
cd ~/Scripts/3d_gen
./uninstall.sh trellis2 --dry-run
./uninstall.sh trellis2
```

Removal covers the managed launcher, runtime, native build and tuning caches. The shared Hi3D runtime, launcher and uv cache remain while Pixal3D is installed. The last generator removes them. Keep personal files outside those managed directories. Shared uv interpreters, system packages, unrelated launchers and the source project remain in place.
