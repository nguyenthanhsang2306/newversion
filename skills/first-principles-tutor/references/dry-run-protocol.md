# Manual Dry-Run Trace Protocol

Use tiny concrete inputs (`batch = 2`, 4/8-bit values, 2 clock cycles) and explicit trace tables whenever tracing unfamiliar code by hand.

## 1. PyTorch / Deep Learning Trace Table & Remove-One-Line Checks
Scale down to `B = 2`, `4x4` images, or `d = 4`:
- `set_seed(seed)`: deleting causes random split & weight drift across runs.
- `optimizer.zero_grad()`: deleting accumulates `.grad` across steps causing divergence (unless intentional grad accum).
- `model.eval()` + `torch.no_grad()`: omitting keeps Dropout active, mutates BatchNorm running stats, and wastes activation VRAM.
- `loss.item() * batch_size`: weighting only by raw batch count misweights remainder last batches.

## 2. Embedded C / STM32 Register & Control Trace Table
Track `Before (Hex/Bin/Unit) -> Bitwise/Math Op -> After -> Hardware Effect` (e.g., on STM32F4 `GPIOA->MODER` bits `[11:10] = 01` sets GP Output mode while `GPIOA->OTYPER` bit `5` selects push-pull (`0`) vs open-drain (`1`), ISR `tim6_pending` cleared post-read, missing `volatile` bug, `HAL_Delay()` deadlock inside timer ISR).

## 3. SystemVerilog / RTL Cycle Trace Table
Track `posedge clk | rst_n | en | d | Pre-edge Next | Post-edge q (<=)`: verify reset initializes state cleanly, non-blocking `<=` updates simultaneously in `always_ff`, and in `always_comb` unintended Latches occur whenever **any reachable control path leaves a target variable unassigned** (unless a top-of-block default assignment already covers every path).
