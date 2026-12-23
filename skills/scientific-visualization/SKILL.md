---
name: scientific-visualization
description: Use when designing or generating publication-quality scientific figures (Matplotlib/Seaborn/Plotly vector PDF/SVG, confusion matrices, learning curves, CIs, error bars) or code-based architecture diagrams (Mermaid/TikZ/Graphviz/SVG) with strict anti-distortion checks. Not for general pandas CSV cleaning or paid external AI image APIs.
---

# Scientific Visualization & Reproducible Figures (V5)

Build honest, accessible, publication-ready charts (`.pdf`, `.svg`, high-DPI `.png`) and code-native technical diagrams (`Mermaid`, `TikZ/PGFPlots`, `Graphviz`, `SVG`) strictly from verified data—**100% offline/local** with zero data fabrication or paid third-party raster APIs.

**Sibling Boundaries:**
- Exploratory pandas/SQL cleaning & EDA profiling -> `analytics-data-analysis`.
- Integrating figures inside a conference LaTeX file -> `latex-paper-workflow`.

## Non-Negotiable Anti-Distortion Rules

1. **Never Alter or Invent Data Points:** Never smooth out anomalies silently, invent interpolated values, drop inconvenient points without explicit annotated exclusion rules, or alter source tables to look prettier.
2. **Exact Reproducibility From Source Script:** Save the standalone deterministic script + exact CSV/JSON data reference alongside the generated figure so every plot can be regenerated identically.
3. **Explicit Uncertainty & Missingness:** Declare whether bars/bands show `SD`, `SE`, `95% CI`, or `IQR`, plus exact $n$ / seed count. Render missing/unrun cells distinctly (`gap`, hatch, `"N/A"`)—never connect missing segments as observed measurements or replace unrun cells with `0`.
4. **Honest Scales & Units:** Bar/area charts **must** include zero baseline; dual Y-axes require aligned zero/explicit justification; log axes must declare base and handle `<= 0` cleanly; every axis carries exact physical/metric units (`Accuracy (%)`, `Latency (ms)`).

## Workflow

### Step 1: Lock Evidence, Medium & Geometry
Determine target medium (`IEEE 2-col 3.5 in / 7.16 in`, `NeurIPS 5.5 in`, `Word/Report`, or `16:9 Slide`), metric semantics, uncertainty estimator, and exact colorblind-safe semantics (`Okabe-Ito` categorical, `viridis/cividis` sequential, `RdBu_r` centered diverging).

### Step 2: Enforce Redundant Accessibility & Anti-Overlap Styling
Follow [publication-figure-integrity.md](./references/publication-figure-integrity.md):
- Never encode categories by color alone—pair color with distinct markers (`o, s, ^, D`), line styles (`-, --, :`), hatching, or direct curve labels.
- Probe available host libraries upfront (`matplotlib`, `seaborn`, `plotly`, `PIL`); fall back gracefully to Matplotlib/TikZ/Mermaid/SVG without claiming tools ran when absent.

### Step 3: Render Plot or Architecture Diagram
Use the object-oriented Matplotlib (`fig, ax = plt.subplots(..., layout="constrained")`) or clean TikZ/Mermaid/Graphviz templates in [matplotlib-and-tikz-recipes.md](./references/matplotlib-and-tikz-recipes.md). Prefer **vector PDF/SVG** for LaTeX papers (`>= 300-600 DPI` PNG only when raster required).

### Step 4: Inspect Output File Before Completion
- [ ] Confirm output file exists (`> 0` bytes) and inspect rendered PNG/PDF visually (using `PIL` / `fitz` crop/page inspection) checking for clipped titles, overlapping tick/legend labels, crushed fonts (`< 7 pt` at target column width), and numerical agreement with the raw source table.
