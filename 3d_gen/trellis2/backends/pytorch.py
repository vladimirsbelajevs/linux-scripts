"""Single-object, stride-one 3x3x3 sparse convolution, using only torch."""
import itertools
import torch
from torch import nn
from torch.nn import functional as F

def sparse_conv3d_init(self, in_channels, out_channels, kernel_size, stride=1,
                       dilation=1, padding=None, bias=True, indice_key=None):
    if (kernel_size, stride, dilation, padding) != (3, 1, 1, None):
        raise ValueError("Unexpected decoder kernel")
    self.weight = nn.Parameter(torch.empty(out_channels, 3, 3, 3, in_channels))
    self.bias = nn.Parameter(torch.zeros(out_channels)) if bias else None

def neighbors(coords):
    # A padded radix prevents +/-1 along an axis from wrapping to another row.
    x, y, z = coords[:, 1:].long().unbind(1)
    code = (x * 4096 + y) * 4096 + z
    keys, order = code.sort()
    delta = code.new_tensor([(i * 4096 + j) * 4096 + k
                             for i, j, k in itertools.product((-1, 0, 1), repeat=3)])
    n = len(code)
    table = torch.empty((n, 27), device=coords.device, dtype=torch.int32)
    for start in range(0, n, 65536):
        query = code[start:start+65536, None] + delta
        at = torch.searchsorted(keys, query).clamp_max_(n-1)
        table[start:start+len(query)] = torch.where(keys[at] == query, order[at], n).int()
    return table

def sparse_conv3d_forward(self, x):
    if not len(x.feats):
        return x.replace(x.feats.new_empty((0, len(self.weight))))
    table = x.get_spatial_cache('torch_neighbors')
    if table is None:
        table = neighbors(x.coords)
        x.register_spatial_cache('torch_neighbors', table)
    features = F.pad(x.feats, (0, 0, 0, 1))
    weight = self.weight.flatten(1)
    out = features.new_empty((len(table), len(weight)))
    # Bound the temporary im2col buffer to about 96 MiB.
    chunk = max(1, (96 << 20) // (weight.size(1) * features.element_size()))
    for start in range(0, len(table), chunk):
        idx = table[start:start+chunk]
        out[start:start+len(idx)] = F.linear(features[idx].flatten(1), weight, self.bias)
    return x.replace(out)
