"""Memory-bounded sparse decoding and triangulation for both PyTorch pipelines."""
import numpy as np
import torch
import torch.nn.functional as F
import trimesh

def triangulate(coords, raw, size, margin):
    # Same corner order and learned diagonal selection as Microsoft's O-Voxel.
    # Work in batches on the CPU to avoid building an N x 3 x 4 x 3 GPU array.
    c = coords.long()
    vertices = (c.float() + (1+2*margin)*raw[:, :3].sigmoid() - margin) / size - 0.5
    weights = F.softplus(raw[:, 6])
    radix = size + 2
    step = torch.tensor([radix*radix, radix, 1])
    keys = (c * step).sum(1)
    ordered, order = keys.sort()
    a, b, d = (int(t) for t in step)
    offsets = torch.tensor([[0,d,b+d,b], [0,a,a+d,d], [0,b,a+b,a]])
    faces = []
    for start in range(0, len(keys), 100000):
        pos, axis = (raw[start:start+100000, 3:6] > 0).nonzero(as_tuple=True)
        query = keys[start+pos, None] + offsets[axis]
        idx = torch.searchsorted(ordered, query).clamp_max_(len(keys)-1)
        quad = order[idx[(ordered[idx] == query).all(1)]]
        w = weights[quad]
        split = w[:, 0]*w[:, 2] > w[:, 1]*w[:, 3]
        tri = torch.where(split[:, None], quad[:, [0,1,2,0,2,3]], quad[:, [0,1,3,3,1,2]])
        faces.append(tri.reshape(-1, 3).int())
    if not faces or not any(len(f) for f in faces):
        raise SystemExit('Empty geometry. Try a different cutout or seed.')
    mesh = trimesh.Trimesh(vertices.numpy(), torch.cat(faces).numpy(), process=False)
    mesh.remove_unreferenced_vertices()
    if not np.isfinite(mesh.vertices).all():
        raise SystemExit('Non-finite vertices. Try a different seed or lower resolution.')
    return mesh

def stage(blocks, h):
    for block in blocks:
        out = block(h)
        h = out[0] if isinstance(out, tuple) else out
        del out
        if not len(h.feats):
            break
    return h

def decode(dec, latent, size, tile):
    # Decode the first two 2x stages globally. Split the remaining two along
    # one spatial axis, keeping context for the 3x3x3 kernels at each scale.
    h = dec.from_latent(latent).type(dec.dtype)
    for blocks in dec.blocks[:2]:
        h = stage(blocks, h)
        if not len(h.feats):
            raise SystemExit('Empty intermediate geometry.')
    width = size // 4
    tile = tile or width
    halo = 14  # 8 + 1 parent convolutions, 6 child convolutions, 1 final
    parts, values = [], []
    for start in range(0, width, tile):
        stop = min(width, start + tile)
        mask = (h.coords[:, 1] >= start-halo) & (h.coords[:, 1] < stop+halo)
        if not mask.any():
            continue
        chunk = type(h)(h.feats[mask], h.coords[mask])
        for blocks in dec.blocks[2:]:
            chunk = stage(blocks, chunk)
            if not len(chunk.feats):
                break
        if len(chunk.feats):
            keep = (chunk.coords[:, 1] >= start*4) & (chunk.coords[:, 1] < stop*4)
            if keep.any():
                parts.append(chunk.coords[keep, 1:].cpu())
                feats = chunk.feats[keep].float()
                values.append(F.linear(
                    F.layer_norm(feats, feats.shape[-1:]),
                    dec.output_layer.weight, dec.output_layer.bias,
                ).cpu())
                del feats
        del chunk
        if tile < width:
            print(f'Decoded through slice {stop*4}/{size}', flush=True)
    if not parts:
        raise SystemExit('No geometry decoded. Try a different input or seed.')
    return torch.cat(parts), torch.cat(values)
