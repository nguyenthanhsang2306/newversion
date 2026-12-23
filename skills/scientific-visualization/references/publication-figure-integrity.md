# Publication Figure Integrity & Accessible Design Rules

Distilled under MIT/Apache-2.0 (`K-Dense-AI/scientific-agent-skills` `scientific-visualization`, `Mindrally/skills` `matplotlib-best-practices`, `Orchestra` `academic-plotting`). Strictly offline—external paid raster APIs excluded.

## 1. Anti-Deception Checklist (Check Before Saving Any Plot)

| Principle | Pass Requirement | Common Distortion Rejected |
|---|---|---|
| **Baseline Integrity** | Bar & stacked-area charts start at `0` | Truncated bar axes exaggerating small differences (`91%` vs `92%` looking `5x` taller) |
| **Line & Scatter Scales** | Nonzero range allowed *only* when clearly visible/justified; axis breaks marked unmistakably | Cherry-picked zoom hiding noisy baseline runs |
| **Uncertainty Clarity** | Caption + legend state metric (`mean ± std` over `n=5` seeds, `95% bootstrap CI`), never silent error bars | Labeling `SE` implicitly as spread or omitting seed count |
| **No Hidden Missing Data** | Missing/unrun experiments plotted as blank/hatched `"Not Tested"` gaps, never `0` or linearly bridged | Connecting `Step 0 -> Step 50` over missing checkpoint runs |
| **Consistent Panel Scales** | Side-by-side panels comparing conditions share identical `xlim` / `ylim` / color `vmin..vmax` | Shifting colormaps per heatmap making small noise match huge weights |
| **Zero Decorative 3D** | Avoid 3D bar/pie charts that distort area/perspective judgment | Tilted pie slices & unnecessary perspective grids |

## 2. Publication Geometry & Colorblind-Safe Palettes

- **Okabe-Ito Categorical Palette (High Distinguishability in Deuteranopia/Grayscale):**
  `["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442", "#000000"]`
- **Target Widths:** IEEE 2-col (`3.5 in` single / `7.16 in` double); NeurIPS (`5.5 in` full width); font sizes `>= 8 pt` at true printed size (`axes.labelsize=9`, `xtick/ytick=8`, `legend=8`).
- **Vector First:** Export `.pdf` (or `.svg` -> Inkscape/Word) for crisp scaling in LaTeX/DOCX; save fallback `300+ DPI` PNG cleanly when embedding in Markdown/PPTX or inspecting visually.
