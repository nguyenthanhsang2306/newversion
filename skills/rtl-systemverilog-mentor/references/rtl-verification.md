# RTL verification from plan through diagnosis

## Independent plan

Create a nonempty manifest of suite, ID, count, stimulus, oracle and deadline
before running. Keep it independent of the stimulus loop. Reject missing,
empty or truncated memory files. Count completed checks, not just launches.
Use a scoreboard for ordering even when test IDs can run out of order.

| Group | Required observations |
|---|---|
| Reset | initial state, first usable edge, reset mid-transfer, flushed work |
| Normal | single and consecutive transactions, known latency and ordering |
| Bounds | zero, extrema, signed overflow, depth−1, full and wrap |
| Conflict | simultaneous push/pop at empty and full under specified policy |
| Flow control | random stalls, long backpressure, idle, frame end, recovery |
| Faults | illegal inputs as specified, watchdog and separate checker injections |

For FIFO testing push accepted inputs into a reference queue. Compare and
remove the oldest on an accepted read, with expected latency per contract.
For simultaneous operations derive both grants from pre-edge state. Test
whether a full FIFO permits replacement. Never assume bypass at empty.

## Minimal self-checking example

Use these two source files for a fresh demonstration. The DUT is a one-stage
register with synchronous reset and enable. Test IDs belong to suite `reg`.

```systemverilog
module held_byte(input logic clk, rst_n, en, input logic [7:0] d,
                 output logic [7:0] q);
  always_ff @(posedge clk)
    if (!rst_n) q <= 0;
    else if (en) q <= d;
endmodule
```

```systemverilog
`timescale 1ns/1ps
module top_tb;
  logic clk=0, rst_n=0, en=0;
  logic [7:0] d=0, q;
  int seen [0:3];
  int errors=0, stray=0;
  held_byte dut(.*);
  always #5 clk = !clk;
  initial #500 $fatal(1, "FAIL watchdog");
  task automatic step(input int id, input bit reset_n, load,
                      input logic [7:0] x, expected);
    @(negedge clk);
    rst_n=reset_n; en=load; d=x;
    @(posedge clk); #1;
    if (id<0 || id>3) stray++;
    else seen[id]++;
    if ($isunknown(q) || q !== expected) begin
      $display("reg %0d got=%h expected=%h time=%0t",id,q,expected,$time);
      errors++;
    end
  endtask
  initial begin
    for (int j=0; j<4; j++) seen[j]=0;
    step(0,0,1,8'hff,0);
    step(1,1,1,8'ha5,8'ha5);
    step(2,1,0,0,8'ha5);
    step(3,0,0,0,0);
    if (errors) $fatal(1,"FAIL mismatch");
    for (int j=0; j<4; j++)
      if (seen[j]!=1) $fatal(1,"INCOMPLETE reg %0d count=%0d",j,seen[j]);
    if (stray) $fatal(1,"INCOMPLETE stray");
    $display("PASS reg 4/4");
    $finish;
  end
endmodule
```

Require a clean exit and the fresh terminal marker. Never trust stale logs.
In a separate authorized SELFTEST run inject one known wrong expected byte.
Check the exact ID and reason for detection. A compilation error or unrelated
timeout fails to demonstrate checker sensitivity. Record expected, caught,
missed and unexpected injections separately from the normal verdict.

## Cycle model and result aggregation

Model the contract independently of DUT internals. At each cycle use the
same reset, enable and stimulus, advance state once, then sample settled
outputs. For combinational handshakes save grants before the active edge.
Example Python for the register above and a general suite classifier follows.

```python
from collections import Counter

def golden(rows):
    q = None
    for cycle, (rst_n, en, data) in enumerate(rows):
        if not rst_n:
            q = 0
        elif en:
            q = data & 255
        yield cycle, q

def verdict(plan, checked, *, errors=None, unknowns=None, timeouts=None, clean=None):
    counts = (errors, unknowns, timeouts)
    if any(n is not None and n > 0 for n in counts):
        return "FAIL"
    if clean is not True or counts != (0, 0, 0):
        return "INCOMPLETE"
    if not plan or any(type(n) is not int or n <= 0 for n in plan.values()):
        return "INCOMPLETE"
    return "PASS" if dict(Counter(checked)) == plan else "INCOMPLETE"

rows = [(0,1,255), (1,1,165), (1,0,0), (0,0,0)]
assert list(golden(rows)) == list(enumerate([0,165,165,0]))
plan = {("reg", i): 1 for i in range(4)}
ids = list(plan)
# Set clean only after checking fresh terminal marker and simulator exit.
complete = dict(errors=0, unknowns=0, timeouts=0, clean=True)
assert verdict(plan, ids) == "INCOMPLETE"
assert verdict(plan, ids[::-1], **complete) == "PASS"
assert verdict(plan, ids + ids[:1], **complete) == "INCOMPLETE"
assert verdict(plan, [], **complete) == verdict({}, [], **complete) == "INCOMPLETE"
assert verdict(plan, ids, unknowns=1) == "FAIL"
```

For cocotb drive at FallingEdge, wait for RisingEdge and then ReadOnly before
reading registered outputs. Reject X/Z before integer conversion. Compare
each deterministic field and cycle against `golden`, including hold and
reset. Pin simulator, seed and timescale. A two-state run alone leaves X/Z
coverage open. Preserve a four-state run for that requirement.

## SVA and debug

Example AXI-Stream properties for an assertion-capable simulator follow.

```systemverilog
assert property (@(posedge clk) disable iff (!rst_n)
  valid && !ready |=> valid && $stable({data,last}));
assert property (@(posedge clk) disable iff (!rst_n)
  valid |-> !$isunknown({data,last}));
cover property (@(posedge clk) disable iff (!rst_n)
  valid && !ready ##1 valid && ready);
```

Check valid/ready themselves for unknowns after reset. Require antecedent
hits and cover evidence. Report unsupported or disabled assertions as gaps.
For progress bounds state the environment fairness assumption first.

Record suite, ID, seed, revision, command, exit, cycle, inputs, expected,
observed and first failing hierarchy path. Trace backward from the first
divergence through clock/reset, driver, model, scoreboard and RTL. Group
shared causes. If the spec permits two outcomes request the missing rule.
Rerun the minimal case and full matrix after an authorized repair.

Workflow concepts from REPO-16 vtestgen, vtestrun and vdebug, and REPO-14
readable-verilog-model and readable-verilog-verify (Apache-2.0).
