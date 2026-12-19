"""Adapt a freshly extracted, checksum-verified Microsoft checkout in the install directory."""
from pathlib import Path
def edit(path, old, new):
    path = Path('trellis2') / path
    src = path.read_text()
    if src.count(old) != 1:
        raise RuntimeError(f'Unexpected upstream code in {path}')
    path.write_text(src.replace(old, new))
# Delay texture, mesh repair and rendering imports. No such code runs in this CLI.
mesh = 'representations/mesh/base.py'
edit(mesh, 'import cumesh\nfrom flex_gemm.ops.grid_sample import grid_sample_3d', '')
edit(mesh, '        vertex_attrs = grid_sample_3d(', '        from flex_gemm.ops.grid_sample import grid_sample_3d\n        vertex_attrs = grid_sample_3d(')
p = Path('trellis2') / mesh
p.write_text(p.read_text().replace('        mesh = cumesh.CuMesh()', '        import cumesh\n        mesh = cumesh.CuMesh()'))
edit('modules/sparse/config.py', "['xformers', 'flash_attn', 'flash_attn_3']", "['sdpa', 'xformers', 'flash_attn', 'flash_attn_3']")
edit('modules/sparse/attention/full_attn.py', "    if config.ATTN == 'xformers':", """
    if config.ATTN == 'sdpa':
        if len(q_seqlen) != 1 or len(kv_seqlen) != 1:
            raise ValueError('This geometry runner supports one image at a time')
        if num_all_args == 1:
            q, k, v = qkv.unbind(dim=1)
        elif num_all_args == 2:
            k, v = kv.unbind(dim=1)
        out = torch.nn.functional.scaled_dot_product_attention(
            *(t.transpose(0, 1).unsqueeze(0) for t in (q, k, v))
        ).squeeze(0).transpose(0, 1).contiguous()
    elif config.ATTN == 'xformers':""")
# No sampler history is needed for inference.
edit('pipelines/samplers/flow_euler.py',
     '            ret.pred_x_t.append(out.pred_x_prev)\n            ret.pred_x_0.append(out.pred_x_0)', '')

# TRELLIS dispatches sparse convolutions to modules named conv_<backend>.
edit("modules/sparse/config.py", "env_sparse_conv_backend in ['none', 'spconv', 'torchsparse', 'flex_gemm']",
     "env_sparse_conv_backend in ['pytorch', 'flexgemm', 'none', 'spconv', 'torchsparse', 'flex_gemm']")
for backend in ("pytorch", "flexgemm"):
    module = Path("trellis2/modules/sparse/conv") / f"conv_{backend}.py"
    module.write_text(f"from backends.{backend} import sparse_conv3d_init, sparse_conv3d_forward\n")
