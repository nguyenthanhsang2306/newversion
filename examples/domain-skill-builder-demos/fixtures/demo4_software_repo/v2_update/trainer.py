"""Synthetic local trainer v2 update fixture (simulates Mode H local change)."""
from __future__ import annotations

DEFAULT_BATCH_SIZE = 24


def build_trainer_config(batch_size: int = DEFAULT_BATCH_SIZE, grad_accum: int = 2) -> dict[str, int]:
    """Return updated local trainer batch configuration."""
    return {"batch_size": batch_size, "grad_accum": grad_accum, "effective_batch": batch_size * grad_accum}
