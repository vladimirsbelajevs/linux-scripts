"""Private offline worker for TencentARC/Pixal3D's posed-view geometry cascade."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace

os.environ.update(ATTN_BACKEND="sdpa", SPARSE_ATTN_BACKEND="sdpa", SPARSE_CONV_BACKEND="pytorch",
                  PYTORCH_ALLOC_CONF="expandable_segments:True", HF_HUB_OFFLINE="1",
                  TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
import numpy as np
import torch
import timm
from gguf import GGUFReader
from safetensors.torch import load_file
from inference_mv import IMAGE_COND_CONFIGS, load_views, check_main_view
from pixal3d import models
from pixal3d.pipelines import Pixal3DMVImageTo3DPipeline, samplers
from pixal3d.trainers.flow_matching.mixins.image_conditioned_proj import DinoV3ProjMultiViewFeatureExtractor
from src.model.naf import NAF
from dual_grid import decode, triangulate


def from_gguf(model, path):
    """Undo trellis.cpp's lossless 5-D shape flattening in RAM. No converted cache."""
    state = model.state_dict()
    reader = GGUFReader(str(path), mode="c")
    seen = set()
    with torch.no_grad():
        for tensor in reader.tensors:
            if tensor.name not in state:
                continue
            dst = state[tensor.name]
            data = tensor.data
            if data.dtype not in (np.float32, np.float16) or data.size != dst.numel():
                raise ValueError(f"Incompatible tensor {tensor.name} in {path}")
            dst.copy_(torch.from_numpy(data).reshape_as(dst))
            seen.add(tensor.name)
    missing = state.keys() - seen
    if missing:
        raise ValueError(f"Missing tensors in {path}: {sorted(missing)[:5]}")
    return model.eval().requires_grad_(False)


def extractor(stage, dino, naf):
    config = dict(IMAGE_COND_CONFIGS[stage], model_name=dino)
    obj = DinoV3ProjMultiViewFeatureExtractor(**config)
    if obj.use_naf_upsample:
        obj.naf_model = naf
    return obj.eval()


def load_networks(root, cfg, resolution):
    nets = {}
    for key in ("sparse_structure_decoder", "shape_slat_decoder", "sparse_structure_flow_model",
                "shape_slat_flow_model_512", "shape_slat_flow_model_1024"):
        if resolution == 512 and key.endswith("_1024"):
            continue
        base = root / "multiview" / cfg["models"][key]
        spec = json.loads(base.with_suffix(".json").read_text())
        kwargs = spec["args"]
        if key == "shape_slat_decoder":
            kwargs.pop("resolution")
            net = models.SparseUnetVaeDecoder(out_channels=7, **kwargs)
            nets[key] = from_gguf(net, root / "shape_dec.gguf")
        elif key == "sparse_structure_decoder":
            nets[key] = from_gguf(models.SparseStructureDecoder(**kwargs), root / "ss_dec.gguf")
        else:
            if not base.stem.endswith("_mv"):
                raise ValueError("Expected Tencent multi-view checkpoint")
            net = getattr(models, spec["name"])(**kwargs)
            missing, _ = net.load_state_dict(load_file(str(base.with_suffix(".safetensors"))), strict=False)
            if set(missing) - {"rope_phases", "pos_emb"}:
                raise ValueError(f"Missing flow tensors in {base}: {missing[:5]}")
            nets[key] = net.eval().requires_grad_(False)
    return nets


def build_pipeline(root, resolution):
    cfg = json.loads((root / "multiview/pipeline_mv.json").read_text())["args"]
    dino = timm.create_model("vit_large_patch16_dinov3.lvd1689m", pretrained=False, num_classes=0)
    # Tencent uses non-affine layer_norm on tokens before the learned final norm.
    dino.norm = torch.nn.Identity()
    dino.config = SimpleNamespace(patch_size=16, hidden_size=1024, num_register_tokens=4)
    from_gguf(dino, root / "dinov3.gguf")
    naf = from_gguf(NAF(), root / "pixal3d_naf.gguf")
    kwargs = {}
    for key in ("sparse_structure_sampler", "shape_slat_sampler"):
        spec = cfg[key]
        kwargs[key] = getattr(samplers, spec["name"])(**spec["args"])
        kwargs[key + "_params"] = spec["params"]
    for stage in ("ss", "shape_512", "shape_1024"):
        kwargs["image_cond_model_" + stage] = extractor(stage, dino, naf)
    pipe = Pixal3DMVImageTo3DPipeline(
        models=load_networks(root, cfg, resolution), low_vram=True,
        shape_slat_normalization=cfg["shape_slat_normalization"], **kwargs)
    pipe.to(torch.device("cuda"))
    return pipe


@torch.no_grad()
def generate(args):
    if not torch.cuda.is_available():
        raise SystemExit("Pixal3D multi-view requires CUDA.")
    sizes = (512,) if args.resolution == 512 else (512, 1024)
    views = load_views(str(args.views), num_views=args.count, image_sizes=sizes)
    check_main_view(views)
    print("Loading the local Tencent multi-view geometry models", flush=True)
    pipe = build_pipeline(args.models, args.resolution)
    latent, size = pipe.run_mv(views, seed=args.seed,
                               pipeline_type="512" if args.resolution == 512 else "1024_cascade")
    decoder = pipe.models["shape_slat_decoder"]
    del pipe, views
    torch.cuda.empty_cache()
    coords, raw = decode(decoder.cuda(), latent, size, args.tile)
    # ProjGridMV's raw grid is already Y-up, +Z front like our single-image GLBs.
    mesh = triangulate(coords, raw, size, 0.5)
    with args.output.open("xb") as stream:
        stream.write(mesh.export(file_type="glb"))
    print(f"Multi-view peak CUDA allocation {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path)
    parser.add_argument("views", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--resolution", type=int, choices=(512, 1024), required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--tile", type=int, required=True)
    try:
        generate(parser.parse_args())
    except torch.cuda.OutOfMemoryError:
        raise SystemExit("Multi-view ran out of VRAM. Retry with --resolution 512 or --tile 32.") from None
