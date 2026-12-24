"""Synthetic PEFT-CL training loop fixture (CPU-only, zero GPU execution)."""
from __future__ import annotations


def project_lora_update(grad_a: list[float], basis_proj: list[float]) -> list[float]:
    """Apply diagonal synthetic subspace projection factor."""
    return [round(g * p, 6) for g, p in zip(grad_a, basis_proj)]


def compute_bwt(acc_matrix: list[list[float]]) -> float:
    """Compute synthetic Backward Transfer across T tasks."""
    t_count = len(acc_matrix)
    if t_count < 2:
        return 0.0
    last_row = acc_matrix[-1]
    diffs = [last_row[i] - acc_matrix[i][i] for i in range(t_count - 1)]
    return round(sum(diffs) / float(t_count - 1), 6)
