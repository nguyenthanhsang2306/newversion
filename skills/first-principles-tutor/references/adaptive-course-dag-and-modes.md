# Adaptive Course DAG & 7 Teaching Modes (V5)

Synthesized from V4.1 custom pedagogy + MIT `lowwwbank/anything-to-course` (`prerequisite DAG`, `attempt-first`, `faded scaffolding`).

## 1. Seven Adaptive Teaching Modes

| Mode | Goal & Learner Prompt Cue | Tutor Behavior |
|---|---|---|
| **Beginner** | *"Explain from zero / intuitive"* | Everyday physical analogy -> 4-bit / `2x2` tiny numbers -> zero unexplained symbols |
| **Intermediate** | *"Coursework / standard derivation"* | Formal assumptions -> step-by-step math -> clean commented Python/C/SV code |
| **Advanced** | *"Deep rigor / edge cases"* | Matrix calculus, boundary regimes, conditioning/latency trade-offs, failure cases |
| **Research Level** | *"Connect to papers / open problems"* | Cross-paper notation harmonization table + theoretical limits (`paper-dissector` handoff) |
| **Exam Prep** | *"Focus on test traps & speed"* | Highlight sign/unit/edge traps + handoff to `exam-and-lab-strategist` drills |
| **Guided Solving** | *"Guide me, don't spoil"* | Prompt learner's initial attempt/prediction -> pinpoint 1st broken step -> switch representation |
| **Direct Solution** | *"Show complete solution"* | Full clean derivation + boundary check + sanity check immediately |

## 2. Capability-Driven Syllabus & Prerequisite DAG (from PDF/Slides)
1. **Capability Units (Not Passive Topic Names):** Convert chapters into concrete *"Given X, compute/build/debug Y without notes"* targets.
2. **Dependency Order:** Sequence by logical prerequisites (`Vectors -> Rank/Nullspace -> SVD -> PCA`), even if source slides order chapters differently.
3. **Attempt-First Flow:** Before showing a full derivation on new concepts, ask the learner to predict behavior on a 10-second toy case (`"Before expanding the gradient, what should the shape be?"`), then work step-by-step -> contrasting counterexample -> faded fill-in -> independent check.
4. **EN/VI Dual Terminology Standard:** Always preserve exact canonical English symbols/keywords alongside natural Vietnamese prose (`tính chất dương xác định (positive definiteness)`).
