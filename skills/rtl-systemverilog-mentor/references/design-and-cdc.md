# From interface contract to implementation

## Architecture and review

1. Capture the spec revision and map each requirement to a module, ports,
   legal parameter range, clock, reset, cycle behavior and verification ID.
   Make widths, byte order, latency under stalls and error responses explicit.
2. Example CPU load path — decode → address ALU → synchronous RAM → writeback.
   Track destination, sign extension, byte enables and valid through the same
   registers as data. On a flush suppress stale writes. Define read-during-write
   explicitly. Combinational read and clocked write imply asynchronous read.
   For synchronous BRAM register the read and align control by that latency.
3. Fill only the requested logic. Keep interface names, hierarchy, generated
   boundaries and existing comments. Trace any spec conflict before editing.
   Explain actual ports, internal state transitions and latency with one
   transaction. Flag unfilled stubs and missing dependencies.
4. Check single drivers, reset coverage, signed casts, truncation, unsized
   literals, parameter edge cases and synthesis support. Exclude delays,
   file-based stimulus and unbounded loops from portable RTL.

## Two-block FSM with synchronous active-low reset

```systemverilog
typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;
state_t state, next_state;
always_ff @(posedge clk) begin
  if (!rst_n) state <= IDLE;
  else        state <= next_state;
end
always_comb begin
  next_state = state;
  done = 1'b0;
  case (state)
    IDLE: if (start) next_state = RUN;
    RUN:  next_state = DONE;
    DONE: begin done = 1'b1; next_state = IDLE; end
    default: next_state = IDLE;
  endcase
end
```

For Verilog-2001 use `wire` for nets, `reg` for procedural targets,
`localparam` encodings, `always @*` with blocking defaults and
`always @(posedge clk)` with nonblocking state updates. For VHDL use
`ieee.numeric_std`, explicit `signed`/`unsigned` and `resize`, an enumerated
state type and `process(all)` in VHDL-2008 or a complete sensitivity list.
Assign defaults before branches. Use `rising_edge(clk)` for registers.
Signal updates take effect after a delta cycle. Use variables for same-process
intermediate calculations. Verify reset and RAM inference in the target tool.

## Ready/valid and CDC

A transfer occurs at the sampling edge with both valid and ready asserted.
Hold valid, data, byte enables and last through backpressure. Prevent ready/valid
combinational loops with buffering. Never advance counters on valid alone.

- Use a destination 2-FF synchronizer for a stable single-bit level. Check
  pulse width or use a toggle with acknowledgment for sparse pulses. Protect
  synchronizer registers from retiming. Synchronize reset deassertion per clock.
- For a multibit bundled transfer hold data stable while synchronizing request,
  capture after the settling interval and acknowledge before reuse. Constrain
  the data path. For continuous unrelated clocks use a dual-clock FIFO.

### Gray-code asynchronous FIFO

For power-of-two depth $2^A$ with A at least 2, use A+1 bit local binary
pointers including wrap, low A bits for RAM addressing and registered Gray
pointers `g = b ^ (b >> 1)`. Each side uses only its own clock.

```text
w_next = w + (wr_en && !full)       modulo 2*depth
r_next = r + (rd_en && !empty)      modulo 2*depth
empty_next = gray(r_next) == sync_wgray
full_next  = gray(w_next) == (sync_rgray XOR (3 << (A-1)))
```

Synchronize each registered Gray pointer through two stages in the other
domain. Register the local next flags. The mask inverts the top two bits.
Assert one-bit-or-zero change on each **source** Gray pointer. A slower
destination may skip codes. Constrain Gray bus skew and maximum delay per
device guidance. Review CDC reports and reset release, including recovery
from one-sided reset using a defined flush/rejoin protocol. Start empty with
writes inhibited until both sides are ready. Expect conservative flag latency.

Exercise unrelated frequencies, phase offsets, full/empty boundaries, wrap,
blocked operations and reset with pending data. Compare only accepted words
in order, accounting for fall-through versus registered output. Simulation
alone cannot establish metastability safety.

Workflow concepts from REPO-16 varch, vdesign, vfill, vexplain and REPO-18
systemverilog (Apache-2.0).
