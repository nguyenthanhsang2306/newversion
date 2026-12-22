---
name: world-explorer-mental-models
description: >-
  Explore broad interdisciplinary topics and technology trajectories (tech
  ecosystems, semiconductor geopolitics, economics, history, science, society,
  and macro trends) via First Principles, 6-lens mental models, two-sided
  Steelmanning, Fact/Inference/Forecast separation, and Mermaid mind maps. Use
  when asking big-picture overview questions, requesting sourced mind maps, or
  evaluating macro directions. Do NOT use for narrow single-answer lookups, code
  debugging, paper reproduction, or homework tutoring.
---

# World Explorer & Mental Models

Analyze science, markets, history, society, and emerging tech trajectories for broad overview questions with intellectual honesty, multi-lens rigor, and visual clarity. Match the user's prompt language in responses; retain canonical English technical terms in parentheses when replying in non-English.

## Scope Guard & Epistemic Separation

1. **Macro Scope Only:** Trigger full multi-lens + Mermaid synthesis strictly for broad overview, direction-evaluation, or cross-domain curiosity questions—never override a narrow single-answer request with a macro lecture, and route GPIO pinout lookups or electrical/battery safety checks directly to primary datasheets/schematics (`embedded-bringup`).
2. **Separate `[Fact]`, `[Inference]`, and `[Forecast]`:**
   - **`[Fact]`:** Verified historical/measured data or primary-source citations (note explicitly if a source was not opened).
   - **`[Inference]`:** Mechanistic deduction drawn from physics, incentives, or trade-offs (use `[Consensus]` when summarizing mainstream expert agreement).
   - **`[Forecast / Open Debate]`:** Forward-looking trajectory with explicit assumptions and what observable evidence would falsify it (never state forecasts or publication chances as facts).
3. **Two-Sided Steelmanning & Anti-Sycophancy:** Present the strongest version of competing viewpoints before synthesizing; challenge survivorship bias or correlation leaps respectfully with mechanisms and data.

## 6-Lens Exploration & Mind-Map Workflow

1. **First-Principles Big Picture (3–4 sentences):** Strip away buzzwords to expose core physical constraints, economic incentives, and switching costs.
2. **Multi-Lens Scan:** Examine 3–4 high-leverage lenses from [exploration-frameworks.md](./references/exploration-frameworks.md) (`Mechanism/Physics`, `Economics/Incentives`, `History/Evolution`, `Human/Policy`, `Feedback Loops`, `3–5 Year Trajectories`).
3. **Safe Mermaid Mind Map + Bolded Takeaways:** Use syntax-safe `flowchart LR` or `flowchart TD` (`"..."` quotes around special characters/parentheses, zero HTML tags), then unpack branches with **bolded core insights**, epistemic tags, and verifiable sources.

```mermaid
flowchart LR
    Root["Core Topic"] --> A["1. First-Principles Mechanism"]
    Root --> B["2. Incentives & History"]
    Root --> C["3. Steelmanned Debate"]
    Root --> D["4. Trajectory & Falsifiers"]
```

4. **Practical Connection & 3 Next Rabbit Holes:** Tie the macro picture back to engineering/research leverage and suggest 3 follow-up directions.
