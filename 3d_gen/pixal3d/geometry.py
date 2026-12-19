"""Generate geometry from one cutout or posed views, optionally refining with Hi3D."""
import argparse
import os
import json
import sys
import views
from pathlib import Path
import shutil
import subprocess
import tempfile

import storage

ROOT = Path(__file__).resolve().parent


def engine(args):
    folder = ROOT / "engine"
    env = dict(os.environ, LD_LIBRARY_PATH=str(folder), TRELLIS_NAF_CONV_DIRECT="1")
    return subprocess.run([folder / "trellis-cli", *args], env=env, check=True)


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
    # The generator has exited. Use the same isolated refiner as TRELLIS.2.
    command = [ROOT.parent / "hi3d-refine/run", image.absolute(), coarse.absolute(),
               args.output.absolute(), "--refine", str(args.refine), "--steps", str(args.steps),
               "--tokens", str(args.tokens), "--seed", str(args.seed)]
    result = subprocess.run(command)
    if result.returncode:
        raise SystemExit(result.returncode)


def multiview(args, temp, count):
    # Only these four GGUFs are shared. Single-view flow files are not used.
    shared = {"dinov3.gguf", "ss_dec.gguf", "shape_dec.gguf", "pixal3d_naf.gguf"}
    records = [r for r in storage.FILES if r["name"] in shared]
    records.extend(json.loads((ROOT / "mv_models.json").read_text()))
    storage.require(records)
    command = [sys.executable, "-B", ROOT / "mv/mv_backend.py", storage.BASE / "Pixal3D",
               temp, temp / "mesh.glb", "--count", str(count), "--resolution",
               str(args.resolution or 1024), "--tile", str(args.tile), "--seed", str(args.seed)]
    result = subprocess.run(command)
    if result.returncode:
        raise SystemExit(result.returncode)


def prepare_views(parser, args, folder):
    try:
        return views.prepare(args.views_dir, args.orbit, args.num_views, folder)
    except (OSError, KeyError, ValueError, TypeError) as error:
        parser.error(f"Invalid views: {error}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, prog="pixal3d", formatter_class=argparse.RawDescriptionHelpFormatter,
        usage="pixal3d (IMAGE | --views-dir DIR | --orbit FRONT RIGHT BACK LEFT) OUTPUT [options]",
        epilog="""Examples
  pixal3d cutout.png object.glb
  pixal3d --check-views --views-dir renders
  pixal3d --views-dir renders combined.glb
  pixal3d --orbit front.png right.png back.png left.png orbit.glb
  pixal3d front.png retry.obj --mesh orbit.coarse.glb

Launcher commands
  pixal3d --self-test                 Run software checks without weights
  pixal3d --download [--single-only]  Verify and download missing models""")
    parser.add_argument("image", nargs="?", type=Path, help="single transparent PNG")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--views-dir", "--views_dir", type=Path, help="directory with transforms.json and RGBA views")
    source.add_argument("--orbit", type=Path, nargs=4, metavar=("FRONT", "RIGHT", "BACK", "LEFT"),
                        help="four level 90-degree views using the example 20-degree camera rig")
    parser.add_argument("--num-views", "--num_views", type=int, help="use first N calibrated views")
    parser.add_argument("--check-views", action="store_true", help="check inputs without running either model")
    parser.add_argument("--tile", type=int, default=64, help="multi-view shape decoder tile width")
    parser.add_argument("output", nargs="?", type=Path, help="new .glb, .obj or .ply")
    parser.add_argument("--resolution", type=int, choices=(512, 1024),
                        help="Pixal3D resolution (single default 512, multi default 1024)")
    parser.add_argument("--refine", type=int, choices=(512, 1024, 1536), default=1024,
                        help="Hi3D resolution (default 1024)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mesh", type=Path, help="refine an existing mesh instead of generating one")
    mode.add_argument("--no-refine", action="store_true", help="Pixal3D only")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fov", type=float, help="single-view horizontal FOV, default 49.13 degrees")
    parser.add_argument("--max-tokens", type=int, help="single-view 1024 token budget")
    parser.add_argument("--steps", type=int, default=25, help="Hi3D steps per pass")
    parser.add_argument("--tokens", type=int, default=80000, help="Hi3D sparse token target")
    args = parser.parse_args()
    mv = args.views_dir is not None or args.orbit is not None
    if mv:
        if args.output is None:
            args.output, args.image = args.image, None
        if args.image or args.mesh or args.fov is not None or args.max_tokens is not None:
            parser.error("Use a single output with posed views. Omit image, --mesh, --fov and --max-tokens.")
        if args.tile < 1 or (args.num_views is not None and not args.views_dir):
            parser.error("Use positive --tile and reserve --num-views for --views-dir.")
    elif args.check_views or args.num_views is not None:
        parser.error("Specify --views-dir or --orbit.")
    if args.check_views and args.output:
        parser.error("Omit the output for --check-views.")
    if not args.check_views and (not args.output or (not mv and not args.image)):
        parser.error("Supply an input and a new output file.")
    if args.fov is None:
        args.fov = 49.13
    if args.max_tokens is None:
        args.max_tokens = 32768
    if not 0 < args.fov < 180 or not 0 <= args.seed < 2**31 or args.steps < 1 or min(args.tokens, args.max_tokens) < 1000:
        parser.error("Use a valid field of view, nonnegative 31-bit seed, positive steps and >=1000 tokens")
    if args.check_views:
        with tempfile.TemporaryDirectory() as folder:
            prepare_views(parser, args, Path(folder))
        return
    output = args.output.absolute()
    if output.suffix.lower() not in {".obj", ".ply", ".glb"} or not output.parent.is_dir():
        parser.error("Choose .obj, .ply or .glb in an existing folder")
    coarse_path = args.mesh or output.with_suffix(".coarse.glb")
    targets = [output] if args.mesh or args.no_refine else [output, coarse_path]
    for path in targets:
        if path.exists() or path.is_symlink():
            parser.error(f"Choose another name. File already exists: {path}")
    if not mv and (not args.image.is_file() or (args.mesh and not args.mesh.is_file())):
        parser.error("Check the input file paths")

    from PIL import Image, ImageOps
    import trimesh
    if not args.mesh:
        with tempfile.TemporaryDirectory(dir=output.parent) as temp:
            path = Path(temp)
            if mv:
                count, args.image = prepare_views(parser, args, path)
                multiview(args, path, count)
            else:
                storage.require()
                with Image.open(args.image) as source:
                    image = ImageOps.exif_transpose(source).convert("RGBA")
                lo, hi = image.getchannel("A").getextrema()
                if lo == 255 or hi == 0:
                    parser.error("Use a cutout with a transparent background and visible foreground")
                image.save(path / "input.png")
                engine(["--model", "pixal3d", "--backend", "CUDA", "--no-texture",
                        "--models", storage.BASE / "Pixal3D", "--res", str(args.resolution or 512),
                        "--max-tokens", str(args.max_tokens), "--seed", str(args.seed),
                        "--fov", str(args.fov), "--image", path / "input.png", "--output", path / "mesh.glb"])
            coarse = validate(trimesh.load_mesh(path / "mesh.glb", process=False))
            if args.no_refine:
                save(coarse, output)
                return
            with (path / "mesh.glb").open("rb") as src, coarse_path.open("xb") as dest:
                shutil.copyfileobj(src, dest)
            print(f"Saved {coarse_path}. Use --mesh to retry just Hi3D.", flush=True)
    refine(args.image, coarse_path, args)


if __name__ == "__main__":
    main()
