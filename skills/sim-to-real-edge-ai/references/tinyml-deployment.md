# TinyML conversion and on-target acceptance

## Freeze and compare

1. Record source checkpoint (.pt or .npz) SHA-256 in the generated header
   and compare with the independently pinned training record. Hash the
   artifact separately. Match YAML and header flags for symmetry, activation,
   normalization, clipping, layout, recurrent state, class order and units.
2. Freeze calibration inputs disjoint from evaluation. Cover low signal,
   clipping, relevant environments and rare classes. For QAT freeze observer
   ranges and evaluation mode. Record PTQ/QAT scales, zero points, axis,
   signedness, tie rule, accumulator width, bias scaling and saturation.
3. For each real x, compute `q = clip(round(x/scale) + zero_point)` with
   positive scale and the target's exact rounding convention. Verify
   `x_hat = scale * (q - zero_point)`. For signed INT4 test −8, −1, 0, 7,
   nibble order, odd lengths and sign extension. Confirm packed storage
   and actual compute dtype. Unpacking can erase the expected RAM saving.
4. Feed identical inputs to the frozen reference and exported implementation.
   Include seeded random, real held-out, zero, extrema, threshold and sequence
   reset cases. Compare preprocessed input bytes before layer outputs.
5. Run the project's `verify_export.py` with the actual documented options
   and require failure on a wrong hash, missing vectors, nonfinite values,
   shape drift or a parity miss. If absent, supply a harness within authorized
   scope or mark blocked. Never treat comparing a model to itself as parity.

Example core for the harness with NumPy and assertions enabled. Compare FP32
to FP32 and integer output to the integer oracle at the same scale. Wire
exceptions to a failing process exit. Keep explicit checks even under `-O`.

```python
import hashlib
import numpy as np

def check_export(checkpoint_bytes, pinned, expected, actual, fixed):
    if hashlib.sha256(checkpoint_bytes).hexdigest() != pinned:
        raise ValueError("checkpoint identity")
    a, b = map(np.asarray, (expected, actual))
    if not a.size or a.shape != b.shape or a.dtype != b.dtype:
        raise ValueError("empty or incompatible tensors")
    if fixed:
        if a.dtype.kind not in "iu" or not np.array_equal(a, b):
            raise ValueError("integer mismatch")
    else:
        if a.dtype != np.float32 or not (np.isfinite(a).all() and np.isfinite(b).all()):
            raise ValueError("invalid FP32 tensors")
        if np.max(np.abs(a.astype(float)-b.astype(float))) >= 1e-5:
            raise ValueError("FP32 mismatch")
```

Record maximum absolute error, first bad tensor/index and failing seed.
Compare float baseline versus deployed model on the same held-out labels
using predeclared accuracy, recall or control stability limits. Zero integer
mismatches cannot establish acceptable quantization loss.

## Runtime selection

| Runtime | Verify before accepting a target |
|---|---|
| TFLite Micro | Register required ops and versions. Test AllocateTensors, aligned arena peak, scratch, persistent buffers and Invoke. |
| ONNX Runtime | Check opset, dynamic dimensions, provider/kernel support and fallback. A desktop session proves host parity only. |
| ESP-DL | Match chip, converter, quantization rules, supported operators and internal memory requirements. |
| ESP-SR | Match AFE, wake-word model, sample rate, channel order, chunk size and task cadence. Test false triggers and missed chunks. |
| STM32Cube.AI | Inspect generated validation, supported layers, Flash weights and activation pool map. Verify board latency separately. |
| CMSIS-NN | Check core ISA, kernel shape, per-channel multiplier/shift, scratch alignment and reference fallback cost. |

## Memory and deadlines

- Per memory bank total the peak simultaneous allocations for code/data,
  arena, stacks, camera, audio, DMA, decoder, radio/TLS and safety margin.
  Count scratch already inside an arena only once. Verify largest contiguous
  block, lifetime, cache and DMA reachability. Keep required buffers in
  internal SRAM. Benchmark any eligible placement in PSRAM under contention.
- Example — 320 × 240 RGB565 uses 153,600 bytes per buffer, two use 307,200.
  For OV2640/OV5640 JPEG measure worst observed frame size plus decode scratch.
  At 15 fps the frame interval is 66.67 ms. Bound capture, queue, resize,
  inference and response against the actual latency requirement separately.
- I2S at 16 kHz with 320 samples gives 20 ms per chunk. For 160-sample hops
  sustain a new window every 10 ms. Include acquisition, queue, feature
  extraction, inference, scheduling and output. Check ring depth, worst
  service gap, overruns and drop policy under concurrent camera and radio.
- Report samples, warm-up, p95, p99, max and deadline misses. Observed
  maxima alone cannot prove hard worst-case bounds. Missing target data
  leaves memory and timing acceptance open.
