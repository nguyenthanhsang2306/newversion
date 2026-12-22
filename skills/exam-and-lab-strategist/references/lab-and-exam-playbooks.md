# Exam Strategy, Viva Drills & Research Lab Playbooks

Practical templates for A+ exam execution, selective textbook mastery, oral defense prep, and high-value hardware/AI lab portfolios.

## 1. Exam Topic Weight Matrix

| Topic / Module | Typical Question Format | Estimated Share | Priority | Top Point-Loss Traps |
| :--- | :--- | :---: | :---: | :--- |
| **Core Foundations** | MCQs or Part 1 calculations (delays, bitwise ops, truth tables, matrix dims) | 30–40% | `P0` (Must score 100%) | Unit swaps (`Mbps` vs `MB/s`), 1-based bit indexing, sign flips |
| **System Design & Analysis** | Write `.sv`/C modules, FSMs, op-amp/PID transfer analysis, loss gradients | 40–50% | `P0` (Secures B+/A) | Missing edge cases (`default` branch, reset, saturation clamps) |
| **A+ Differentiators** | PPA/timing optimization, physical failure explanations, formal proofs | 10–20% | `P1` (Secures A+) | Hand-wavy prose lacking quantitative bounds or derivations |

---

## 2. 4-Stage Selective Textbook Protocol (800–1,000 Page Books)

1. **Stage 1 (30 min):** Read the Table of Contents and Chapter 1 to map system boundaries from logic gates/transistors or basic probabilities up to full architectures.
2. **Stage 2 (80/20 Filter):** Select the 20% of sections directly driving coursework or lab interviews; defer deep semiconductor physics or auxiliary proofs unless targeting custom analog/device labs.
3. **Stage 3 (Build-Paired Reading):** Limit pure reading blocks to 1–2 hours, immediately followed by writing and simulating a small module, testbench, or Python script.
4. **Stage 4 (Branching):** Deepen selectively based on chosen track (Front-End RTL/FPGA vs. Back-End Timing/SRAM vs. ML Systems).

---

## 3. Five Hard Oral Viva Archetypes

1. **Parameter Perturbation:** *"If clock frequency doubles, batch size 4x's, or filter width halves, what fails first?"*
2. **Architecture Trade-Off:** *"Why pick design A over design B, and what did you sacrifice in area, latency, or memory?"*
3. **Ideal-to-Real Gap:** *"Simulation looks clean -- what non-ideal effects appear first on real FPGA/MCU hardware or unseen data?"*
4. **Anomaly Root-Causing:** *"Given this unexpected waveform spike or validation drop, name 3 plausible root causes and which you test first."*
5. **Self-Critique:** *"What is the weakest bottleneck in your design today, and what would you fix with two more weeks?"*
6. **Embedded Bring-Up Fault Discrimination (Name Exact Probe/Toggle):**
   - *Native USB lost right after LCD init:* Separate `GPIO19/20` USB-pin collision (`DISABLE_LCD` / hardware `UART0`) from `3.3V` backlight brownout (multimeter rail check).
   - *Camera JPEG corruption when Wi-Fi TX starts:* Separate `3.3V` rail droop (scope/multimeter under TX peak) from PSRAM/DMA bandwidth starvation (single framebuffer `QVGA` + `free_heap` log).
   - *Silent I²S MEMS mic:* Separate `L/R` hardware strapping (`GND` vs `VDD`) from mismatched DMA slot width (`24-bit` in `32-bit` slots) or sample bit-shift.

---

## 4. 8–10 Week Lab Application Roadmap

| Phase | Primary Goal | Concrete Portfolio Evidence |
| :--- | :--- | :--- |
| **Weeks 1–2: Core Foundations** | Lock fundamentals of target lab (RTL/Timing or PyTorch/Math or Embedded/Control) | Concise interview-ready concept cheatsheet |
| **Weeks 3–4: Verified Primitives** | Build clean building blocks + self-checking testbenches or Karpathy sanity checks | Clean GitHub repo with reproducible `README.md` |
| **Weeks 5–8: Signature Mini-Project** | Complete one end-to-end project with waveforms/ablations/PPA numbers | 2–4 page technical brief + block diagram + measured plots |
| **Weeks 9–10: Lab Papers & Mock Viva** | Read 2–3 recent papers from the target lab; run mock oral defense | Paper summary + thoughtful follow-up questions for the PI/advisor |

---

## 5. High-Value Career & Lab Portfolio Blueprints (CE + AI Edge)

1. **AI-on-FPGA Accelerator (VLSI / AI Chips / Low-Latency Fintech):** Train compact MLP/CNN via PyTorch QAT (`INT8`/`Qm.n`), export `.hex` golden vectors, build SystemVerilog Pipelined MAC + BRAM Tiling + `valid`/`ready` accelerator, verify `0 LSB` mismatch via `$readmemh`, and report LUT/FF/DSP/BRAM, $F_{\max}$, and Roofline throughput.
2. **LLM Post-Training & Inference Systems (Commercial SOTA DL):** Fine-tune compact `0.5B–3B` models with `LoRA`/`QLoRA`/`GRPO` using strict target-only loss masking, verify merge parity, and benchmark `FP16 vs INT4` latency/VRAM tradeoffs.
3. **Physical AI & Sim-to-Real Control:** Pair Flow Matching or bounded-integral RL policies with decoupled Domain Randomization, System-ID, and verified MCU/Edge latency benchmarks.
