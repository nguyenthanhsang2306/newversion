# Synthesizable SystemVerilog, Testbenches & FPGA Implementation Guide

Quick reference for clean RTL design, non-vacuous automated verification, relative path alignment, and FPGA timing closure.

## 1. Zero-Latch 2-Block FSM Template

```systemverilog
typedef enum logic [1:0] {S_IDLE, S_RUN, S_DONE} state_t;
state_t state, next_state;

always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= S_IDLE;
    else        state <= next_state;
end

always_comb begin
    next_state = state; // Default assignments prevent inferred latches
    done       = 1'b0;
    case (state)
        S_IDLE: if (start) next_state = S_RUN;
        S_RUN:  next_state = S_DONE;
        S_DONE: begin
            done       = 1'b1;
            next_state = S_IDLE;
        end
        default: next_state = S_IDLE;
    endcase
end
```

---

## 2. Non-Vacuous Self-Checking Testbench & `SELFTEST` Rules

A bare `int errors = 0;` counter prints `ALL TESTS PASSED` even when stimulus vectors are commented out or skipped. Every normal DUT testbench must verify **coverage completeness + X/Z cleanliness + watchdog boundedness + error count**:

1. **Normal DUT Run (`PASS / INCOMPLETE / FAIL`):**
   - Use `(suite, test_id)` pairs whenever test IDs are unique only within each suite, and verify exact expected run counts when a valid ID executes multiple times.
   - Classify as **`INCOMPLETE`** (never `PASS` or `0/N`) if `planned_count == 0`, any planned ID has `seen_count != expected_count`, or any unknown/stray ID appears. Out-of-order execution passes only if every planned `(suite, id)` matches its expected run count with zero errors.
   - Classify as **`FAIL`** if `errors > 0`, `timeouts > 0`, or `$isunknown(got)` fires on required deterministic outputs.
2. **`SELFTEST` (Fault Injection) Stream:**
   - Run fault injection as an explicitly separate mode/suite (`+SELFTEST` or separate log). Verify that each injected fault triggers an expected `[SELFTEST-CAUGHT]` detection; **never** merge intentional `SELFTEST` detections into normal DUT bug counts.
   - During read-only evaluation requests (*"audit only, keep TB unchanged"*), never modify testbench files; report missing vectors, unrun IDs, and `SELFTEST` vs. DUT counts separately.

```systemverilog
`timescale 1ns/1ps
module top_tb;
    localparam int NUM_TESTS = 4;
    logic clk = 1'b0, rst_n = 1'b0;
    int errors = 0, timeouts = 0, stray_ids = 0;
    int expected_cnt[NUM_TESTS] = '{1, 1, 1, 1};
    int seen_cnt[NUM_TESTS]     = '{default: 0};

    always #5 clk = ~clk; // 100 MHz clock

    // Instantiate DUT: dut u_dut (.*);

    task automatic check_vec(
        input int test_id, input logic [7:0] got, input logic [7:0] exp, input string label
    );
        if (test_id < 0 || test_id >= NUM_TESTS) begin
            $display("[STRAY] id=%0d (%s) @ %0t", test_id, label, $time);
            stray_ids++;
            return;
        end
        seen_cnt[test_id]++;
        if ($isunknown(got)) begin
            $display("[FAIL-XZ] id=%0d (%s): got=%b @ %0t", test_id, label, got, $time);
            errors++;
        end else if (got !== exp) begin
            $display("[FAIL] id=%0d (%s): got=0x%0h expected=0x%0h @ %0t", test_id, label, got, exp, $time);
            errors++;
        end
    endtask

    // Watchdog prevents silent simulation hangs
    initial begin
        #100000;
        $display("[FAIL-TIMEOUT] Simulation exceeded watchdog window");
        timeouts++;
        $display("=== FAILED: errors=%0d timeouts=%0d ===", errors, timeouts);
        $finish;
    end

    initial begin
        bit incomplete = (NUM_TESTS == 0);
        #12 rst_n = 1'b1;
        // Apply all planned stimulus IDs 0..NUM_TESTS-1 (or load via $readmemh)
        #20;
        for (int i = 0; i < NUM_TESTS; i++) begin
            if (seen_cnt[i] != expected_cnt[i]) begin
                $display("[INCOMPLETE] id=%0d seen=%0d expected=%0d", i, seen_cnt[i], expected_cnt[i]);
                incomplete = 1'b1;
            end
        end
        if (stray_ids > 0) incomplete = 1'b1;

        if (errors > 0 || timeouts > 0)
            $display("=== FAILED: errors=%0d timeouts=%0d ===", errors, timeouts);
        else if (incomplete)
            $display("=== INCOMPLETE: unrun/mismatched test IDs or stray=%0d ===", stray_ids);
        else
            $display("=== ALL TESTS PASSED (%0d planned IDs verified) ===", NUM_TESTS);
        $finish;
    end
endmodule
```

### Canonical Root Simulation Script (`<project-root>/run.do`)
```tcl
# Invoke vsim from <project-root> so rtl/, testbench/, tests/, and results/ align
if {![file exists results]} { file mkdir results }
vlib work
vlog -sv rtl/*.sv testbench/*_tb.sv
vsim -c work.top_tb -l results/sim.log -do "run -all; quit -f"
```

### 5-Point Simulation Path Audit (For Existing Repos)
When reviewing or fixing an existing repository (do not rename `tb/` to `testbench/` or move `sim/run.do` unless requested), check all five coupled paths from the exact launch `pwd`:
1. **Launch CWD:** Directory where `vsim` / `run.do` runs.
2. **`vlog` source globs:** Ensure no `../rtl/*.sv` parent-escape when running from project root, and match actual `tb/` vs `testbench/` folder name.
3. **`$readmemh` paths:** Relative to the simulator's CWD (e.g., `tests/prog.hex` from root, not `../tests/prog.hex`).
4. **Log / Transcript path:** Output path (`results/sim.log` or `transcript`) resolves to a valid writable directory.
5. **Simulator execution status:** Never report RTL simulation as executed or passing if `vlib`/`vsim` was not run or halted on a DLL/tool error.

---

## 3. FPGA Board Traps & Static Timing Rules

- **Active-Low Peripherals:** Many educational FPGA boards (e.g., DE10-Lite MAX 10) wire 7-segment `HEX` displays and pushbuttons (`KEY`) active-low (`0` turns segment ON / means pressed). Invert segment truth tables and synchronize keys with debouncers.
- **Timing Equations:**
  - *Setup:* $T_{\text{clk}} \ge t_{pcq} + t_{pd} + t_{\text{setup}}$ — break long combinational critical paths with pipeline registers to boost $F_{\max}$.
  - *Hold:* $t_{ccq} + t_{cd} \ge t_{\text{hold}}$ — independent of clock frequency.
- **Metastability Protection (Single-Bit vs. Multi-Bit CDC):** Pass **single-bit** asynchronous inputs or control flags through a 2-stage Flip-Flop synchronizer before entering combinational/FSM logic. **Never** synchronize multi-bit data buses with raw parallel 2-FF chains (skew causes incoherent words); use **Gray-coded pointers, closed-loop `req`/`ack` handshakes, MUX/enable synchronizers, or asynchronous FIFOs** for multi-bit clock-domain crossings.
