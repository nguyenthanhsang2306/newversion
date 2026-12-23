# Continual Learning Evaluation, Plasticity-Stability & Pre-GPU Audit

Standards for Class-Incremental Learning (`CIL`), Domain/Task-Incremental Learning (`DIL/TIL`), PEFT (`LoRA` / `AdaptFormer`), and representation stability studies.

## 1. Accuracy Matrix $R$ & Complete CIL Metrics (`Requires T >= 2` for Transfer/Forgetting)
Let $R_{t, j}$ be classification accuracy evaluated on seen task $j \le t$ right after task $t$, and when the protocol supports evaluating unseen/future classes before training on task $j$, record separate pre-training zero-shot accuracy $Z_{j-1, j}$ alongside random/pre-CL baseline $\tilde{b}_j$:

| Metric | Exact Formula | What It Diagnoses | Pitfall If Omitted |
|---|---|---|---|
| **Final Average Accuracy ($A_T$)** | $\frac{1}{T}\sum_{j=1}^{T} R_{T,j}$ | Overall terminal utility across all seen tasks | Hides forgetting on early base tasks if base set is large (`B50`) vs equal slices |
| **Mean Incremental Accuracy ($\bar{A}$)** | $\frac{1}{T}\sum_{t=1}^{T} \left(\frac{1}{t}\sum_{j=1}^{t} R_{t,j}\right)$ | Trajectory across entire incremental stream | — |
| **Average Forgetting ($F_T$, $T \ge 2$)** | $\frac{1}{T-1}\sum_{j=1}^{T-1}\max_{l \in \{j..T\}}(R_{l,j} - R_{T,j})$ | Nonnegative catastrophic forgetting (`>= 0`; max over $l \in \{j..T\}$ includes final accuracy; state explicitly if using signed $\max_{l \le T-1}$ where improvement yields `< 0`) | Easily gamed by freezing all adaptable parameters (backbone + head with zero new-task adaptation -> prior accuracy stays high while **learning gain $\le 0$**!) |
| **Backward Transfer ($\text{BWT}$, $T \ge 2$)** | $\frac{1}{T-1}\sum_{j=1}^{T-1}(R_{T,j} - R_{j,j})$ | Net post-training gain (`> 0`) or forgetting (`< 0`) on prior tasks | Must check alongside new-task learning gain! |
| **Forward Transfer ($\text{FWT}$, $T \ge 2$)** | $\frac{1}{T-1}\sum_{j=2}^{T}(Z_{j-1,j} - \tilde{b}_j)$ | Pre-task zero-shot transfer; **mark `UNAVAILABLE (expanding CIL head)` if future-task head/vocabulary does not exist yet** — never substitute `0` | Invalid when heads grow strictly per seen task |
| **New-Task Plasticity** | Diagonal accuracy $\bar{R}_{\text{diag}} = \frac{1}{T}\sum_{t=1}^T R_{t,t}$ **AND** learning gain $\Delta_{\text{learn}, t} = R_{t,t} - Z_{t-1,t}$ (mark $\Delta_{\text{learn}, t}$ `UNAVAILABLE` if $Z_{t-1,t}$ is undefined) | Separates raw accuracy (including frozen pretrain priors) from genuine new-task adaptation | Conflating frozen zero-shot accuracy with plasticity |
| **Representation / Feature Drift** | $\|\phi_t(x) - \phi_{t-1}(x)\|_2$, CKA similarity, or covariance condition number on frozen probes | Subspace shift, feature collapse, prototype mismatch across phases | Explains classifier bias vs true feature drift |

## 2. Fair CL Baseline & PEFT Budget Ledger
Never compare incompatible CL setups without flagging protocol differences:
- Lock **Class Order Seed**, **Test-Time Task-ID rule** (`TIL` oracle vs `CIL` unified head), **Backbone Checkpoints** (ImageNet-21K vs 1K pretrain), **Total Trainable + Inference Parameters**, **Replay Exemplar Buffer $M$**, and **Stored Subspace/Prompt/Covariance Memory Bytes**.
- Track **Class-wise Confusion & Recency Bias** (new classes absorbing old-class predictions vs logit bias correction).

## 3. Pre-GPU Sanity, Trainable Consistency & Resource Accounting

### 3.1 Trainable Parameter, Optimizer & Gradient Flow Consistency Gate
Do **not** assume gradients flow only to adapters. Declare an explicit `expected_trainable` specification for the active task/phase (supporting frozen backbone, full/partial trainable backbone, Adapter, AdaptFormer, LoRA, prompt tuning, trainable classifier head, expanding classifier head, or any other PEFT configuration), and run a **>= 2 consecutive-step (2-batch)** deterministic CPU/single-GPU dry-run verifying:
1. **Flag parity:** Every parameter in `expected_trainable` has `requires_grad=True`; every parameter outside it (frozen backbone, inactive/previous-task modules) has `requires_grad=False`.
2. **Optimizer parity & multiplicity:** Check parameter **identities and multiplicity** across optimizer `param_groups` — no silently omitted trainable head, no accidentally registered frozen tensor, and no duplicate tensor registered in multiple groups; verify per-group LR and decoupled weight decay.
3. **Gradient flow, zero-grad init & buffer/slice immutability:** After `loss.backward()`, verify every active `expected_trainable` tensor receives finite non-NaN/non-Inf gradients. Allow legitimate initialization-dependent zero gradients (e.g., LoRA factor `A` on step 1 when paired factor `B` starts at zero) while checking that paired active factors receive updates and change on subsequent steps. For frozen parameters, confirm `grad is None` and unchanged tensor bytes **plus** unchanged running buffers (e.g., `BatchNorm` running mean/var) after `optimizer.step()`.
4. **Task-module & slice-level scoping:** `requires_grad=False` is parameter-wide. When an expanding classifier head stores frozen old-class rows and trainable new-class rows in one tensor, zero gradients alone do **not** prevent drift from decoupled weight decay or retained optimizer momentum — compare inactive row slices byte-for-byte before and after `optimizer.step()`.
5. **Checkpoint integrity:** Save and reload a checkpoint mid-dry-run and confirm exact state_dict keys, buffer shapes, RNG/optimizer state, and identical forward output.

### 3.2 Configuration-Aware Init Loss & 1-Batch Overfit Checks
Never require `initial_loss ≈ ln(C)` or `1-batch overfit loss -> 0` unconditionally across all architectures and losses:

| Configuration | Expected Initial Loss | 1-Batch Overfit Criterion |
|---|---|---|
| Random-init linear head + near-uniform/zero logits + standard CE (`C` balanced classes) | $\approx \ln(C)$ **when logits are near zero** (constant skewed logits invalidate $\ln C$!) + any explicit loss penalty | Loss approaches `0` and accuracy approaches `100%` |
| Label smoothing ($\varepsilon > 0$) | Close to CE baseline with smoothing floor | Loss converges toward the theoretical entropy floor $H_{\text{smooth}} > 0$, **not** `0`; check accuracy/margin instead |
| Pretrained backbone / zero-shot aligned head | Depends on pretraining prior (often `< ln(C)`) | Verify finite loss decrease and non-trivial separation without forcing zero loss on frozen heads |
| Knowledge distillation (KD) / explicit loss regularization (vs decoupled optimizer weight decay) | Base task loss + weighted KD/explicit penalty (decoupled weight decay does not enter `loss`) | Total loss drops toward the minimum achievable under active KL/penalty floor; monitor task loss separately |
| Frozen features / low-rank PEFT (small Adapter/LoRA/prompt) | Determined by pre-extracted feature geometry | Verify finite improvement over a declared step window (do **not** require strict per-step monotonicity); capacity bottleneck may prevent `loss -> 0` |
| Class imbalance / class-weighted or focal loss | Reflects empirical class priors, logit bias, loss reduction & weights | Confirm loss matches class-prior expectation and minority-class gradients are non-zero |
| Multi-label learning (`BCEWithLogitsLoss`) | With zero logits and unweighted BCE, $\approx \ln(2)$ per label independent of prevalence (biased logits reflect $p_c$) | Per-label loss decreases and macro/micro predictions separate positive vs negative targets |
| Continual Learning (expanding head / masked future classes) | Evaluated strictly over active seen classes / masked logits | Verify gradients match active head/PEFT spec; verify old-task vs new-task stability separately |

### 3.3 Oracle vs Deployable Separation, Latency, VRAM & Evidence Tags
- **Oracle vs Deployable:** Always place oracle diagnostics (`TIL` known task-ID at test time, joint-training upper bound, oracle thresholds/checkpoints) in a separate table or labeled column from deployable evaluations (`CIL` unified head, validation-selected thresholds).
- **VRAM & Memory Accounting:** Before launching GPU sweeps, estimate memory conservatively and also report **total stored state bytes** (base weights, trainable PEFT/head params, replay buffer $M$, prototypes, subspaces/covariances):
  $$\text{VRAM}_{\text{est}} \approx \text{Weights} + \text{Grads} + \text{Optimizer States (8-12B/trainable param for AdamW FP32)} + \text{Activations}(B, L, d_{\text{model}}, N_{\text{layers}}) + \text{Workspace Buffer}$$
- **Latency & Evidence Provenance:** Measure inference latency (`ms/sample`) after warmup iterations with declared device, dtype, batch size, and synchronization (`torch.cuda.synchronize()`). Label every number explicitly: **`[Measured]`** (actual run on declared hardware), **`[Simulated]`** (analytical/emulator model), or **`[Estimated]`** (pre-run projection). Track GPU budget cap vs actual GPU-hours consumed.
