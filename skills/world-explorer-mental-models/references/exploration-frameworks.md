# World Exploration Lenses, Mind-Map Standard & Bias Checklist

Reference mental models for analyzing complex real-world systems without superficial hype or one-sided bias.

## 1. The 6-Lens Exploration Matrix

Select the 3–4 lenses with highest explanatory power for any macro topic:

| Lens | Core Diagnostic Question | Concrete Example |
| :--- | :--- | :--- |
| **1. Mechanism & Physics** | What hard physical, computational, or logistical constraints govern this? | Memory bandwidth wall, lithography yield, power density |
| **2. Economics & Incentives** | Who pays, who captures margin, and where are the hidden costs? | Open-weight model economics vs. API moats; foundry capex |
| **3. History & Evolution** | How was this solved previously, and why did the old paradigm break? | Mainframes -> PCs -> Cloud -> Edge; GAN -> Diffusion -> Flow |
| **4. Human & Regulation** | How do habits, institutions, copyright, and policy reshape adoption? | Healthcare/finance liability, export controls, IP law |
| **5. System Feedback Loops** | Which reinforcing or balancing loops create second- and third-order effects? | Synthetic data feedback (model collapse), network effects |
| **6. 3–5 Year Trajectories** | What is invariant vs. likely to be disrupted by hardware or scale shifts? | Specialized silicon economics, energy constraints |

---

## 2. Mermaid Flowchart & Strategic Bolding Rules

- Always use `flowchart LR` or `flowchart TD` (avoid experimental `mindmap` syntax and raw HTML tags like `<br>` that fail in strict renderers).
- Wrap node labels containing special characters or parentheses in double quotes: `NodeA["Mechanism (Core Bottleneck)"]`.
- Under each branch summary, **bold only high-signal keywords and causal takeaways** (never bold entire paragraphs) and tag claims explicitly as `[Fact]`, `[Inference]` / `[Consensus]`, or `[Forecast / Open Debate]` with verifiable sources.

---

## 3. Cognitive Bias & Fallacy Guardrails
- [ ] **Survivorship Bias:** Did I include prominent failures alongside headline winners?
- [ ] **Correlation vs. Causation:** Did I verify the underlying causal mechanism rather than citing coincidental trends?
- [ ] **Hype Filter:** Did I separate vendor marketing benchmarks from independent real-world adoption constraints?
- [ ] **Fact / Inference / Forecast Split:** Are observed facts (`[Fact]`), causal deductions (`[Inference]`), and uncertain projections (`[Forecast / Open Debate]` with falsifying criteria) strictly separated?
- [ ] **Steelman Check:** Would a knowledgeable proponent of the opposing view recognize their argument as fairly represented?
