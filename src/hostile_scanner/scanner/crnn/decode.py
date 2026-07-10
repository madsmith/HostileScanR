"""CTC decoding for the CRNN reader (ported from HostileCoPilot scan_reader).

Greedy decoders that argmax over the class dimension, collapse CTC repeats, and
drop the blank token. The parent's beam_decode is omitted (unused by the scanner).
Requires torch — import lazily from callers.
"""

from __future__ import annotations

import torch


def greedy_decode(vocab: str, logits: torch.Tensor) -> list[str]:
    """Batched greedy CTC decode.

    logits: (T, B, num_classes). Argmax over classes, collapse repeats, drop blank.
    """
    preds = logits.argmax(2)  # (T, B)
    preds = preds.cpu().numpy()

    vocab_len = len(vocab)
    blank_index = len(vocab)

    results = []
    for b in range(preds.shape[1]):
        seq = preds[:, b]
        prev = blank_index
        text = ""

        for idx in seq:
            if idx != prev and idx != blank_index:
                if 0 <= idx < vocab_len:
                    text += vocab[idx]
            prev = idx

        results.append(text)

    return results


def greedy_decode_single(vocab: str, logits: torch.Tensor) -> str:
    """Greedy CTC decode for a single example. logits: (T, B=1, num_classes)."""
    preds = logits.argmax(2).squeeze(1).tolist()  # (T,)

    blank_index = len(vocab)

    text: list[str] = []
    prev = blank_index
    for idx in preds:
        if idx != prev and idx != blank_index:
            if 0 <= idx < len(vocab):
                text.append(vocab[idx])
        prev = idx
    return "".join(text)


def greedy_decode_with_confidence(alphabet: str, logits: torch.Tensor) -> tuple[str, float]:
    """Greedy decode a single example, returning (prediction, confidence)."""
    # Handle (timesteps, batch, classes) -> (batch, timesteps, classes). Only
    # reshape if there are more timesteps than batch items.
    if logits.shape[0] > logits.shape[1]:
        logits = logits.permute(1, 0, 2)

    # logits shape: (1, timesteps, num_classes)
    probs = logits.softmax(dim=-1)
    max_probs, indices = probs.max(dim=-1)  # (1, timesteps)

    chars = []
    char_probs = []
    prev_idx = -1
    blank_idx = len(alphabet)

    for t in range(indices.shape[1]):
        idx = indices[0, t].item()
        prob = max_probs[0, t].item()

        # CTC: skip blanks and repeated chars.
        if idx != blank_idx and idx != prev_idx:
            chars.append(alphabet[idx])
            char_probs.append(prob)
        prev_idx = idx

    prediction = "".join(chars)

    # Overall confidence: the weakest per-char probability (conservative).
    confidence = min(char_probs) if char_probs else 0.0

    return prediction, confidence


class DecodeUtils:
    @classmethod
    def greedy_decode(cls, alphabet: str, logits: torch.Tensor) -> list[str]:
        return greedy_decode(alphabet, logits)

    @classmethod
    def greedy_decode_single(cls, alphabet: str, logits: torch.Tensor) -> str:
        return greedy_decode_single(alphabet, logits)

    @classmethod
    def greedy_decode_with_confidence(cls, alphabet: str, logits: torch.Tensor) -> tuple[str, float]:
        return greedy_decode_with_confidence(alphabet, logits)
