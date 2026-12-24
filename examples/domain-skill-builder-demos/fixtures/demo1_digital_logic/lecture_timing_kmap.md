# Lecture Notes: Timing & Karnaugh Map (Simulated Synthetic Fixture)

## 1. Clock Skew Convention (`clock skew`)

In this synthetic course, clock skew is defined by the lecturer convention:

- `T_skew = t_launch - t_capture`
- Positive skew (`t_launch > t_capture`) reduces effective setup margin unless accounted for in setup slack:
  `Slack_setup = T_clk - t_cq - t_comb - t_setup - T_skew`

## 2. Karnaugh Map Minimization (`karnaugh map`)

- Group prime implicants in power-of-two rectangles (`1`, `2`, `4`, `8`).
- Cover every minterm `1` with minimum literal count; include `X` (don't-care) only when it enlarges a power-of-two group.
- Example 4-variable SOP for `f(A,B,C,D) = sum_m(0,1,2,3,5,7)`: minimal cover is `A'B' + A'D`.
