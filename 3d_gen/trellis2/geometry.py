"""TRELLIS.2, one cutout to an untextured mesh."""
import argparse
import gc
import json
from pathlib import Path
import os
import sys
import time

import timm
import numpy as np
from PIL import Image, ImageOps
import torch
import torch.nn.functional as F
from dual_grid import decode, triangulate
from huggingface_hub.errors import HfHubHTTPError
from safetensors.torch import load_file
from backends import NativeError
from model_store import DINO_NAME, NAMES, files

ROOT = Path(os.environ.get("TRELLIS2_ROOT", Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
os.environ["ATTN_BACKEND"] = os.environ["SPARSE_ATTN_BACKEND"] = "sdpa"
os.environ.setdefault("SPARSE_CONV_BACKEND", "pytorch")
from trellis2 import models
from trellis2.modules import sparse as sp
from torchvision.transforms.functional import normalize
from trellis2.pipelines import Trellis2ImageTo3DPipeline, samplers

class TimmDinoV3(torch.nn.Module):
    """Match the TRELLIS.2 input transform and pre-final-norm token sequence."""
    def __init__(self, checkpoint):
        super().__init__()
        self.image_size = 512
        # The checkpoint is fetched separately. Never let timm contact the Hub.
        self.model = timm.create_model(DINO_NAME, pretrained=False, num_classes=0)
        self.model.load_state_dict(load_file(str(checkpoint)), strict=True)
        # TRELLIS.2 uses unpooled tokens with non-affine layer normalization.
        self.model.norm = torch.nn.Identity()
        self.eval()

    @torch.no_grad()
    def forward(self, images):
        size = self.image_size
        batch = np.stack([np.asarray(im.convert('RGB').resize(
            (size, size), Image.Resampling.LANCZOS), dtype=np.float32) for im in images])
        x = torch.from_numpy(batch).permute(0, 3, 1, 2).to(self.model.cls_token) / 255
        x = normalize(x, [0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        tokens = self.model.forward_features(x)
        # Keep the CLS token and four registers alongside the patch tokens.
        expected = (len(images), 5 + (size // 16)**2, 1024)
        if tuple(tokens.shape) != expected:
            raise RuntimeError(f'Unexpected DINOv3 features {tokens.shape}, expected {expected}')
        return F.layer_norm(tokens, (1024,))

def load_model(paths, name):
    description, weights = paths[name]
    spec = json.loads(description.read_text())
    kw = spec['args']
    if name == 'shape_slat_decoder':
        # Use the upstream network up to the seven raw dual-grid channels.
        # Triangulation runs on CPU after all the tiles have been assembled.
        kw.pop('resolution')
        margin = kw.pop('voxel_margin', 0.5)
        model = models.SparseUnetVaeDecoder(out_channels=7, **kw)
        model.voxel_margin = margin
    else:
        model = getattr(models, spec['name'])(**kw)
    missing, extra = model.load_state_dict(load_file(str(weights)), strict=False)
    missing = set(missing) - {'rope_phases', 'pos_emb'}
    if missing:
        raise RuntimeError(f'{name} missing weights: {sorted(missing)}')
    if extra:
        print(f'{name}: ignored {len(extra)} additional checkpoint entries')
    return model.eval()

def prepare_image(path, black):
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert('RGBA')
    mask = im.getchannel('A')
    if mask.getextrema()[0] == 255:
        if not black:
            raise SystemExit('Use a transparent cutout, or --black-bg for an already isolated subject on black.')
        mask = im.convert('L').point(lambda p: 255 if p > 8 else 0)
    box = mask.point(lambda p: 255 if p > 204 else 0).getbbox()
    if not box:
        raise SystemExit('No opaque foreground found in input.')
    x, y, r, b = box
    s = max(r-x, b-y)
    left, top = (x+r-s)//2, (y+b-s)//2
    im = im.crop((left, top, left+s, top+s))
    result = Image.new('RGB', im.size)
    result.paste(im, mask=im.getchannel('A'))
    return result

def release():
    gc.collect()
    torch.cuda.empty_cache()

@torch.no_grad()
def generate(args):
    im = prepare_image(args.image, args.black_bg)
    dino, cfg, paths = files()
    pipe = Trellis2ImageTo3DPipeline(models={}, low_vram=True)
    pipe.cuda()
    for prefix in ('sparse_structure', 'shape_slat'):
        name = prefix + '_sampler'
        spec = cfg[name]
        setattr(pipe, name, getattr(samplers, spec['name'])(**spec['args']))
        setattr(pipe, name + '_params', spec['params'])
    pipe.shape_slat_normalization = cfg['shape_slat_normalization']
    print('Encoding input', flush=True)
    pipe.image_cond_model = TimmDinoV3(dino)
    low = pipe.get_cond([im], 512)
    high = pipe.get_cond([im], 1024) if args.mode != '512' else None
    pipe.image_cond_model = None
    release()
    for key in NAMES[:2]:
        pipe.models[key] = load_model(paths, key)
    torch.manual_seed(args.seed)
    params = {'steps': args.steps}
    coords = pipe.sample_sparse_structure(low, 64 if args.mode == '1024' else 32, sampler_params=params)
    if not len(coords):
        raise SystemExit('No sparse structure. Try a different input or seed.')
    pipe.models.clear()
    release()
    size = int(args.mode.split('_')[0])
    decoder = load_model(paths, NAMES[2])
    if args.mode.endswith('_cascade'):
        pipe.models[NAMES[2]] = decoder
        latent, size = pipe.sample_shape_slat_cascade(
            low, high, load_model(paths, NAMES[3]), load_model(paths, NAMES[4]),
            512, size, coords, params, args.max_tokens)
        pipe.models.clear()
    else:
        latent = pipe.sample_shape_slat(low if size == 512 else high,
                                        load_model(paths, f'shape_slat_flow_model_{size}'), coords, params)
    del low, high, coords, pipe
    release()
    tile = args.tile if args.tile is not None else (64 if size > 512 else 0)
    print(f'Decoding {size} geometry, {len(latent.feats)} tokens', flush=True)
    margin = decoder.voxel_margin
    c, raw = decode(decoder.cuda(), latent, size, tile)
    del decoder, latent
    release()
    return triangulate(c, raw, size, margin)

@torch.no_grad()
def self_test(device):
    import torchvision
    from trellis2.modules.sparse.attention import sparse_scaled_dot_product_attention
    from trellis2.modules.attention import scaled_dot_product_attention
    # Compare sparse convolution with dense convolution on a small irregular grid.
    torch.manual_seed(42)
    if device == "cuda":
        # The reference convolution and GEMM must use the same precision.
        torch.backends.cudnn.allow_tf32 = False
        torch.backends.cuda.matmul.allow_tf32 = False
    dtype = torch.float16 if device == "cuda" else torch.float32
    # Match the smallest actual decoder width. Exercise neighbor-cache reuse too.
    xyz = torch.cartesian_prod(*[torch.arange(6)] * 3)
    xyz = xyz[torch.arange(len(xyz)) % 5 != 0].to(device=device, dtype=torch.int32)
    coords = F.pad(xyz, (1, 0)).contiguous()
    dense = torch.zeros(1, 64, 6, 6, 6, device=device, dtype=dtype)
    features = torch.randn(len(xyz), 64, device=device, dtype=dtype)
    i, j, k = xyz.long().unbind(1)
    dense[0, :, i, j, k] = features.T
    sparse = sp.SparseTensor(features, coords)
    conv = sp.SparseConv3d(64, 64, 3).to(device=device, dtype=dtype)
    conv.weight.normal_(std=0.02)
    conv.bias.fill_(0.1)
    expected = F.conv3d(dense.float(), conv.weight.float().permute(0,4,1,2,3),
                        conv.bias.float(), padding=1)[0, :, i, j, k].T
    for _ in range(2):
        actual = conv(sparse).feats.float()
        torch.testing.assert_close(actual, expected, atol=0.005, rtol=0.005)
    qkv = torch.randn(len(xyz), 3, 2, 64, device=device, dtype=torch.bfloat16)
    actual = sparse_scaled_dot_product_attention(sparse.replace(qkv)).feats
    torch.testing.assert_close(actual, scaled_dot_product_attention(qkv[None])[0])
    c = torch.tensor([[0,0,0],[0,0,1],[0,1,1],[0,1,0]])
    raw = torch.zeros(4, 7)
    raw[0, 3] = 1
    mesh = triangulate(c, raw, 2, 0.5)
    assert len(mesh.faces) == 2 and len(mesh.vertices) == 4
    print(f'Passed convolution, attention and mesh checks on {device}. '
          f'PyTorch {torch.__version__}, torchvision {torchvision.__version__}')

def main():
    parser = argparse.ArgumentParser(prog='trellis2-geometry',
        description='Generate geometry with TRELLIS.2, one transparent subject per image.',
        epilog='Example: trellis2-geometry cutout.png model.ply --mode 1024')
    parser.add_argument('--backend', choices=['auto','flexgemm','pytorch'], help='launcher backend, default auto with PyTorch fallback')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--download', action='store_true', help='cache or resume model downloads')
    action.add_argument('--self-test', action='store_true', help='test CUDA without loading any weights')
    action.add_argument('--demo', action='store_true', help='run an included image and write trellis-demo.ply')
    parser.add_argument('image', nargs='?', type=Path)
    parser.add_argument('output', nargs='?', type=Path, help='new .ply or .obj file')
    parser.add_argument('--mode', choices=['512','1024','1024_cascade','1536_cascade'], default='512')
    parser.add_argument('--steps', type=int, default=12)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--tile', type=int, help='decoder slab width at quarter resolution, 0 disables tiling')
    parser.add_argument('--max-tokens', type=int, default=32768, help='cascade target, can lower 1536 toward 1024')
    parser.add_argument('--black-bg', action='store_true', help='allow opaque input already isolated on black')
    refine = parser.add_mutually_exclusive_group()
    refine.add_argument('--refine', type=int, choices=[512, 1024, 1536], default=1024,
                        help='Hi3D refinement resolution (default 1024)')
    refine.add_argument('--no-refine', action='store_true', help='save only the TRELLIS.2 mesh')
    parser.add_argument('--refine-steps', type=int, default=25, help='Hi3D steps per pass')
    parser.add_argument('--tokens', type=int, default=80000, help='Hi3D token target')
    args = parser.parse_args()
    hi3d = ROOT.parent / 'hi3d-refine/run'
    if (args.download or args.self_test or args.demo) and (args.image or args.output):
        parser.error('Supply image/output or one action flag.')
    if args.download:
        try:
            files(download=True)
        except HfHubHTTPError as exc:
            code = getattr(exc.response, 'status_code', 'unknown')
            raise SystemExit(f'Public model download failed (HTTP {code}). Retry with --download.') from None
        print('Geometry models are cached. Checking shared Hi3D files.', flush=True)
        os.execv(hi3d, [str(hi3d), '--download'])
    if not torch.cuda.is_available():
        raise SystemExit('CUDA unavailable. Check nvidia-smi and your NVIDIA driver.')
    print(torch.cuda.get_device_name(), 'free GiB:', round(torch.cuda.mem_get_info()[0]/2**30, 2))
    if args.self_test:
        self_test('cuda')
        return
    if args.demo:
        args.image = sorted((ROOT/'assets/example_image').glob('*.webp'))[0]
        args.output = Path('trellis-demo.ply')
    if not args.image or not args.output:
        parser.error('Supply a cutout and output filename, or use --demo.')
    if not args.image.is_file() or args.output.suffix.lower() not in ('.ply', '.obj'):
        parser.error('Use an existing input image and a .ply or .obj output.')
    final = args.output.absolute()
    if not args.no_refine:
        if not hi3d.is_file():
            parser.error('Shared Hi3D is missing. Rerun setup or use --no-refine.')
        if args.refine_steps < 1 or args.tokens < 1000 or not 0 <= args.seed < 2**64:
            parser.error('Use positive refinement steps, >=1000 tokens and a nonnegative 64-bit seed.')
        args.output = final.with_suffix('.coarse.ply')
    if any(p.exists() or p.is_symlink() for p in (args.output, final)) or not final.parent.is_dir():
        parser.error('Choose an unused output path in an existing directory.')
    if args.steps < 1 or args.max_tokens < 1 or (args.tile is not None and args.tile < 0):
        parser.error('Steps and max-tokens must be positive. Tile must be nonnegative.')
    start = time.monotonic()
    try:
        mesh = generate(args)
    except torch.cuda.OutOfMemoryError:
        raise SystemExit('Out of VRAM. Close GPU-heavy apps, try --mode 512, or use --tile 32 for decoder memory.') from None
    data = mesh.export(file_type=args.output.suffix.lower()[1:])
    with args.output.open('xb') as f:
        f.write(data.encode() if isinstance(data, str) else data)
    print(f'{args.output.resolve()}  {len(mesh.faces):,} triangles, '
          f'{time.monotonic()-start:.1f}s, peak PyTorch allocation {torch.cuda.max_memory_allocated()/2**30:.2f} GiB')

    if not args.no_refine:
        # Replace this worker so the CUDA context and all its allocations go away.
        # The launcher only retries native failures during generation.
        command = [str(hi3d), str(args.image.absolute()), str(args.output), str(final),
                   '--z-up', '--refine', str(args.refine), '--steps', str(args.refine_steps),
                   '--tokens', str(args.tokens), '--seed', str(args.seed)]
        if args.black_bg:
            command.append('--black-bg')
        print('Starting Hi3D. The coarse PLY is available for retries.', flush=True)
        os.execv(hi3d, command)


if __name__ == '__main__':
    try:
        main()
    except NativeError as exc:
        print(f'FlexGEMM failed: {exc}', file=sys.stderr)
        raise SystemExit(70) from None
