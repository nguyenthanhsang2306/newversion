# Bilingual Report Structures & Document QA (V5)

Reference patterns for Vietnamese and English lab reports, course projects, capstones, theses (`Đồ án`, `Khóa luận`, `Báo cáo thực hành`), system specs, and post-export verification.

## 1. Document Type Templates

### A. Lab / Practical / Experiment Report (`Báo cáo thí nghiệm / thực hành`)
1. **Cover Page & Metadata:** Course code, lab title, submitter(s)/ID(s) from current prompt/repo only, instructor, date.
2. **Objectives & Apparatus:** Target learning goals + exact hardware/software versions (`MCU revision`, `simulator version`, `library versions`).
3. **Theory & Setup / Schematic:** Concise equations with defined symbols, pin mapping table, wiring/configuration parameters matching config files verbatim.
4. **Procedure & Observations:** Exact commands/steps executed (`Normal DUT` separated from intentional `SELFTEST` fault-injection runs).
5. **Measured vs. Simulated Results & Error Analysis:** Separate columns/tables explicitly tagged `[Real-Measured]` vs `[Simulated]` vs `[Untested]`; propagate units cleanly, compute relative error $\frac{|\text{Measured} - \text{Expected}|}{|\text{Expected}|} \times 100\%$ **strictly for valid nonzero references**, and use physical-unit absolute error $|\text{Measured} - \text{Expected}|$ or justified full-scale normalization whenever expected values are zero or near zero.
6. **Conclusion & Answers to Lab Questions:** Address all rubric questions concisely without extrapolating unrun cases.

### B. Capstone / Thesis / Research Report (`Đồ án / Khóa luận tốt nghiệp / Báo cáo NCKH`)
1. **Front Matter:** Cover, Approval/Declaration (per school template), Abstract (`Tóm tắt` EN/VI), Acknowledgements, Auto TOC (`Mục lục`), List of Figures (`Danh mục hình vẽ`), List of Tables (`Danh mục bảng biểu`), List of Abbreviations (`Danh mục từ viết tắt` — sorted alphabetically, every acronym defined at first text use).
2. **Chapters (`Chương 1..N`):**
   - Ch 1: Problem statement, objectives, scope, constraints, report structure.
   - Ch 2: Theoretical background & literature/technology comparison table (cited cleanly; never cite unverified DOIs).
   - Ch 3: System architecture, requirements specification (functional/non-functional), hardware schematic / algorithm design, equations & block diagrams.
   - Ch 4: Implementation (firmware/software/HDL modules referencing exact workspace file paths), test methodology.
   - Ch 5: Experimental results, ablation/benchmark tables (`mean ± std` or trial logs), limitations.
   - Ch 6: Conclusion, limitations, future work.
3. **Back Matter:** References (IEEE numbered or APA matching school template) + Appendices (`Phụ lục`: key source code listings, pinout tables, calibration sheets).

### C. Engineering Design, Firmware, SRS & Defense Prep
- **System / Firmware / Hardware Specs:** Requirements traceability IDs (`REQ-01`), state-machine tables, interrupt/DMA/clock tables, memory/Flash/RAM budget, failure-mode table.
- **Thesis / Project Defense Companion (`pptx` handoff):** Map each thesis chapter -> 2–3 visual slides (`<= 35` words/slide), script **Speaker Notes** highlighting exact verified metrics & methodology choices, and list **8–10 Predicted Committee Q&A** items covering ablations, bottlenecks, cost/power/latency trade-offs, and honest limitations.

---

## 2. Format QA & Vietnamese Typography Checklist

Verify cleanly across `.docx`, `.pdf`, Markdown, and CSV/HTML exports:
- **Vietnamese Unicode & Fonts:** Confirm NFC UTF-8 encoding and fonts supporting full Latin Extended Additional (`Times New Roman`, `DejaVu Serif/Sans`, `Calibri`, `Noto Sans`); verify zero `□` / tofu boxes or broken diacritics (`ă, â, ê, ô, ơ, ư, đ`).
- **Margins & Page Bounds:** Standard thesis margins (e.g., `Top/Bottom 2.0–2.5 cm`, `Left 3.0–3.5 cm` for binding, `Right 2.0 cm` unless template overrides); confirm wide tables/code blocks wrap or use landscape section rather than clipping past page width.
- **Numbered Captions & Cross-Refs:** Every figure has caption below (`Hình X.Y` / `Figure X.Y`); every table has caption above (`Bảng X.Y` / `Table X.Y`); zero broken `Error! Reference source not found.` or `??` fields.
- **Headers / Footers / Pagination:** Front matter Roman (`i, ii, iii`), main body Arabic (`1, 2, 3`), suppress cover page number.
- **Math Equations & Diagrams:** Numbered display equations align cleanly; block/flowchart node text does not overflow boxes.
- **Honest Visual Gate Disclosure:** If `soffice`/`pdftoppm` are unavailable on Windows for PNG page inspection, verify XML/PDF text via `python-docx` / `pymupdf` (`fitz`) and explicitly state visual layout rendering was not inspected.
