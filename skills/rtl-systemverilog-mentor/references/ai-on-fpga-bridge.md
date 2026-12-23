# Bit-exact AI and DSP implementation

## Arithmetic contract

Declare signed two's-complement Qm.n here as one sign bit plus m integer and
n fractional bits. Record scale, zero point, per-channel axis, packed INT4
nibble order, signed extension, product width, rounding, overflow and bias
scale. Keep full precision through the dot product unless the contract
explicitly rounds intermediate stages.

For N positive terms use the conservative product-sum width
$W_w+W_x+\lceil\log_2 N\rceil$ for unshifted signed operands before bias.
For 64 signed INT8 pairs this gives 22 bits. For INT4 pairs it gives 14.
Recompute bounds after zero-point subtraction, bias and residual addition.
Choose a physical accumulator at least as wide and prove its extremes fit.

Example round-to-nearest, ties away from zero followed by saturation.
Match the actual quantizer if it uses a different tie rule.

```python
def requant(acc, shift, width):
    assert shift >= 0 and width > 0
    mag = abs(acc)
    if shift:
        mag = (mag + (1 << (shift-1))) >> shift
    q = -mag if acc < 0 else mag
    limit = 1 << (width-1)
    return max(-limit, min(limit-1, q))

assert [requant(x,1,4) for x in (-20,-3,-1,1,3,20)] == [-8,-2,-1,1,2,7]
```

Widen before negating the most negative value or adding a rounding offset.
For signed RTL use explicit signed casts and arithmetic `>>>` where applicable.
A bare shift rounds negative values downward. Verify positive and negative
ties, shift zero and both rails before narrowing.

## Architecture and evidence

1. Register inputs, multiply, register product and accumulate in DSP MAC
   stages. Align valid, channel and last with every pipeline stage. Freeze
   or buffer the whole path under stalls. Check initiation interval (II).
2. For a systolic array compare weight-, row- and output-stationary reuse.
   Skew row and column inputs so matching k terms meet at each PE. For a
   unit-hop R × C array with K reduction steps, budget K+R+C−2 active
   wavefront cycles before extra pipeline or stall costs. Check edge tiles.
3. Fit weights, activations, partial sums and double buffers in BRAM.
   Check ports, banking and alignment. DMA fills the inactive bank while
   the active tile computes. Swap only after both operations complete.
   Bound MAC/s by the lesser of PE count × clock / II and sustained bytes/s
   × MACs per byte. Count a MAC consistently when quoting operations.
4. In HLS use bounded loops, explicit-width types and array partitioning
   matching memory ports. Compare requested versus achieved II, dependency
   stalls and resource growth after unrolling. Run C simulation and C/RTL
   co-simulation against the same vectors. Inspect synthesis and routed STA.
5. Implement ReLU/ReLU6 clamps and bounded LUT or piecewise-linear
   approximations for sigmoid, tanh, SiLU or GELU. Sweep the approximation
   domain and include clipping error in the model. Avoid direct real exp().
6. Freeze QAT/PTQ parameters. Export `weights.hex`, `inputs.hex` and
   `expected_outputs.hex` from an integer Python model with fixed packing.
   Verify hashes, counts and signed decoding. Load via `$readmemh`. Compare
   each accepted output and last marker for 0 LSB mismatch before synthesis.
   Report first divergent layer, channel, cycle, accumulator and shift.
