# Entry Diagnostics, Socratic Error Correction & Progress Tracking

## 1. Entry Diagnostic Templates (3-5 Short Questions)

Administer 3-5 targeted questions before multi-session tracks to calibrate depth:

- **Embedded C & Microcontrollers:**
  1. *Bitwise masking:* Given `uint8_t x = 0b11001010;`, what is `x & ~(1 << 3)`?
  2. *Memory-Mapped I/O:* What does `uint32_t *p = (uint32_t *)0x40020014; *p = 0x20;` do physically?
  3. *`volatile`:* Why do variables shared between `main()` and an ISR require `volatile`?
  4. *I²S Audio Framing:* For `16 kHz` stereo Philips I²S (`24-bit` payload inside `32-bit` slots), distinguish payload width from slot width (`BCLK = 16,000 * 2 * 32 = 1.024 MHz`).
- **ML / Deep Learning / Math Foundations:**
  1. *Shapes:* Given `(B, C, H, W)` or $W \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$, state output dimensions.
  2. *Gradients:* Derive $\nabla_W \frac{1}{2}\|y - Wx\|_2^2$.
  3. *Conditioning:* Distinguish $p(x)$ from $p(x \mid z)$ and $\mathbb{E}[Y \mid X=x]$.
  4. *PyTorch Loop:* Distinguish `train()`/`eval()`, `zero_grad()`, `backward()`, `step()`.

## 2. Socratic Error-Pinpointing Rubric
1. Acknowledge valid intuition first; isolate the **exact first broken step**.
2. Classify bug: `Convention/Index` vs `Conceptual/Mechanism` vs `Boundary/Edge Omission`.
3. **Pivot Representation Immediately:** Swap abstract algebra for `2x2` counts, 4-bit wraparound (`0111 + 1 = 1000`, `C=0, V=1` mapping back to bit `31`), or `B=2` tensor prints.

## 3. Evidence-Gated Weak-Spot Tracker (`progress.md`)
Log weak spots **only** from observed calculation/code errors in learner work, pairing each entry with concrete work evidence and a targeted re-test prompt—never log clarification questions as misconceptions.
