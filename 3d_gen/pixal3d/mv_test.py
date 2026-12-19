"""Weight-free exercise of Tencent's real projection, sampling and cascade code."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
from mv_backend import (torch, models, samplers, Pixal3DMVImageTo3DPipeline, from_gguf,
                        DinoV3ProjMultiViewFeatureExtractor, NAF)
from mv_attention import CrossAttention


class TinyEncoder(torch.nn.Module):
    config = SimpleNamespace(num_register_tokens=4, hidden_size=16, patch_size=2)

    def forward_features(self, x):
        patches = torch.nn.functional.avg_pool2d(x, 2).flatten(2).transpose(1, 2)
        return torch.nn.functional.pad(patches, (0, 13, 5, 0))


class Structure(torch.nn.Module):
    def forward(self, sample):
        grid = sample.new_zeros(1, 1, 32, 32, 32)
        grid[:, :, 13:15, 14:17, 15:18] = 1
        return grid


class Shape(torch.nn.Module):
    def upsample(self, latent, upsample_times):
        return latent.coords * 16


def check_gguf():
    import gguf
    layer = torch.nn.Conv3d(2, 4, 3)
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "probe.gguf"
        out = gguf.GGUFWriter(file, "probe")
        weight = layer.weight.detach().half().numpy()
        out.add_tensor("weight", weight.reshape(8, 3, 3, 3))
        out.add_tensor("bias", layer.bias.detach().numpy())
        out.write_header_to_file()
        out.write_kv_data_to_file()
        out.write_tensors_to_file()
        out.close()
        loaded = from_gguf(torch.nn.Conv3d(2, 4, 3), file)
        torch.testing.assert_close(loaded.weight, layer.weight.half().float())


@torch.no_grad()
def check(device="cuda"):
    torch.manual_seed(3)
    check_gguf()
    # Check neighborhood windows independently, including a clamped boundary.
    q = torch.randn(1, 8, 24, 20, device=device)
    k = torch.randn(1, 8, 12, 10, device=device)
    v = torch.randn(1, 16, 12, 10, device=device)
    y = CrossAttention(8, 2)(q, k, v)
    for i, j in ((0, 0), (12, 8), (23, 19)):
        a, b = max(0, min(3, i//2-4)), max(0, min(1, j//2-4))
        keys, values = (x[0, :, a:a+9, b:b+9].reshape(2, -1, 81) for x in (k, v))
        logits = q[0, :, i, j].reshape(2, 1, 4) @ keys / 2
        expected = (logits.softmax(-1) @ values.transpose(1, 2)).flatten()
        torch.testing.assert_close(y[0, :, i, j], expected, atol=1e-4, rtol=1e-4)
    dino, naf = TinyEncoder(), NAF().eval()
    def cond(grid, up):
        mod = DinoV3ProjMultiViewFeatureExtractor(dino, image_size=24, grid_resolution=grid,
                                                 use_naf_upsample=up, naf_target_size=24)
        if up:
            mod.naf_model = naf
        return mod.eval()

    opts = dict(model_channels=96, num_blocks=1, num_heads=2, mlp_ratio=2,
                cond_channels=16, image_attn_mode="proj", share_mod=True, pe_mode="rope",
                initialization="scaled", qk_rms_norm=True, qk_rms_norm_cross=True,
                dtype="bfloat16" if device == "cuda" else "float32")
    networks = dict(sparse_structure_decoder=Structure(), shape_slat_decoder=Shape(),
                    sparse_structure_flow_model=models.SparseStructureFlowModel(
                        resolution=3, in_channels=8, out_channels=8, **opts))
    for size in (512, 1024):
        networks[f"shape_slat_flow_model_{size}"] = models.ElasticSLatFlowModel(
            resolution=size//16, in_channels=8, out_channels=8, proj_in_channels=32, **opts)
    sampler = samplers.FlowEulerGuidanceIntervalSampler(sigma_min=1e-5)
    params = dict(steps=1, guidance_strength=2, guidance_rescale=0.5,
                  guidance_interval=[0.6, 1.0], rescale_t=3)
    pipe = Pixal3DMVImageTo3DPipeline(
        networks, sparse_structure_sampler=sampler, shape_slat_sampler=sampler, low_vram=True,
        sparse_structure_sampler_params=params, shape_slat_sampler_params=params,
        shape_slat_normalization=dict(mean=[0.]*8, std=[1.]*8),
        image_cond_model_ss=cond(3, False), image_cond_model_shape_512=cond(32, True),
        image_cond_model_shape_1024=cond(64, True))
    pipe.to(torch.device(device))
    views = dict(images={24: torch.rand(1, 2, 3, 24, 24)}, camera_angle_x=torch.full((1,2), 0.6),
                 camera_distance=torch.full((1,2), 2.), mesh_scale=1.,
                 transform_matrix=torch.tensor([[[[1,0,0,0],[0,0,-1,-2],[0,1,0,0],[0,0,0,1]],
                                                  [[0,0,1,2],[1,0,0,0],[0,1,0,0],[0,0,0,1]]]],dtype=torch.float32))
    for mode, expected_size in (("512", 512), ("1024_cascade", 1024)):
        latent, size = pipe.run_mv(views, seed=3, pipeline_type=mode)
        if size != expected_size or latent.feats.shape != (18, 8) or not torch.isfinite(latent.feats).all():
            raise RuntimeError(f"Bad multi-view cascade result at {mode}")
    print("Passed two-view synthetic cascade, neighborhood attention and GGUF checks.")


if __name__ == "__main__":
    check()
