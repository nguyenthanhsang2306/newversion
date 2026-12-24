# Synthetic PEFT Continual Learning Research Notes

## 1. Subspace LoRA Projection (`subspace lora`)

- Constrain low-rank adapter updates `Delta W_t = B_t A_t` to lie orthogonal to previously learned task gradient subspaces `U_{<t}`.
- Preserve local formulation notation: `A_t in R^{r x d}`, `B_t in R^{k x r}`, orthogonalized projection `P_perp = I - U U^T`.

## 2. Backward Transfer Metric (`forgetting bwt`)

- Track task accuracy matrix `R_{T,i}` after learning `T` tasks:
  `BWT = (1 / (T - 1)) * sum_{i=1}^{T-1} (R_{T,i} - R_{i,i})`.
- Report final average accuracy `A_T`, `BWT`, and per-seed standard deviation.
