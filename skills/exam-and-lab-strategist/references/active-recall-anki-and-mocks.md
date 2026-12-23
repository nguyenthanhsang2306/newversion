# Active Recall, Spaced Repetition, Mock Exams & Mistake Diagnosis

Standards for Phase 7 retrieval practice, interleaving, exam simulation, grading rubrics, and flashcard export.

## 1. Active Recall & Interleaved Problem Design
- **Single-Concept Flashcards (`Anki TSV UTF-8`):** Keep each card atomic (`1 concept / trap -> 1 crisp answer + condition`), formatted tab-separated (`Front\tBack\tTags`), never paragraphs pasted from notes:
  `Always verify units & applicability bounds on Back (e.g. "BCLK formula for 24-bit in 32-bit I2S stereo slot -> fs * 2 * 32 Hz")`
- **Interleaved Practice Sets:** Mix closely confusable problem archetypes in one drill (`blocked vs interleaved`—e.g. mixing SVD rank check, Cholesky SPD check, and Schur complement rather than 5 identical template repeats) so the learner practices **selecting** the right method, not just plugging numbers.

## 2. Timed Mock Exam & Rubric Architecture
Structure every practice test or question bank into three clearly separated blocks:
1. **Exam Paper Only (`Part A: Foundations 35% | Part B: System/Design 45% | Part C: Hard Differentiation 20%`):** Exact point weights, time budget (`min`), allowed formula sheets, zero hints leaked inline.
2. **Detailed Marking Rubric (`Thang điểm chi tiết`):** Step-level point breakdown (`+0.5` correct assumption/domain, `+1.0` core derivation, `-0.5` missing unit/edge case) ensuring objective self-grading.
3. **Worked Solutions (`Placed cleanly below/separate section`):** Verified step-by-step derivations + unit/sanity cross-checks (`math-engineering-verification` pattern).

## 3. Mistake-Log Diagnosis & Spaced Study Plan
Classify every learner mistake strictly (only when observed in solved work):
- **`[Sign/Unit/Bit-Index]`:** `Mbps vs MB/s`, `0-based vs 1-based bit`, negative sign drop.
- **`[Boundary/Edge]`:** Missed `default` FSM state, `N=0` / non-PSD matrix, I2S slot vs payload width.
- **`[Concept/Selection]`:** Applied wrong test/theorem when assumption violated.
- **`[Reading-Scope]`:** Conflated `NOT GIVEN` with `FALSE`, misread *"publication year vs discovery year"*.

Generate revision schedules anchored to spaced intervals (`Day 1 -> Day 3 -> Day 7 -> Pre-Exam Interleaved Mock`) prioritizing unmastered mistake buckets first.
