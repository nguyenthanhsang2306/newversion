---
name: pptx
description: "Use this skill any time a .pptx or .potx file is involved in any way — as input, output, or both. This includes: creating slide decks, pitch decks, or presentations; reading, parsing, or extracting text from any .pptx or .potx file (even if the extracted content will be used elsewhere, like in an email or summary); editing, modifying, or updating existing presentations; combining or splitting slide files; working with templates (.potx), layouts, speaker notes, or comments. Trigger whenever the user mentions \"deck,\" \"slides,\" \"presentation,\" or references a .pptx or .potx filename, regardless of what they plan to do with the content afterward. If a .pptx or .potx file needs to be opened, created, or touched, use this skill."
license: Complete terms in LICENSE.txt
---

# PPTX Creation, Editing, and Analysis

A `.pptx` is a ZIP archive of XML files. Select the workflow matching the task:

| Task | Approach | Detailed Guide |
|---|---|---|
| **Create** a new deck | Write a `pptxgenjs` script as a **Structured Deck** (theme, layouts, placeholders, sections), unless user requests a quick throwaway; then run `apply_theme.js` | [pptxgenjs-and-structured-decks.md](./references/pptxgenjs-and-structured-decks.md) |
| **Edit** existing deck / template | Convert `.ppt` first if needed -> unpack -> `add_slide.py` / reorder `<p:sldIdLst>` / `clean.py` -> edit `ppt/slides/slideN.xml` -> repack -> `validate.py --original` | [editing-and-templates.md](./references/editing-and-templates.md) |
| **Read** text / inspect layouts | `python scripts/slide_text.py deck.pptx` (`<!-- Slide number: N -->` markers); `python scripts/thumbnail.py deck.pptx <prefix>` for labeled layout grid | [editing-and-templates.md](./references/editing-and-templates.md) |
| **Design, Typography & Visual QA** | Color palettes, visual motif, safe-list fonts, Avoid rules, Content/File/Visual QA & PDF-to-image commands | [design-typography-and-qa.md](./references/design-typography-and-qa.md) |

## Bundled Scripts (Paths Relative to This Skill)

| Script | Purpose & Key Flags |
|---|---|
| `scripts/slide_text.py deck.pptx` | Extract titles, text, tables, chart data (scatter/bubble: series names only), image alt text, and speaker notes under `<!-- Slide number: N -->` markers (`.pptx`/`.potx`) |
| `scripts/thumbnail.py deck.pptx [prefix]` | Render labeled grid (`<prefix>.jpg` / `<prefix>-N.jpg`, `.pptx` only); always pass a deck-specific `prefix` |
| `scripts/add_slide.py unpacked/ slide2.xml [--after slideN.xml]` | Duplicate slide or `slideLayoutN.xml` with full package registration; pass `-o out.pptx` when targeting a `.pptx` directly |
| `scripts/clean.py unpacked/` | Remove unreferenced slides, media, and rels **after** `<p:sldIdLst>` is finalized |
| `scripts/apply_theme.js` | `const { applyTheme } = require("<this skill's directory>/scripts/apply_theme.js")`; `await applyTheme("deck.pptx", THEME)` (or CLI `node scripts/apply_theme.js deck.pptx theme.json`) after `pres.writeFile()` |
| `scripts/office/validate.py deck.pptx [--original src.pptx]` | Schema, rels, content-type, chart, and slide XML checks (always pass `--original` for template-derived decks) |
| `scripts/office/soffice.py --headless --convert-to pdf deck.pptx` | Hardened LibreOffice wrapper (use instead of bare `soffice`) |

## Non-Negotiable Execution Rules

1. **`pptxgenjs` critical invariants:** Set `pres.layout` before slides (`LAYOUT_16x9` = 10"×5.625", `LAYOUT_WIDE` = 13.3"×7.5"); never prefix hex colors with `#` or use 8-digit hex; never share mutated option objects; use `isTextBox: true` on non-placeholder `addText`; keep charts native (`dataLabelPosition` must be `ctr`/`inEnd`/`inBase` on stacked charts; combo secondary axes require both 2-entry `valAxes` and `catAxes`); escape `&` as `&amp;` in `pres.company` and `defineSlideMaster()` titles; never reorder `<p:presentation>` children. See [pptxgenjs-and-structured-decks.md](./references/pptxgenjs-and-structured-decks.md).
2. **Template editing invariants:** Complete all add/delete/reorder operations **before** editing slide XML; use `defusedxml.minidom` (not `xml.etree.ElementTree`); delete removed template members' full shape groups and stale `<p:timing>` animations; never emit literal `•` bullets. See [editing-and-templates.md](./references/editing-and-templates.md).
3. **Design discipline:** One message per slide; every slide needs a visual element; prefer safe-list fonts (`Arial`, `Calibri`, `Cambria`, `Times New Roman`, `Courier New`, `Bookman Old Style`, `Century Schoolbook` — never default to `Aptos`; if user asks for another font, add ~10% container slack); never add title underlines or decorative color bars/edge stripes; enforce 0.5" margins and >=14pt body / >=10pt caption floors on new decks (match template sizes when editing). See [design-typography-and-qa.md](./references/design-typography-and-qa.md).

## Mandatory QA Gate (Do Not Skip)

1. **Content QA:** `python scripts/slide_text.py output.pptx` (check leftover placeholders like `lorem`, `TODO`, `[insert`, `xxx`).
2. **File QA:** `python scripts/office/validate.py output.pptx` (or `--original src.pptx` for templates). Fix faults in the generator, not hand-patched XML.
3. **Visual QA:** Convert via `scripts/office/soffice.py --headless --convert-to pdf output.pptx` -> `pdftoppm -jpeg -r 150 output.pdf slide` -> inspect every rendered slide image for text overflow, overlaps, alignment, and contrast.

**Dependencies:** `pptxgenjs` (preinstalled npm), `react-icons`/`react`/`react-dom`/`sharp` (optional SVG icon rasterization), Python `python-pptx`, `Pillow`, `defusedxml`, `lxml`, LibreOffice (`soffice`), and Poppler (`pdftoppm`).
