"""Digit reader (CRNN).

Ported from active_scanner.ScanReader. Loads the CRNN digit-reader model from the
"digit_reader" resource and reads the numeric RS value out of a cropped scan
region.

Importing this module pulls in torch/torchvision (via the CRNN subpackage), which
is slow (~3s warm, ~16s cold). The engine therefore imports it lazily - only when
scanning starts - so the tray stays responsive at launch. See ScannerEngine.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import torch
from PIL import Image

from hostile_scanner.scanner.crnn import CRNNLoader, DecodeUtils, get_crnn_transform
from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.utils.debug.profiler import Profiler
from hostile_scanner.utils.torch_device import resolve_device

logger = logging.getLogger(__name__)

_RESOURCE = "digit_reader"
_DISPLAY = "Digit reader model"


def _build_reader_model(path: Path, device: str | None = None) -> tuple[Any, Any, str]:
    """Load the CRNN model + preprocessing transform onto the resolved device.

    Returns (model, transform, device). Isolated as a module-level seam so tests
    can substitute a fake model.
    """
    logger.debug("Loading reader model from %s", path)
    device = resolve_device(device)
    model = CRNNLoader.from_weights(path).to(device)
    transform = get_crnn_transform()
    logger.info("Reader model loaded on device '%s'", device)
    return model, transform, device


class ScanReader:
    """Reads digits from a cropped scan region using the CRNN model."""

    def __init__(self, manager: ResourceManager, device: str | None = None) -> None:
        self._manager = manager
        self._device_override = device  # None/"auto" -> auto-select at load
        self._model: Any = None
        self._transforms: Any = None
        self._vocabulary: str | None = None
        self._device: Any = None

    def load(self) -> None:
        """Load the reader model. Raises ResourceLoadError if unavailable."""
        path = self._manager.resolve_resource_path(_RESOURCE)
        if path is None:
            raise ResourceLoadError(
                f"{_DISPLAY} is not available yet. Waiting for the download to finish."
            )
        try:
            self._model, self._transforms, self._device = _build_reader_model(
                path, self._device_override
            )
        except Exception as exc:  # noqa: BLE001 - surface any load failure to the UI
            raise ResourceLoadError(f"{_DISPLAY} failed to load: {exc}") from exc

        self._vocabulary = self._model.config.get("vocabulary")
        assert self._vocabulary is not None, "Reader model must have a vocabulary"

    def read(self, crop: Any) -> tuple[str, float]:
        """Read the digit string from ``crop`` (a BGR image). Returns (text, confidence)."""
        crop_rgb = crop[:, :, ::-1]
        pil_image = Image.fromarray(crop_rgb).convert("L")

        # (1, H, W) -> (B=1, C=1, H', W')
        img_tensor = self._transforms(pil_image).unsqueeze(0)
        img_tensor = img_tensor.to(self._device)

        with torch.no_grad():
            with Profiler("Reader"):
                logits = self._model(img_tensor)
                prediction, confidence = DecodeUtils.greedy_decode_with_confidence(
                    self._vocabulary, logits
                )

        logger.debug("Reader prediction: %s (%.2f)", prediction, confidence)
        return prediction, confidence
