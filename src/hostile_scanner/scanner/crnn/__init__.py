"""CRNN digit-reader model, transforms, and CTC decoding.

Imports pull in torch/torchvision, so import this subpackage lazily (inside the
methods that need it) to keep the scanner package importable without the ML stack.
"""

from .decode import (
    DecodeUtils,
    greedy_decode,
    greedy_decode_single,
    greedy_decode_with_confidence,
)
from .model import CRNN, CRNNLoader
from .transforms import PadToWidth, ResizeToHeight, get_crnn_transform

__all__ = [
    "CRNN",
    "CRNNLoader",
    "get_crnn_transform",
    "ResizeToHeight",
    "PadToWidth",
    "greedy_decode",
    "greedy_decode_single",
    "greedy_decode_with_confidence",
    "DecodeUtils",
]
