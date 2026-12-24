# Synthetic Trainer Service (`demo4_software_repo`)

- **Pinned Local Policy:** `trainer batch` defaults to `batch_size=16` (`grad_accum=2`) in `src/trainer.py`.
- **Supplementary Upstream Reference:** External upstream `main` changed its default to `batch_size=32`, which differs from the pinned local contract.
