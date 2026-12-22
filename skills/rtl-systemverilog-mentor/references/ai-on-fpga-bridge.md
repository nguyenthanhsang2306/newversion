# AI-on-FPGA & Hardware Accelerator Bridge (PyTorch to RTL)

End-to-end engineering reference connecting quantized deep learning / control models to high-throughput FPGA RTL architectures.

## 1. Fixed-Point Arithmetic (`Qm.n`) for Neural Nets

FPGAs avoid IEEE-754 FP32 inside dense matrix engines to save DSP/LUT area and maximize $F_{\max}$, replacing floats with scaled signed two's-complement integers (`INT8`, `INT16`, or `Qm.n`: 1 sign bit + $m$ integer bits + $n$ fractional bits).

- **Dot-Product Accumulator Bit-Growth:** For an $N$-element inner product $y = \sum_{i=0}^{N-1} w_i x_i + b$, prevent overflow completely by sizing the accumulator register to:
  $$W_{\text{acc}} = W_w + W_x + \lceil \log_2 N \rceil$$
  *(Example: `N = 64` with `INT8 x INT8` requires $8 + 8 + 6 = 22$ bits minimum; round up to 24-bit or 32-bit aligned to FPGA DSP accumulators.)*
- **Symmetric Rounding & Saturation:** Add half-LSB (`1 <<< (SHIFT - 1)`), perform signed arithmetic right-shift (`>>> SHIFT` on `logic signed`), and **saturate-clamp** to `[-(2^(W-1)), 2^(W-1)-1]` instead of allowing silent two's-complement wrap-around!

---

## 2. Accelerator Micro-Architecture & Roofline Design

1. **Pipelined DSP MACs:** Split multiply and accumulate across 2–3 clock stages (`Reg Inputs -> Multiply -> Reg Product -> Accumulate`) so synthesis maps cleanly onto hard FPGA DSP slices at high clock speeds.
2. **Parallel PE / Systolic Dataflows:** Maximize arithmetic intensity (ops per external DRAM byte) via **Weight-Stationary** (pin weights inside PEs), **Output-Stationary** (accumulate partial sums locally), or **Row-Stationary** scheduling.
3. **BRAM Tiling & Ping-Pong Double Buffering:** Off-chip DRAM bandwidth is usually the bottleneck (*Roofline Memory-Bound*). Partition weight/activation matrices into tiles sized for on-chip BRAM, using dual Ping-Pong buffers so DMA fetches Tile $k+1$ while PEs compute Tile $k$.
4. **Hardware Nonlinear Activations:**
   - **ReLU / ReLU6:** Nearly zero hardware cost (`x[W-1] ? '0 : x`).
   - **Tanh / Sigmoid / GELU / SiLU (used in RL & Transformers):** Never synthesize `exp()` directly; implement symmetric **BRAM Lookup Tables (LUT)** or **Piecewise-Linear (PWL)** segments with power-of-2 shift slopes.
5. **Streaming Interfaces (`valid` / `ready` / `last`):** Standardize module boundaries with AXI-Stream-style backpressure (`in_valid && in_ready`) so network layers compose modularly without brittle cycle-counting delays.

---

## 3. Bit-Exact Co-Simulation Pipeline (PyTorch -> SystemVerilog)

1. **Quantize in Python (QAT/PTQ):** Train the policy/classifier, quantize weights/activations to `INT8`/`Qm.n`, and lock quantization scales to power-of-2 bit shifts where feasible.
2. **Generate Golden Hex Vectors:** Write a Python integer-arithmetic emulator matching the exact RTL shifts, rounding, and saturation rules to emit `weights.hex`, `inputs.hex`, and `expected_outputs.hex`.
3. **Verify in SystemVerilog (`$readmemh`):** Stream `inputs.hex` through the RTL DUT and assert **0 LSB mismatch** against `expected_outputs.hex`.
4. **Report Synthesis PPA:** Measure and log **LUT %, FF %, DSP count, BRAM blocks**, achieved **$F_{\max}$ (MHz)**, and **end-to-end latency (cycles & us)**.
