"""The two packed calls used by this Hi3D revision, using pinned PyTorch's CUDA kernel."""
import torch


def _attention(q, k, v, cq, ck, mq, mk, scale):
    return torch.ops.aten._flash_attention_forward(
        q, k, v, cq, ck, mq, mk, 0.0, False, False, scale=scale
    )[0]


def flash_attn_varlen_qkvpacked_func(qkv, cu_seqlens, max_seqlen, dropout_p=0, softmax_scale=None):
    if dropout_p:
        raise ValueError("This runner only supports inference")
    return _attention(*qkv.unbind(1), cu_seqlens, cu_seqlens, max_seqlen, max_seqlen, softmax_scale)


def flash_attn_varlen_kvpacked_func(q, kv, cq, ck, mq, mk):
    return _attention(q, *kv.unbind(1), cq, ck, mq, mk, None)
