# Source Verification Rubric, Venue Rankings & SOTA Briefing Template

Reference framework for verifying citations, comparing closest competitors fairly, and evaluating SOTA directions without overclaiming.

## 1. Academic Venue Reference Structure (AI + Hardware/FPGA/Systems)

When comparing publication venues by subfield, populate all 7 columns with explicit years and links, and never promise acceptance outcomes (`A*`/`Q1` depends on executed empirical/theoretical proof, not topic alone):

| Acronym & Full Name | Subfield | Type (Conf / Journal) | Ranking (CORE / Scimago Q / h5-index) | Submission Cycle | Acceptance Rate (Year) | Source |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| *AI / ML / CV / NLP:* `NeurIPS, ICML, ICLR, CVPR, ICCV, ECCV, ACL, EMNLP, AAAI, IJCAI, JMLR, TPAMI, IJCV, TACL` | ... | ... | ... | ... | ... | `[url]` |
| *Hardware / FPGA / AI Systems:* `DAC, ICCAD, FPGA, FCCM, ISCA, MICRO, ASPLOS, MLSys, IEEE TCAD, JSSC` | ... | ... | ... | ... | ... | `[url]` |

**Key Domain Note:** In AI/ML, top peer-reviewed conferences (`NeurIPS`, `ICML`, `ICLR`, `CVPR`, `ACL`) carry prestige equal to or exceeding journals because ~3–4 month OpenReview cycles match research velocity, whereas journals often take 9–18 months.

---

## 2. High-ROI SOTA Watchlist (AI-on-FPGA & Commercial DL)

Filter career/research deep dives along four high-leverage vectors:
1. **LLM/VLM Post-Training & Distillation:** `LoRA/QLoRA`, `DPO`, `RLVR/GRPO`, and distillation from frontier teachers into compact `0.5B–7B` deployable models.
2. **Inference Optimization & Systems:** Quantization (`FP8`, `INT4`, AWQ/GPTQ), KV-cache compression, Speculative Decoding, `vLLM` / `TensorRT-LLM` / Triton kernels.
3. **AI-on-FPGA & Custom Accelerators:** Dataflow Systolic Arrays, BRAM tiling & double buffering, QAT fixed-point `INT8/INT4` neural blocks, ultra-low-latency streaming inference.
4. **Physical AI & Continuous Generative Control:** Flow Matching / Diffusion Policies paired with VLMs and Sim-to-Real RL controllers.

---

## 3. SOTA & Closest-Competitor Briefing Template

```markdown
# SOTA Radar: <Topic> (Updated <Month/Year>)

## 1. Formulation Disambiguation & Executive Summary
- Separate adjacent problem setups explicitly (e.g., RL-as-replay-selector in Continual Learning vs. Continual RL).
- State what leads, why prior work stalls, and never claim absolute novelty solely from search absence.

## 2. Closest Competitors & Fair-Comparison Table
*(Record exact experimental controls; never compare across mismatched splits, backbones, or budgets)*
| Method (Year + Link) | Dataset & Class/Task Order | Backbone | Memory / Replay Budget | Compute / Time Cost | Metric (`mean ± std`) |
| :--- | :--- | :--- | :--- | :--- | :--- |

## 3. Gap Audit & Falsifiable Hypothesis Handoff
- **Verified gaps / confounders:** Where prior papers differ in backbone, memory, or compute.
- **Testable hypothesis & falsification criterion:** Exact baseline controls (`Random` + `Heuristic`), pre-registered gain threshold, and what invalidates the thesis (never promise A*/Q1 tier).

## 4. Search Coverage & Evidence Limitations
- **Directly opened primary sources (Tier 1–3):** <verified URLs read directly>
- **Not opened / snippet-only / unverified:** <explicitly mark anything not opened or unrun>
```
