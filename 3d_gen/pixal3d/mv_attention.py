"""NAF neighborhood attention for integer upsampling, without a NATTEN build."""
import torch
from torch import nn
from einops import rearrange


class CrossAttention(nn.Module):
    def __init__(self, dim, num_heads, kernel_size=(9, 9)):
        super().__init__()
        self.heads = num_heads
        self.window = kernel_size
        self.scale = (dim // num_heads) ** -0.5

    def forward(self, q, k, v, image=None, return_weights=False):
        # NAF repeats each low-res cell and uses dilation equal to that repeat.
        # All subpixels of a cell therefore share the same clamped key/value window.
        b, _, H, W = q.shape
        h, w = k.shape[-2:]
        kh, kw = self.window
        if return_weights or H % h or W % w or h < kh or w < kw:
            raise ValueError("Unsupported NAF query grid")
        dh, dw = H // h, W // w
        query = rearrange(q, 'b (n c) (h i) (w j) -> b (h w) n (i j) c',
                          n=self.heads, i=dh, j=dw)
        key, val = (rearrange(x, 'b (n c) h w -> b (h w) n c', n=self.heads) for x in (k, v))
        buf = q.new_empty(b, h*w, self.heads, dh*dw, val.shape[-1])
        arange = lambda count: torch.arange(count, device=q.device)
        delta = (arange(kh)[:, None] * w + arange(kw)).flatten()
        cells = arange(h*w)
        first = (cells // w - kh//2).clamp(0, h-kh)*w + (cells % w - kw//2).clamp(0, w-kw)
        for start in range(0, h*w, 128):
            s = slice(start, start+128)
            idx = first[s, None] + delta
            scores = query[:, s] @ key[:, idx].permute(0, 1, 3, 4, 2)
            buf[:, s] = (scores * self.scale).softmax(-1) @ val[:, idx].transpose(2, 3)
        return rearrange(buf, 'b (h w) n (i j) c -> b (n c) (h i) (w j)', h=h, w=w, i=dh, j=dw)
