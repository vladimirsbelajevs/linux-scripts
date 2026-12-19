"""Small CUDA regression test. Does not read the user's model library."""

import torch
import trimesh
from torch.nn.functional import scaled_dot_product_attention
from hi_runner.hi3d_pipeline import ComfyHi3DPipeline, RefineOptions
from sparc3d.models.conditioners.image import ImageConditioner
from sparc3d.models.autoencoders.config import build_sparconv_vae
from sparc3d.nn.sparse import SparseTensor
from sparc3d.ops import adaptive_vox
from packed_attention import flash_attn_varlen_kvpacked_func


@torch.inference_mode()
def check():
    torch.manual_seed(42)
    print("Testing Hi3D CUDA kernels on", torch.cuda.get_device_name(), flush=True)
    q = torch.randn(17, 2, 96, device="cuda", dtype=torch.float16)
    kv = torch.randn(18, 2, 2, 96, device="cuda", dtype=q.dtype)
    offsets = torch.tensor([0, 5, 17], device="cuda", dtype=torch.int32)
    result = flash_attn_varlen_kvpacked_func(q, kv, offsets, offsets + offsets.new_tensor([0, 0, 1]), 12, 13)
    for a, b, c in [(0, 5, 5), (5, 17, 18)]:
        k, v = kv[a:c].unbind(1)
        expected = scaled_dot_product_attention(*(x.float().transpose(0, 1) for x in (q[a:b], k, v)))
        torch.testing.assert_close(result[a:b].float(), expected.transpose(0, 1), atol=0.003, rtol=0.003)
    device = torch.device("cuda")
    voxels = adaptive_vox(trimesh.creation.icosphere(), resolution=64, target_num=80000, device=device)
    if not len(voxels):
        raise RuntimeError("Voxelization failed")
    coords = torch.cartesian_prod(torch.arange(1), *[torch.arange(14, 18)]*3).int().cuda()
    latent = SparseTensor(feats=torch.randn(64, 32, device=device), coords=coords)
    vae = build_sparconv_vae({"type": "SparconvVAE",
                              "decoder_cfg": {"type": "PTv3MeshDecoder", "z_channels": 32}})
    pipe = ComfyHi3DPipeline(transformer_512=torch.nn.Identity(), transformer_1024_loader=lambda: None,
                             vae=vae, scheduler=None, conditioner=torch.nn.Identity())
    pipe.setup_device(device, "model_swap")
    pipe.configure(RefineOptions())
    decoded = pipe._decode_latents(latent, 64)
    if not len(decoded.feat) or not torch.isfinite(decoded.feat).all():
        raise RuntimeError("Invalid synthetic decoder result")
    print("Passed attention, voxelization and tiled decoder tests. No trained weights used.")


if __name__ == "__main__":
    check()
