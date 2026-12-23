# AI Writing Tells Catalog (26 Patterns — V5)

Distilled from [`blader/humanizer`](https://github.com/blader/humanizer) (MIT) and WikiProject AI Cleanup. Structural patterns (`Group A`) signal AI prose strongly across releases even as lexical buzzwords shift.

## Group A — Staging Instead of Stating (Act on 1 Sighting)
- **§1 `Not X, but Y`:** *"not just/merely X, but Y"*, *"it's not X, it's Y"*, *"This does not mean X. It means Y."* -> State the positive claim directly unless correcting an explicit misconception where both halves carry distinct facts.
- **§2 Dramatic 1-Line Closers & Fragments:** Standalone punchlines (*"That is the real win."*, *"Let that sink in."*), restating *"Overall/Ultimately"* closers -> Delete unless adding a concrete consequence.
- **§3 Deep-Sounding Aphorisms:** *"the real question is"*, *"at its core"*, *"what really matters"*, *"the architecture/currency of"* -> Name the specific mechanism.
- **§4 Staged Run-Ups:** *"Let's dive in"*, *"Here's what you need to know"*, *"Look,"*, vague *"the part worth sharing"* -> Cut windup completely.
- **§5 Arguing With No One:** *"To be clear"*, *"I'm not saying"*, *"Some might say... but"* -> Keep only real domain trade-offs.

## Group B — Rhythm & Punctuation
- **§6 Forced Triads:** Unnecessary rule-of-three lists/examples -> Match true cardinality.
- **§7 Repeated Openings:** Consecutive identical sentence starters -> Vary cleanly.
- **§8 Dashes as Universal Connector (`weak alone`):** Em/en-dashes (`—`, ` -- `) chaining loose thoughts -> Periods, commas, colons. *Never edit CLI flags, paths, math minus, or code.*
- **§9 Stacked Qualifiers / §10 Hyphen Overuse / §11 Hidden-Actor Passive:** Trim hedging piles while preserving genuine scope/safety caveats; name concrete actors except justified Methods passive.

## Group C — Inflation & Borrowed Authority
- **§12 Overused Buzzwords (clusters):** *delve, tapestry, pivotal, landscape (abstract), showcase, underscore, enhance, intricate, meticulous, vibrant, crucial, testament, bolster, interplay, garner*. Keep literal engineering uses (*robust control, key-value cache, gating network, loss landscape*).
- **§13–§18:** Cut unearned grandiosity (*"enduring legacy"*), vague causal phrases (*"tied to"*) where exact mechanism is known, trailing `-ing` participles (*highlighting, underscoring* without causal evidence), marketing adjectives, unnamed *"experts argue"*, and padded `serves as / boasts` verbs (`use is/are/has`).

## Group D & E & F — Formatting, Chatbot Residue & Audience
- **§19–§21:** Strip decorative `**bold:** Sentence` lists, emoji headings, teaser titles, and curly quotes unless house style requires them. Preserve table keys and section labels.
- **§22–§25:** Strip *"Certainly!"*, *"Great question!"*, knowledge-cutoff excuses, repeated intro sentences echoing headings, and empty *"the document below shows"* filler (keep academic Table/Figure cross-refs!).
- **§26 Wrong Reader Recap:** In PR/ticket replies, lead immediately with decision/action and link details separately.

## High-Survival Final Re-Check & Protected Overrides
Always re-check surviving **§1, §2, §6, §8, §19**. Never alter `$...$` math, `\cite{}`/DOIs, numbers, code blocks, or `[Simulated]`/`[Real-Measured]` tags.
