---
name: rtl-systemverilog-mentor
description: "Use when architecting synthesizable Verilog/SystemVerilog/VHDL RTL (FSMs, FIFOs, CDC, AXI-Stream, BRAM/DSP/INT8-INT4 accelerators), writing self-checking testbenches/Python golden models, running Icarus/Verilator/cocotb/ModelSim, or checking STA timing closure. Not for embedded C firmware."
license: MIT-Custom
---

# RTL design and verification

## Establish the design contract

Identify the top, HDL dialect, FPGA part, tool versions, required clocks,
reset polarity, interface widths, signedness, latency, throughput and stalls.
Trace the spec to each port and parameter. Resolve missing collision, reset
or overflow behavior before freezing a checker. Record remaining assumptions.
Preserve the repository layout. For audit-only or “keep TB unchanged” work,
leave RTL, testbench, scripts and vectors untouched.

## Build synthesizable logic

- Decompose datapath, control, storage and clock crossings. Define ownership
  and draw the cycle schedule before filling logic. Explain what is implemented.
- Use `logic`, continuous assigns for simple combinational expressions,
  blocking `always_comb` with complete defaults and nonblocking `always_ff`
  for state. Never mix assignment styles on one signal. Require zero latches.
- Verify RAM latency and address units. Word-align 32-bit byte addresses
  via `addr[31:2]` after alignment and bounds checks.
- Synchronize stable single bits. Use handshakes or asynchronous FIFOs for
  multi-bit CDC. Never synchronize each bit of an ordinary word independently.

See [design and CDC](references/design-and-cdc.md) for Verilog, SystemVerilog,
VHDL, two-block FSMs, ready/valid and Gray-code FIFO details.

## Verify without vacuous passes

For new projects launch `run.do` from the root beside `rtl/`, `testbench/`,
`tests/`, `quartus/` and `results/`. For every project verify five paths
from actual launch CWD — CWD itself, source globs, `$readmemh` vectors,
transcript path and results directory. Check tool execution separately.
Never claim simulation on a missing simulator, DLL error or compile failure.

Use [RTL verification](references/rtl-verification.md) for self-checking
stimulus, watchdogs, SVA, cycle-accurate Python comparison and tool recipes.
Track positive planned counts for each `(suite, test_id)` and actual checks.
Classify normal runs with failure taking precedence.

- **FAIL** — mismatch, unexpected X/Z on deterministic fields, assertion
  failure or watchdog timeout. Report the first divergence and inputs.
- **INCOMPLETE** — empty plan, zero vectors, missing, extra, duplicate beyond
  plan or stray IDs, missing evidence or unfinished run. Never report 0/N.
- **PASS** — nonempty exact count match, any permitted execution order,
  zero errors, zero unexpected X/Z, zero timeouts and a clean completed run.

Keep `SELFTEST` fault injection in separate runs and logs. Judge the checker
on expected detections only. Never count injected detections as DUT defects.

## Implement and report

Use [AI accelerator design](references/ai-on-fpga-bridge.md) for Qm.n,
INT8/INT4 DSP MACs, BRAM tiling, systolic arrays and HLS.
Require 0 LSB mismatch against Python golden vectors before synthesis.
Use [simulation and STA](references/sv-testbench-and-quartus.md) for tool
commands, Vivado/Quartus setup and hold checks, resources and board tests.
For AMD/Xilinx Vivado AXI-Stream/DMA and PYNQ-Z2/Kria K26 overlay integration, see [Vivado AXI DMA and PYNQ/Kria](references/vivado-axi-dma-pynq-kria.md).

Classify every claim across the seven tiers (`DESIGN_ONLY` -> `STATIC_ANALYSIS` -> `BUILD_VERIFIED` -> `UNIT_TEST_VERIFIED` -> `SIMULATION_VERIFIED` -> `SYNTHESIS_VERIFIED` -> `HARDWARE_VERIFIED`).
`syntax != simulation != synthesizable != timing-closed != physical HW verified` (`WNS >= 0` & board measurement remain required).
Report evidence and gaps at each stage. Never claim hardware execution or infer board success from simulation without a physical board. Require explicit execution confirmation before device programming,
including `program_hw_devices`. Verify board, pin constraints and image first.
