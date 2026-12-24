"""Synthetic local trainer v1 fixture."""
from __future__ import annotations

DEFAULT_BATCH_SIZE = 16


def build_trainer_config(batch_size: int = DEFAULT_BATCH_SIZE, grad_accum: int = 2) -> dict[str, int]:
    """Return pinned local trainer batch configuration."""
    return {"batch_size": batch_size, "grad_accum": grad_accum, "effective_batch": batch_size * grad_accum}
