# LaTeX Typesetting, TikZ/PGFPlots & Static Verification Gate

## 1. Clean Preamble & Cross-Platform Overleaf Compatibility
- Prefer UTF-8 safe packages (`\usepackage[utf8]{inputenc}` only if needed on old pdfTeX; `\usepackage[T1]{fontenc}`, `\usepackage{amsmath,amssymb,amsthm,mathtools}`, `\usepackage{booktabs}`, `\usepackage{microtype}`, `\usepackage{graphicx}`, `\usepackage{xcolor}`, `\usepackage{algorithm,algpseudocode}`, `\usepackage[capitalize,noabbrev]{cleveref}`).
- Avoid `\write18` / `--shell-escape` dependencies when targeting Overleaf or automated camera-ready pipelines unless pre-compiled figure PDFs are checked in.
- Keep vector graphics (`.pdf` from Matplotlib/TikZ) over lossy JPEGs for charts and diagrams (`\includegraphics[width=\linewidth]{figures/...}`).

## 2. TikZ, PGFPlots & Math Matrix Checklist
- **Math Operators & Vectors:** Define `\DeclareMathOperator*{\argmin}{arg\,min}` etc.; use `\mathbf{}` / `\boldsymbol{}` consistently for matrices/vectors vs scalars; wrap multi-letter subscripts in `\mathrm{}` or `\text{}` (`x_{\text{train}}`, never `$x_{train}$`).
- **Dimensions & Notation Audit:** Verify inner matrix products agree ($W \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$, $Wx \in \mathbb{R}^{d_{\text{out}}}$), expectations show random variable subscript ($\mathbb{E}_{x \sim p}[\cdot]$), and algorithm loop variables match text prose.
- **TikZ / PGFPlots:** Parameterize distances with `node distance`, avoid overlapping labels (`\small` / `font=\footnotesize`), and prefer exact CSV/table plots (`\addplot table`) over inline fabricated curves.

## 3. Static + Compile Audit Before Submission
Run in workspace before signing off:
```powershell
# Check undefined references, overfull boxes > 10pt, or missing citations in main.log (if pdflatex ran)
Select-String -Path "*.log" -Pattern "Undefined|Multiply defined|Overfull \\hbox|Warning: Citation|Fatal error|!"
# Check unresolved placeholders or unescaped Unicode in .tex/.bib
Select-String -Path "*.tex","*.bib" -Pattern "PLACEHOLDER|Missing:|TODO|FIXME"
```
If `pdflatex` is unavailable on host, inspect `.tex` + `.bib` statically for balanced braces `{}` / `\begin...\end` pairs, matching `\ref{}` <-> `\label{}`, and matching `\cite{}` <-> `.bib` keys, and mark compilation status honestly as `STRUCTURALLY VALID (pdflatex missing; not compiled)`.
