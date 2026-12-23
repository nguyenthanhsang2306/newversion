# Exam Strategy, Viva Drills & Research Lab Playbooks

## 1. Exam Topic Weight Matrix
| Module | Format | Share | Priority | Top Point-Loss Traps |
|---|---|---|---|---|
| **Core Foundations** | MCQ / short math | 30-40% | `P0` | `Mbps vs MB/s`, bit indexing, matrix shapes |
| **System Design & Analysis** | `.sv` / C / circuits / gradients | 40-50% | `P0` | Missing `default` branch, reset, edge clamps |
| **A+ Differentiators** | Timing/PPA, edge physics, proofs | 10-20% | `P1` | Hand-wavy claims without bounds |

## 2. 4-Stage Selective Textbook Protocol (800-1000p)
1. **30m Survey:** TOC + Ch 1 boundaries. 2. **80/20 Filter:** Coursework-critical sections only. 3. **Build-Paired Read:** 1-2h read immediately paired with tiny sim/script. 4. **Track Branching.**

## 3. Five Oral Viva Archetypes & Hardware Fault Discrimination
1. **Parameter Perturbation:** *"2x clock or 4x batch—what breaks first?"*
2. **Trade-Off:** *"Area vs latency vs memory."*
3. **Sim-to-Real Gap:** *"First non-ideality on real silicon/data."*
4. **Anomaly Triage:** *"3 plausible root causes + 1st discriminating test."*
5. **Self-Critique:** *"Weakest link today + 2-week fix."*
6. **Hardware Bring-Up Probes:** USB loss (`GPIO19/20` collision vs rail droop), Camera JPEG glitches (`3.3V` brownout vs PSRAM DMA), Silent I²S (`L/R` strapping pin vs `32-bit` DMA slot alignment).

## 4. 8-10 Week Lab Application Roadmap & Signature Portfolios
Progress cleanly: `Weeks 1-2 Foundations -> W3-4 Verified Primitives -> W5-8 Signature Mini-Project (PPA/ablations/plots) -> W9-10 Target Lab Papers & Mock Viva` across AI-on-FPGA (`QAT INT8 -> SV MAC + $readmemh`), LLM/PEFT Inference, or Sim-to-Real Control.
