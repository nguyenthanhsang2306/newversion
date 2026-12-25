# AMD/Xilinx Vivado, AXI-Stream/DMA & PYNQ-Z2 / Kria K26 Flow

Extend RTL verification (`rtl-systemverilog-mentor`) cleanly when targeting AMD/Xilinx Zynq-7000 (`PYNQ-Z2`, `xc7z020clg400-1`) or Zynq UltraScale+ MPSoC (`Kria KV260/KR260`, `xck26-sfvc784-2LV-c`) AI accelerators via AXI4-Stream + AXI DMA.

## 1. Vivado Non-Project vs Project Batch Flow (Tcl Hygiene)

- Prefer reproducible non-project or script-generated project Tcl flows checked into VCS (exclude `.cache/`, `.runs/`, `.gen/`, `.ip_user_files/` from clean release checks).
- Pin exact board/part (`set_part`), IP catalog versions, and XDC clock/IO constraints (`create_clock`, `set_input_delay`/`set_output_delay`, physical pin `PACKAGE_PIN` & `IOSTANDARD` verified against board schematic — never reuse PYNQ-Z2 XDC constraints on Kria K26!).
- Report timing closure strictly after `route_design` (`report_timing_summary -delay_type min_max`, `WNS >= 0`, `WHS >= 0`, `TPWS == 0`), resource utilization (`report_utilization`: LUT/FF/BRAM/URAM/DSP48), and DRC warnings (`report_drc`).
- Never launch device programming (`program_hw_devices`) without confirming board serial, JTAG/boot mode, and explicit user authorization.

## 2. AXI4-Stream & AXI DMA Protocol Invariants

### AXI4-Stream (`AXIS`) Handshake & Framing
- Transfer occurs **only** on `rising_edge(aclk)` when `tvalid && tready`.
- Hold `tvalid`, `tdata`, `tlast`, and `tkeep` stable across any stall cycle (`tvalid && !tready`); downstream **must not** require `tvalid` before asserting `tready` in combinatorial loops (use skid buffers / registered slices to break combinational `tvalid -> tready -> tvalid` deadlocks).
- **Packet Framing (`TLAST`)**: AXI DMA Simple & Scatter-Gather rely on **exact** `TLAST` on the final beat of an S2MM transfer. Missing `TLAST` stalls `dma.recvchannel.wait()` indefinitely; premature `TLAST` truncates the descriptor and leaves residual beats corrupting the next frame.
- **Byte Enables (`TKEEP`)**: Set all bits of `tkeep` (`'1`) on full beats; handle partial tail beats cleanly or align accelerator tensor frames to DMA beat width (32/64/128 bits).

### AXI4-Lite Control & AXI DMA (Simple vs Scatter-Gather)
- Synchronize `aresetn` cleanly per clock domain; release reset synchronously (`>= 2` FF stages) and assert active-low reset for at least `16` slowest-clock cycles across Xilinx IP blocks (`AXI DMA` requires synchronous reset pulse per PG021).
- In `Simple` DMA mode, `BUFFER_LENGTH` register limits max transfer per call (`Width of Buffer Length Register`, default `14` bits = `16 KB` unless raised up to `26` bits = `64 MB` in IP config!). Verify `transfer_bytes <= (1 << buffer_len_width) - 1` cleanly before building overlay!
- Configure `Unaligned Transfers` intentionally (`Unaligned` disabled requires `4-byte`/`beat-width` aligned DMA addresses).

## 3. PYNQ-Z2 & Kria K26 Overlay Packaging & Runtime Checklist

1. **Matching Hardware Handoff Artifacts (Critical):**
   Every PYNQ overlay loads two files whose base names MUST match and stem from the exact same Vivado build:
   - `<name>.bit` (bitstream generated after `write_bitstream` — or `.dtbo`/`.bin` for Kria `dfx-mgr`/`xmutil` dynamic slots)
   - `<name>.hwh` (hardware handoff generated from Block Design `bd`; NEVER pair stale `.hwh` from an older synthesis run with a new `.bit`!)
   - Archive `<name>.xsa` (`write_hw_platform -fixed -include_bit`) cleanly if rebuilding PetaLinux/Vitis firmware.
2. **PYNQ-Z2 vs Kria K26 Platform Differences:**

| Property | PYNQ-Z2 (Zynq-7000) | Kria K26 (ZynqMP KV260/KR260) |
|---|---|---|
| Architecture | 32-bit dual Cortex-A9 PS + Artix-7 PL | 64-bit quad Cortex-A53 PS + UltraScale+ PL (DSP48E2, URAM) |
| Typical PS-PL DMA Ports | `HP0..HP3` (64-bit, non-coherent -> **flush/invalidate CMA caches**) or `ACP` | `HPC0/HPC1` (cache-coherent with CCI if `AxCACHE`/`AxPROT` wired cleanly) or `HP0..HP3` (non-coherent CMA flush/invalidate needed!) |
| Loading Flow | `Overlay("design.bit")` directly via FPGA manager | `Overlay` (PYNQ-DPU/Kria-PYNQ image) or `xmutil loadapp` with `.dtbo`+`.bin` |

3. **DMA Python Runtime & Coherency Invariants (`pynq`):**
   - Allocate buffers via `from pynq import allocate` (`shape=...`, `dtype=np.int8` / `np.uint32`, physically contiguous CMA memory — never pass ordinary pageable NumPy arrays!).
   - Start S2MM (`recvchannel.transfer(out_buf)`) **before or concurrently** with MM2S (`sendchannel.transfer(in_buf)`) if the accelerator has shallow output FIFOs so backpressure never deadlocks MM2S.
   - Verify **cache coherency**: call `in_buf.flush()` before `sendchannel.transfer(in_buf)` and `out_buf.invalidate()` after `recvchannel.wait()` unless explicitly validated hardware CCI coherency on HPC ports.
   - Guard `.wait()` loops in test scripts with host timeout or status register polling (`MM2S_DMASR` / `S2MM_DMASR`) so missing `TLAST` fails diagnostically instead of hanging the board.

## 4. Six-Tier Hardware Evidence Contract

- **Simulated (`xsim` / Icarus / Verilator / cocotb):** proves RTL AXIS handshake, `TLAST` count, and 0-LSB golden parity vs Python reference. Does NOT prove Vivado timing closure, DMA IRQ/CMA coherency, or board voltage stability.
- **Static / Routed (`Compiled`):** proves Vivado synthesis + implementation `WNS >= 0`, `WHS >= 0`, matching `.bit` + `.hwh`, and valid DMA address map (`SEG` non-overlapping). Does NOT prove physical hardware execution!
- **Hardware verified:** requires actual board overlay load, `MM2S/S2MM` DMA status checks (`Halted==0`, `Err==0`), loopback/end-to-end golden tensor comparison on physical PYNQ-Z2 or Kria K26, and measured latency/power tagged `[Hardware verified]`.
