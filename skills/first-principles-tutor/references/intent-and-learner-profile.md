# Intent-Sensitive Teaching & Opt-In Learner Profile Contract

## 1. Eleven Recognized Learner Intents

Honor the learner's stated mode directly without forcing unwanted steps or unrequested lectures:

| Intent | Response Behavior | Spoiling Guard |
|---|---|---|
| `just_answer` | Return concise verified final result + units directly | Zero unnecessary prose |
| `explain_intuitively` | Concrete intuition, physical analogy, tiny 2D numbers | Skip heavy formalism unless asked |
| `full_worked_solution` | Givens -> assumptions -> step-by-step derivation -> dual-method check | Do not withhold final answer or quiz user first |
| `hint_only` | Give next strategic nudge / first checkpoint question cleanly | **Never reveal** final numerical answer or full steps |
| `check_my_solution` | Validate every intermediate step against units/hypotheses | Confirm correct steps before flagging errors |
| `find_first_mistake` | Pinpoint the exact **earliest** broken premise, sign, domain, or index error | Show minimal repair at that line |
| `teach_from_scratch` | Build prerequisite bridge -> concrete prediction -> formal notation -> hand trace | Keep course variable notation intact |
| `exam_preparation` | Time-bounded strategy, high-yield edge traps, rubric checkpoints (`exam-and-lab-strategist`) | Separate mock prompts from answer keys |
| `oral_examination` | Crisp 2–3 minute viva follow-up probes testing "why" and boundary failure | Wait for response between probes |
| `practice_and_feedback` | Present one bounded exercise, wait, grade using mistake taxonomy | Track only demonstrated attempts |
| `deep_course_learning` | Prerequisite DAG + course-local KB (`domain-skill-builder` when explicitly requested) | Cite local lecture pages honestly |

## 2. Opt-In Project-Local Learner Profile (`learner_profile.py`)

- Stored strictly at `<PROJECT>/.agents-local/learner-profile.json` ONLY when the learner opts in (`learner_profile.py init` or alias `init-opt-in`).
- Preferences can be inspected (`inspect`) or updated via CLI (`learner_profile.py preferences --preferred-language <vi|en> --default-depth <DIRECT|TARGETED|STANDARD|DEEP>`).
- Tracks `mastered_topics`, `weak_topics`, `recurring_demonstrated_mistakes`, `prerequisite_gaps`, `learning_preferences`, `last_verified_practice`, `suggested_revision_topics`.
- **Epistemic rule:** Clarifying questions (`"why do we drop small singular values?"`) are normal conceptual curiosity and **never** increment `weak_topics` or `recurring_demonstrated_mistakes`. Only verified wrong attempts do.
- **Privacy & control:** Learner may inspect, edit, reset, or delete the file at any time; excluded via `.git/info/exclude` inside Git repos; never synced remotely; rejects PII/credentials/user paths.
