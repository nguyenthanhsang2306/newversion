# Simulation paths, synthesis and timing closure

## Five-point run.do audit

Preserve existing `tb/` or `sim/run.do` layouts. Check all five from the
actual simulator working directory, including script changes to that directory.

1. Launch CWD from `pwd`, project root for the new example.
2. Source list and vlog globs, package ordering, includes and top. Reject
   unintended `../rtl` escapes and `tb/` versus `testbench/` mismatches.
3. `$readmemh` vectors such as `tests/input.hex`, file length and radix.
4. Transcript/log location, fresh run identity and write permission.
5. Results directory, waveform destinations and relative output names.

For a new example use `rtl/held_byte.sv` and `testbench/top_tb.sv` from
[the checker](rtl-verification.md). Use a fresh authorized build workspace.
For ModelSim/Questa with batch support create the results directory first.
Launch from root with `vsim -batch -l results/sim.log -do run.do`.
Use the wrapper below for the example to propagate failures to CI.

```tcl
onerror {quit -code 1}
vlib work
vlog -sv rtl/held_byte.sv testbench/top_tb.sv
vsim -onfinish stop work.top_tb
run -all
quit -code 0
```

Check transcript for errors, timeout and exact terminal verdict as well
as process status. Fail the outer test job for missing or conflicting markers.
A script can exit zero after a fatal testbench error. Report vlib/vsim launch
and DLL failures separately as simulation unrun. For the exact register
example, run this Python block from a fresh project root **instead of**
invoking the simulator twice. Use separate roots for each SELFTEST.

```python
from pathlib import Path
import re
import subprocess

log = Path("results/sim.log")
log.parent.mkdir(exist_ok=True)
if log.exists():
    raise SystemExit("Use a fresh run directory")
run = subprocess.run(["vsim", "-batch", "-l", str(log), "-do", "run.do"],
                     timeout=60)
text = log.read_text(errors="replace") if log.is_file() else ""
passed = re.findall(r"^#\s*PASS reg 4/4\s*$", text, re.M)
bad = re.search(r"\b(?:FAIL|INCOMPLETE|Fatal:|Error:|Errors:\s*[1-9])", text)
if run.returncode or len(passed) != 1 or bad:
    raise SystemExit("Inspect DUT or tool evidence in this run")
```

Adjust the expected marker and transcript prefix for the actual suite and
simulator version. For separate injections inspect the recorded ID and
reason even when the wrapper returns nonzero.

## Alternative installed tools

Select the applicable flow. Run each command separately and check exit
before continuing. Create the permitted results directory first.

```text
iverilog -g2012 -s top_tb -o results/reg.vvp rtl/held_byte.sv testbench/top_tb.sv
vvp results/reg.vvp
verilator --lint-only -Wall --top-module held_byte rtl/held_byte.sv
verilator --binary --timing --assert --top-module top_tb rtl/held_byte.sv testbench/top_tb.sv
```

Execute the generated Vtop_tb binary separately for simulation. Inspect
warnings, language support and assertion coverage. For cocotb use the project
runner with explicit HDL sources, top, Python module and simulator. Verify
test discovery and XML results. For a VHDL-2008 counterpart with matching
entity names and termination use

```text
ghdl -a --std=08 rtl/held_byte.vhd testbench/top_tb.vhd
ghdl -e --std=08 top_tb
ghdl -r --std=08 top_tb --assert-level=error --stop-time=500ns
```

A stop-time exit without the planned end marker is incomplete. Use a
testbench watchdog for explicit deadline violations.

## Vivado and Quartus STA

1. Pin top, part, speed grade, board, tool, seed and exact constraints.
   In XDC or SDC an illustrative 100 MHz primary clock is
   `create_clock -name core -period 10.000 [get_ports clk]`.
   Define generated clocks, uncertainty and min/max I/O delays from external
   timing. Check clock interactions, missing constraints and CDC. Justify
   every false path, clock group and multicycle setup/hold pair.
2. Synthesize and inspect inferred RAM types, DSP mapping, latches,
   truncation, multi-drivers and warnings. Review implementation after
   place and route or Quartus Fitter. Keep estimates separate.
3. In Vivado inspect `report_timing_summary`, `report_utilization` and
   `report_cdc`. In Quartus use TimeQuest setup, hold, clock and unconstrained
   path reports and Fitter resource summaries. Check all required corners.
4. For zero skew and uncertainty, setup needs
   $T\ge t_{cq,max}+t_{logic,max}+t_{setup}$ including routing.
   Hold needs $t_{cq,min}+t_{logic,min}\ge t_{hold}$.
   Use tool slack including actual skew and uncertainty. Pipeline or reduce
   fanout for setup. Use implementation hold repair and review clock routing
   for hold. Slowing the clock does not fix a same-edge hold violation.
5. Check post-route setup and hold worst slack ≥ 0, total negative slack
   zero, no failing endpoints or unexplained unconstrained paths, recovery,
   removal and pulse widths. Repeat after every change and recheck latency.
   Without full constraints report closure as unverified.

Report LUT/ALM and FF used/available and %, DSP and BRAM blocks, achieved
Fmax per clock when reported, cycles, microseconds, throughput and power
estimate with activity assumptions. Before approved board tests check I/O
standards, voltage banks, exact pins and polarity. On boards with active-low
HEX and KEY signals invert segment logic and synchronize/debounce buttons.
Require captured physical output against a known stimulus for hardware claims.

Workflow concepts from REPO-16 vsynth and REPO-18 fpga (Apache-2.0).
