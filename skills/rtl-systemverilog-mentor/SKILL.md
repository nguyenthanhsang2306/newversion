---
name: rtl-systemverilog-mentor
description: >-
  Design synthesizable SystemVerilog (.sv) RTL modules, non-vacuous self-checking
  testbenches, ModelSim scripts (run.do), FPGA board mappings, processor datapaths,
  and AI-on-FPGA accelerators (Qm.n fixed-point, pipelined DSP MACs, BRAM tiling,
  AXI-Stream). Use when writing or auditing HDL, verifying RTL simulation/timing/PPA,
  or mapping quantized neural networks onto FPGA hardware. Do NOT use for pure host
  software, MCU firmware, or cloud training without HDL.
---

# RTL, SystemVerilog & AI-on-FPGA Mentor

Write hardware-first synthesizable SystemVerilog, enforce non-vacuous self-checking testbenches, and design quantized AI/control accelerators that match Python fixed-point outputs bit-for-bit.

## Synthesizable RTL Quick Reference

| Logic Type | Construct | Assignment | Mandatory Safeguard |
| :--- | :--- | :---: | :--- |
| **Simple Combinational** | `assign y = ...;` | Continuous | Never mix sequential clocks inside continuous assigns |
| **Conditional Combinational** | `always_comb` | Blocking `=` | Assign default outputs at top of block + include `default` in `case` (zero latches) |
| **Flip-Flops / FSM / Counters** | `always_ff @(posedge clk)` | Non-blocking `<=` | Never mix `=` and `<=` on the same signal |
| **Single-Port Sync RAM** | `assign rd` + `always_ff` write | Hybrid | Word-align 32-bit byte addresses via `addr[31:2]` |

Use `logic` consistently instead of `wire`/`reg`, enforce timing constraints ($T_{\text{clk}} \ge t_{pcq} + t_{pd} + t_{\text{setup}}$), and pass **single-bit** asynchronous control signals through 2-FF synchronizers while protecting **multi-bit buses/pointers** across clock domains with Gray coding, req/ack handshakes, MUX-enable sync, or asynchronous FIFOs. See [sv-testbench-and-quartus.md](./references/sv-testbench-and-quartus.md) for FSM templates, non-vacuous testbench code, and active-low board traps.

## Unified Simulation Layout & 5-Point Path Parity

- **New-Project Canonical Layout:** Keep `run.do` at `<project-root>/run.do` (invoked from `<project-root>`) with `rtl/`, `testbench/`, `tests/`, `quartus/`, and `results/`, matching `folder-scaffold-organizer`:
```tcl
# <project-root>/run.do (run vsim from <project-root>)
vlib work
vlog -sv rtl/*.sv testbench/*_tb.sv
vsim -c work.top_tb -l results/sim.log -do "run -all; quit -f"
```
- **Existing-Repo Path Audit (`Preserve Layout`):** When inspecting an existing repo (e.g., `tb/` vs `testbench/`, or `sim/run.do` vs root `run.do`), preserve its directory layout and verify all **5 coupled relative paths** against the actual `vsim` launch working directory (`pwd`): `(1) launch CWD`, `(2) vlog globs` (catch `../rtl` escapes from root or `tb/` vs `testbench/` mismatches), `(3) $readmemh(...) vector paths`, `(4) log/transcript path`, and `(5) results/ output folder`. Never claim simulation ran if `vlib`/`vsim` was not executed or exited on a DLL/tool error.

## Non-Vacuous Verification & `SELFTEST` Separation

| Outcome | Exact Mandatory Condition (Normal DUT Run) |
| :--- | :--- |
| **`PASS`** | Planned test list is non-empty **AND** every planned `(suite, test_id)` executed its exact planned count (no missing/unplanned/duplicate IDs; out-of-order OK) **AND** `errors == 0`, `timeouts == 0`, zero unexpected `X`/`Z` (`$isunknown`). |
| **`INCOMPLETE`** | Empty plan, zero vectors applied (e.g., commented stimulus), missing/unrun IDs, unexpected duplicate runs, or stray unknown IDs (never report `PASS` or `0/N errors`). |
| **`FAIL`** | Value mismatch, unexpected `X`/`Z` on required deterministic fields, or watchdog timeout. |

- **`SELFTEST` (Fault Injection) Isolation:** Keep intentional fault-injection runs strictly separate from normal DUT runs. Evaluate `SELFTEST` solely on whether the checker caught the injected bugs as expected—never report intentional `SELFTEST` detections as DUT/CPU failures, and never edit the testbench when asked for a read-only evaluation (`"keep TB unchanged"`).

## AI-on-FPGA & Accelerator Co-Design

When lowering quantized PyTorch networks or DSP/control loops onto FPGA fabric (see [ai-on-fpga-bridge.md](./references/ai-on-fpga-bridge.md)):
1. **Fixed-Point (`Qm.n`):** Size dot-product accumulators for $W_w + W_a + \lceil \log_2 N \rceil$ bits for zero overflow; apply arithmetic right-shift (`>>>`) rounding and output saturation.
2. **Pipelining & Roofline:** Register DSP MAC stages to raise $F_{\max}$; tile weights/activations into BRAM with ping-pong double buffering; use LUT/PWL approximations for `tanh`/`sigmoid`/`GELU`; connect layers via `valid`/`ready` AXI-Stream handshakes.
3. **Bit-Exact Parity:** Export quantized `.hex` weights, inputs, and golden outputs from Python, load via `$readmemh`, and verify **0 LSB mismatch** in simulation before synthesis.

## Pre-Completion Checks

- Confirm explicit `PASS` (not vacuous `errors == 0` over 0 executed tests), `0` inferred latch warnings, aligned 5-point simulation paths, separate `SELFTEST` reporting, and `$readmemh` parity for AI/DSP blocks.
