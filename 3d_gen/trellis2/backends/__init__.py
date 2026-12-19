"""Geometry-only implementations of TRELLIS.2 sparse convolution."""


class NativeError(RuntimeError):
    """The isolated worker can be restarted with the PyTorch backend."""
