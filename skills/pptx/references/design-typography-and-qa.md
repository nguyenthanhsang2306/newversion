# Design, Typography & Mandatory QA

## Deck Content and Flow

- **One message per slide.** A deck goes theme by theme, message by message.
- **A common structure is the pyramid:** the main message up front, an executive summary that previews the sections, the sections themselves, then a conclusion, usually with next steps that act on the findings.
- **Match the structure to the size of the deck.** A short deck might not need an introduction and a conclusion; a long deck might need dividers between topics.
- **Build toward what the deck is for:** a decision, consensus, a celebration, resolving a disagreement, or opening a discussion.
- **Build for how it will be used.** A live deck gets narration and possibly discussion; a pre-read has to carry the whole narrative itself. An executive audience in a live meeting needs few words and highly visual slides. Detailed, word-heavy slides are sometimes right for subject-matter experts or for a deck read offline. Analytical reports lean on charts and tables.
- **Size a live deck to the talk:** about 1.5 to 2 minutes per slide, with time left for questions if there will be any.

## Design Ideas

**Don't create boring slides.** Plain bullets on a white background won't impress anyone. Consider ideas from this list for each slide.

### Before Starting

- **Pick a bold, content-informed color palette**: The palette should feel designed for THIS topic. If swapping your colors into a completely different presentation would still "work," you haven't made specific enough choices.
- **Dominance over equality**: One color should dominate (60-70% visual weight), with 1-2 supporting tones and one sharp accent. Never give all colors equal weight.
- **Dark/light contrast**: Dark backgrounds for title + conclusion slides, light for content ("sandwich" structure). Or commit to dark throughout for a premium feel.
- **Commit to a visual motif**: Pick ONE distinctive element and repeat it — rounded image frames, icons in colored circles. Carry it across every slide. **Do not use a color bar or accent stripe as your motif** (see Avoid list).

### Color Palettes

Choose colors that match your topic — don't default to generic blue. Use these palettes as inspiration:

| Theme | Primary | Secondary | Accent |
|---|---|---|---|
| **Midnight Executive** | `1E2761` (navy) | `CADCFC` (ice blue) | `FFFFFF` (white) |
| **Forest & Moss** | `2C5F2D` (forest) | `97BC62` (moss) | `F5F5F5` (cream) |
| **Coral Energy** | `F96167` (coral) | `F9E795` (gold) | `2F3C7E` (navy) |
| **Warm Terracotta** | `B85042` (terracotta) | `E7E8D1` (sand) | `A7BEAE` (sage) |
| **Ocean Gradient** | `065A82` (deep blue) | `1C7293` (teal) | `21295C` (midnight) |
| **Charcoal Minimal** | `36454F` (charcoal) | `F2F2F2` (off-white) | `212121` (black) |
| **Teal Trust** | `028090` (teal) | `00A896` (seafoam) | `02C39A` (mint) |
| **Berry & Cream** | `6D2E46` (berry) | `A26769` (dusty rose) | `ECE2D0` (cream) |
| **Sage Calm** | `84B59F` (sage) | `69A297` (eucalyptus) | `50808E` (slate) |
| **Cherry Bold** | `990011` (cherry) | `FCF6F5` (off-white) | `2F3C7E` (navy) |

### For Each Slide

**Every slide needs a visual element** — image, chart, icon, or shape. Text-only slides are forgettable.

**Layout options:**
- Two-column (text left, illustration on right)
- Icon + text rows (icon in colored circle, bold header, description below)
- 2x2 or 2x3 grid (image on one side, grid of content blocks on other)
- Half-bleed image (full left or right side) with content overlay

**Data display:**
- Large stat callouts (big numbers 60-72pt with small labels below)
- Comparison columns (before/after, pros/cons, side-by-side options)
- Timeline or process flow (numbered steps, arrows)

**Visual polish:**
- Icons in small colored circles next to section headers
- Italic accent text for key stats or taglines

## Typography & Spacing

**Font names you write into the .pptx are rendered by the user's PowerPoint, not by this environment.** Visual QA renders via LibreOffice, which substitutes fonts it doesn't have — and for some fonts the substitute has different widths, so QA previews can show text overflow (or fit) that the real deck won't have.

- **Safe fonts** (render true-to-width in QA *and* ship with Office): **Arial, Calibri, Cambria, Times New Roman, Courier New, Bookman Old Style, Century Schoolbook**. Use these for body text and anything where fit matters.
- **Headers with personality at zero QA risk**: pair a safe-list serif header (Cambria, Bookman Old Style, Century Schoolbook) with a safe-list sans body (Calibri or Arial).
- **If the user asks for a font outside the safe list** (e.g. Georgia or Trebuchet MS): use it where requested, size containers with extra slack (~10%), and don't trust QA text-fit on those elements — the preview is approximate. If unspecified, prefer safe-list fonts for body text.
- **QA-unreliable fonts** (substitute has different widths — overflow checks can be wrong): Georgia, Trebuchet MS, Impact, Arial Black, Garamond, Consolas, Palatino Linotype. Calibri Light substitution varies by environment; treat as QA-unreliable. Fine for titles/accents with slack; don't trust QA text-fit on these.
- **Never default to Aptos** — Office's post-2023 default has no metric-compatible substitute here *and* is missing from older Office installs.

| Element | Size |
|---|---|
| Slide title | 36-44pt bold |
| Section header | 20-24pt bold |
| Body text | 14-16pt |
| Captions | 10-12pt muted |

**Spacing:** 0.5" minimum margins; 0.3-0.5" between content blocks; leave breathing room — don't fill every inch.

## Avoid (Common Mistakes)

- **Don't repeat the same layout** — vary columns, cards, and callouts across slides.
- **Don't end a slide title with a period.**
- **Don't let titles drift between slides of the same type** — content slides with the title at the top put it at the same position, font, size, and alignment on every slide; a different slide type (a section divider with the title mid-slide) can place it differently.
- **Don't change how chart labels look from chart to chart** — axis and data labels use the same color, font, and size on every chart in the deck; vary one only where a chart needs it (a second axis, a highlighted series, a label sitting on a dark bar).
- **Don't center body text** — left-align paragraphs and lists; center only titles.
- **Don't skimp on size contrast** — titles need 36pt+ to stand out from 14-16pt body.
- **Don't default to blue** — pick colors that reflect the specific topic.
- **Don't mix spacing randomly** — choose 0.3" or 0.5" gaps and use consistently.
- **Don't style one slide and leave the rest plain** — commit fully or keep it simple throughout.
- **Don't create text-only slides** — add images, icons, charts, or visual elements; avoid plain title + bullets.
- **Don't forget text box padding** — when aligning lines or shapes with text edges, set `margin: 0` on the text box or offset the shape to account for padding.
- **Don't use low-contrast elements** — icons AND text need strong contrast against the background; avoid light text on light backgrounds or dark text on dark backgrounds.
- **NEVER use accent lines under titles** — hallmark of AI-generated slides; use whitespace or background color instead.
- **NEVER add decorative color bars or accent stripes** — header/footer bars spanning the slide width, vertical sidebar stripes down one edge, thin accent stripes along a card/content block, and "single-side borders" on rectangles. Use a subtle background tint, drop shadow, or icon instead.
- **Don't default to cream/beige backgrounds** — use white (`FFFFFF`) or the user's brand palette; avoid warm-neutral defaults (`F5F5DC`, `FAF0E6`, `FAEBD7`, `FFF8E1`).
- **Don't ship text that overflows its shape** — reduce font size, split across slides, or enlarge the container. **Don't shrink below the sizes in the Typography table** (body text 14pt, captions 10pt) in a deck you create — once at that floor, cut words, enlarge the container, or split the slide instead; when editing an existing deck or template, match its sizes.

## QA (Required)

Your first render usually has a few real issues — overlaps, overflow, misalignment. Find and fix those, re-render only the slides you changed, and stop.

### Content QA (Required)

```bash
python scripts/slide_text.py output.pptx
```

Check for missing content, typos, wrong order. When using templates, check for leftover placeholder text:

```bash
python scripts/slide_text.py output.pptx | grep -iE "\bx{3,}\b|lorem|ipsum|\bTODO|\[insert|this.*(page|slide).*layout"
```

If grep returns results, fix them before declaring success.

### File QA (Required)

```bash
python scripts/office/validate.py output.pptx                      # built from scratch
python scripts/office/validate.py output.pptx --original src.pptx  # built from a template
```

- **If the deck came from a template, always pass `--original`.** It baselines schema and slide checks against the template, suppressing pre-existing XSD errors while still catching new regressions; structural checks (relationships, content types, charts) ignore `--original` and report template-inherited problems either way.
- `pptxgenjs` can emit chart XML PowerPoint refuses to open even when `python-pptx`, LibreOffice, and XSD accept it; `validate.py` names the fix — fix it in your generator and rebuild.
- **A pass is not proof of a valid file:** `validate.py` does not catch everything PowerPoint repairs (a chart element repeated past its limit passes); when deleting an animated shape from a template slide, delete the slide's `<p:timing>` element too (its animations go with it), or PowerPoint offers to repair the deck.

### Visual QA (Required)

Convert presentations to individual slide images and inspect every one freshly (a subagent works well for this if available):

```bash
python scripts/office/soffice.py --headless --convert-to pdf output.pptx
rm -f slide-*.jpg
pdftoppm -jpeg -r 150 output.pdf slide
ls -1 "$PWD"/slide-*.jpg
```

Pass the printed absolute paths directly to the view tool. `rm` clears stale images; `pdftoppm` zero-pads (`slide-1.jpg` <10 pages, `slide-01.jpg` 10-99, `slide-001.jpg` 100+). **After fixes, rerun all four commands** — regenerate the PDF before `pdftoppm`.

User-visible defects to look for:
- **Text overflow or cut off at a box or slide boundary — check this first** (for QA-unreliable fonts, trust the ~10% slack rather than apparent preview fit).
- Overlapping elements (text through shapes, lines through words, stacked elements).
- Source citations or footers colliding with content above.
- Elements too close (< 0.3" gaps) or cards/sections nearly touching; uneven gaps; insufficient margin from slide edges (< 0.5").
- Columns or similar elements not aligned consistently; text boxes too narrow causing excessive wrapping.
- Low-contrast text or icons (dark icons on dark backgrounds without a contrasting circle).
- Template decoration mispositioned after text replacement (e.g., title underline positioned for one line when title wrapped to two).
- Titles at different heights, or inconsistent chart label styling across slides of the same type.
- Word or number broken across two lines (mid-word split, or `"26"` / `"M"` split).
- Leftover placeholder content.
