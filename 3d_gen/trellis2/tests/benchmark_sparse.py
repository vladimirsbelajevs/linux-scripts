"""Compare two warmed decoder kernels. Run with the installed environment's Python."""
import os
from pathlib import Path
import statistics
import sys

import torch

data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
root = data / "trellis2-geometry"
if not (root / "native/ready").is_file():
    raise SystemExit("Install and verify FlexGEMM first with ./setup-trellis2.sh --no-weights")
sys.path[:0] = [str(root / "app"), str(root / "native/site")]
os.environ.update(
    TRELLIS2_ROOT=str(root),
    SPARSE_CONV_BACKEND="flexgemm",
    FLEX_GEMM_AUTOTUNE_CACHE_PATH=str(root / "native/.flex_gemm/autotune_cache.json"),
    TRITON_CACHE_DIR=str(root / "native/triton-cache"),
)
import geometry
from backends import pytorch, flexgemm


@torch.no_grad()
def benchmark():
    torch.manual_seed(7)
    print(torch.cuda.get_device_name(), "FP16, 16,384 active voxels, cached neighbors")
    i, j = torch.meshgrid(torch.arange(128), torch.arange(128), indexing="ij")
    coords = torch.stack([i*0, i, j, 16+(i//8+j//16)%2], -1).int().reshape(-1, 4).cuda()
    for inputs, outputs in [(64, 64), (128, 512)]:
        layer = geometry.sp.SparseConv3d(inputs, outputs, 3).cuda().half()
        x = geometry.sp.SparseTensor(torch.randn(len(coords), inputs, device="cuda", dtype=torch.float16), coords)
        results = []
        medians = []
        for backend in [pytorch, flexgemm]:
            for _ in range(3):
                out = backend.sparse_conv3d_forward(layer, x)
            results.append(out.feats)
            torch.cuda.synchronize()
            times = []
            for _ in range(15):
                start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
                start.record()
                out = backend.sparse_conv3d_forward(layer, x)
                end.record()
                end.synchronize()
                times.append(start.elapsed_time(end))
            medians.append(statistics.median(times))
        torch.testing.assert_close(results[0], results[1], atol=0.005, rtol=0.005)
        print(f"{inputs} to {outputs} channels | PyTorch {medians[0]:.3f} ms | "
              f"FlexGEMM {medians[1]:.3f} ms | {medians[0]/medians[1]:.2f}x")


if __name__ == "__main__":
    benchmark()
