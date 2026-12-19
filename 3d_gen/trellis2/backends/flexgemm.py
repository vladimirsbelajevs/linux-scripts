"""Use Microsoft's pinned convolution adapter with the same weights as PyTorch."""
from backends import NativeError


def sparse_conv3d_init(layer, *args, **kwargs):
    try:
        from trellis2.modules.sparse.conv import conv_flex_gemm
        conv_flex_gemm.sparse_conv3d_init(layer, *args, **kwargs)
    except Exception as exc:
        raise NativeError(f"unable to initialize the extension: {exc}") from exc


def sparse_conv3d_forward(layer, x):
    from trellis2.modules.sparse.conv import conv_flex_gemm
    if not len(x.feats):
        return x.replace(x.feats.new_empty((0, layer.out_channels)))
    if not (x.feats.is_contiguous() and x.coords.is_contiguous()):
        x = x.replace(x.feats.contiguous(), x.coords.contiguous())
    try:
        return conv_flex_gemm.sparse_conv3d_forward(layer, x)
    except Exception as exc:
        raise NativeError(f"sparse convolution: {exc}") from exc
