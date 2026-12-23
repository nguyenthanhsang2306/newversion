# Matplotlib, Seaborn, Confusion Matrices & Diagrams Recipes

## 1. Publication Multi-Seed Learning Curve & Error-Band Template
```python
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 8.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,   # TrueType editable text in Illustrator/Acrobat
    "ps.fonttype": 42,
})
OKABE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00"]
markers = ["o", "s", "^", "D", "v"]
linestyles = ["-", "--", "-.", ":", "-"]

fig, ax = plt.subplots(figsize=(5.5, 3.2), layout="constrained")
# For each method: plot mean line + shaded +/- 1 std or 95% CI, redundant marker+linestyle
# ax.plot(x, mean, color=OKABE[i], marker=markers[i], linestyle=linestyles[i], label=f"{name} (n={n})")
# ax.fill_between(x, mean - err, mean + err, color=OKABE[i], alpha=0.18)
# ax.set(xlabel="Incremental Task Index t", ylabel="Average Accuracy (%)")
# fig.savefig("figures/learning_curve.pdf")   # Vector for paper
# fig.savefig("figures/learning_curve.png", dpi=300)  # Raster for visual inspection
```
*(Remember: `layout="constrained"` replaces `tight_layout()`; avoid both simultaneously.)*

## 2. Annotated Confusion Matrix & Diverging Heatmap
- Use `cmap="cividis"` or `"Blues"` for positive accuracy/counts and `TwoSlopeNorm(vcenter=0)` + `cmap="RdBu_r"` for `Delta / BWT` matrices.
- Auto-switch cell text contrast by computing exact **WCAG 2.x contrast ratios** after alpha-compositing RGBA onto the cell backdrop (`#FFFFFF`) and inverse-gamma linearizing sRGB channels (`L_dark = _lin(0x11 / 255.0)` for `#111111`, avoiding naive RGB or pure-black thresholds):
  ```python
  r, g, b, a = im.cmap(im.norm(val))
  r, g, b = (a * c + (1.0 - a) * 1.0 for c in (r, g, b))
  def _lin(u): return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4
  L = 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)
  L_dark = _lin(17.0 / 255.0)
  txt_color = "#111111" if (L + 0.05) / (L_dark + 0.05) >= 1.05 / (L + 0.05) else "white"
  ```

## 3. Code-Native Architecture & System Diagrams
- **Mermaid (`flowchart LR / TD`, `stateDiagram-v2`):** Quote node labels containing parentheses/brackets (`n1["LayerNorm (d=768)"]`); avoid `<br>` or raw HTML tags when targeting standard Markdown/Antigravity renderers.
- **LaTeX TikZ (`tikzcd` / `pgfplots`):** Use relative node positioning (`right=1.2cm of enc`), shared style classes (`block/.style={draw, rounded corners=2pt, minimum height=0.8cm}`), and verify `\pgfplotsset{compat=1.18}` compatibility cleanly.
- **Graphviz DOT / Pure SVG:** Ideal for state machines, DAGs, and memory hierarchies rendered deterministically without external APIs.
