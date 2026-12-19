"""Refine a coarse mesh using the original reference image and shared Hi3D models."""
import argparse
from pathlib import Path
import storage


def validate(mesh):
    import numpy as np
    if not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or mesh.extents.max() <= 0:
        raise ValueError("Invalid or empty mesh")
    return mesh


def save(mesh, output):
    suffix = output.suffix.lower()[1:]
    data = validate(mesh).export(file_type=suffix)
    with output.open("xb") as stream:
        stream.write(data.encode() if isinstance(data, str) else data)
    print(f"Saved {output} ({len(mesh.faces):,} faces)", flush=True)


def refine(image, coarse, args):
    import torch
    from hi_runner.hi3d_pipeline import ComfyHi3DPipeline, RefineOptions

    root = storage.BASE / "Hi3D"
    pipe = ComfyHi3DPipeline.from_pretrained(
        root / "Hi3Dv1.0", local_files_only=True,
        dino_model_id=root / "dinov2-large", clip_model_id=root / "clip-vit-large-patch14")
    pipe.setup_device(torch.device("cuda"), "model_swap")
    pipe.configure(RefineOptions(tiled_decode=True, scheduler="heun"))
    pipe.prepare_for_run()

    def progress(event):
        if event.step == 1 or event.step % 5 == 0:
            print(f"Hi3D pass {event.pass_index + 1}/{event.num_passes}, "
                  f"step {event.step}/{event.num_inference_steps}", flush=True)

    pipe.progress_callback = progress
    with torch.inference_mode():
        mesh = validate(pipe(image, coarse, resolution=args.refine, seed=args.seed,
                             num_inference_steps=args.steps, max_tokens=args.tokens).mesh)
    print(f"Hi3D peak CUDA allocation {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")
    mesh.apply_translation(-mesh.bounds.mean(axis=0))
    mesh.apply_scale(float(coarse.extents.max() / mesh.extents.max()))
    mesh.apply_translation(coarse.bounds.mean(axis=0))
    return mesh


def main():
    parser = argparse.ArgumentParser(prog="hi3d-refine", description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("mesh", type=Path, help="existing coarse GLB, OBJ or PLY")
    parser.add_argument("output", type=Path, help="new GLB, OBJ or PLY")
    parser.add_argument("--refine", choices=(512, 1024, 1536), type=int, default=1024)
    parser.add_argument("--steps", type=int, default=25)
    parser.add_argument("--tokens", type=int, default=80000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--black-bg", action="store_true", help="input is isolated on black")
    parser.add_argument("--z-up", action="store_true", help="input and output use TRELLIS.2 Z-up coordinates")
    args = parser.parse_args()
    if args.steps < 1 or args.tokens < 1000 or not 0 <= args.seed < 2**64:
        parser.error("Use positive steps, at least 1000 tokens and a nonnegative 64-bit seed.")
    if not args.image.is_file() or not args.mesh.is_file():
        parser.error("Check the image and coarse mesh paths.")
    if (args.output.suffix.lower() not in {'.obj', '.glb', '.ply'} or args.output.exists()
            or args.output.is_symlink() or not args.output.parent.is_dir()):
        parser.error("Choose an unused .glb, .obj or .ply name in an existing folder.")
    storage.require()
    import trimesh
    from PIL import Image, ImageOps
    with Image.open(args.image) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
    if args.black_bg and image.getchannel("A").getextrema()[0] == 255:
        image.putalpha(image.convert("L").point(lambda p: 255 if p > 8 else 0))
    lo, hi = image.getchannel("A").getextrema()
    if lo == 255 or hi == 0:
        parser.error("Use a cutout with a transparent background or --black-bg.")
    mesh = validate(trimesh.load_mesh(args.mesh, process=False))
    if args.z_up:
        # Match the Y-up GLB convention used by the Pixal3D exporter.
        mesh.apply_transform([[1,0,0,0], [0,0,1,0], [0,-1,0,0], [0,0,0,1]])
    result = refine(image, mesh, args)
    if args.z_up:
        result.apply_transform([[1,0,0,0], [0,0,-1,0], [0,1,0,0], [0,0,0,1]])
    save(result, args.output)


if __name__ == "__main__":
    main()
