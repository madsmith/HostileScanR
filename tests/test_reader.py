"""Tests for the CRNN reader: CTC decode and read() end-to-end (with fakes)."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from hostile_scanner.scanner.crnn import greedy_decode_with_confidence
from hostile_scanner.scanner.reader import ScanReader

_VOCAB = "0123456789,"  # blank index = 11
_NUM_CLASSES = len(_VOCAB) + 1


def _logits(indices: list[int]) -> torch.Tensor:
    """Build (T, B=1, C) logits whose per-timestep argmax is `indices`."""
    t = len(indices)
    logits = torch.full((t, 1, _NUM_CLASSES), -10.0)
    for step, idx in enumerate(indices):
        logits[step, 0, idx] = 10.0
    return logits


# ===== greedy_decode_with_confidence =====
def test_decode_reads_distinct_digits():
    pred, conf = greedy_decode_with_confidence(_VOCAB, _logits([1, 2, 3]))
    assert pred == "123"
    assert conf > 0.9


def test_decode_collapses_repeats():
    # Adjacent identical indices collapse under CTC.
    pred, _ = greedy_decode_with_confidence(_VOCAB, _logits([1, 1, 2]))
    assert pred == "12"


def test_decode_blank_separates_repeats():
    # A blank (index 11) between two identical digits preserves both.
    pred, _ = greedy_decode_with_confidence(_VOCAB, _logits([1, 11, 1]))
    assert pred == "11"


def test_decode_all_blank_is_empty():
    pred, conf = greedy_decode_with_confidence(_VOCAB, _logits([11, 11]))
    assert pred == ""
    assert conf == 0.0


def test_decode_reads_comma():
    # "1,234" -> indices 1, comma(10), 2, 3, 4
    pred, _ = greedy_decode_with_confidence(_VOCAB, _logits([1, 10, 2, 3, 4]))
    assert pred == "1,234"


# ===== ScanReader.read() =====
class FakeTransform:
    def __call__(self, pil_image) -> torch.Tensor:
        return torch.zeros(1, 32, 175)


class FakeReaderModel:
    def __init__(self, logits: torch.Tensor) -> None:
        self._logits = logits
        self.calls = 0

    def __call__(self, tensor: torch.Tensor) -> torch.Tensor:
        self.calls += 1
        return self._logits


def _reader_with(logits: torch.Tensor) -> ScanReader:
    reader = ScanReader(manager=None)
    reader._model = FakeReaderModel(logits)
    reader._transforms = FakeTransform()
    reader._vocabulary = _VOCAB
    reader._device = "cpu"
    return reader


def test_read_returns_text_and_confidence():
    reader = _reader_with(_logits([1, 2, 3]))
    crop = np.zeros((10, 30, 3), dtype=np.uint8)

    text, confidence = reader.read(crop)

    assert text == "123"
    assert confidence > 0.9
    assert reader._model.calls == 1
