# Cisco Packet Tracer Labs & Standardized English Exam Playbooks

Dedicated tactical guides for simulation-grounded networking labs (`Cisco Packet Tracer`) and evidence-anchored English reading/listening tests (`IELTS` / Academic English).

---

## 1. Cisco Packet Tracer & CLI Networking Labs

### A. Ground-Truth Anchoring (Zero Device or Log Fabrication)
- **Use Only Current-Lab Labels:** Read device names (`PC-A`, `PC-B`, `S1`, `R1`), port IDs (`Fa0/1`, `G0/0/1`), VLANs, and IP/MAC tables directly from the active `.pkt` prompt, topology diagram, or addressing table. Never recycle names (`Switch0`) from unrelated labs.
- **Simulation-Dependent Hold:** If an answer depends on live simulation state not shown in the prompt—such as `PDU Information -> OSI Model / Outbound PDU Details` (Source/Dest MAC & IP), `show mac address-table`, or `arp -a`—**stop and state which exact screenshot or CLI table is required** rather than guessing which switch/port forwards the frame.
- **No Fabricated Ping / Traceroute Logs:** Explain how to read RTT/hop fields or timeouts (`*`) without inventing fake terminal output lines.

### B. `"Chỉ mình làm"` Step-by-Step Format (`5 Required Elements`)
When the user asks how to execute a Packet Tracer task step by step:
1. **Target Device Label:** Exact device name from the topology (e.g., `PC-A`).
2. **Exact Navigation Path:** `Desktop -> Command Prompt` (or `CLI` / `Simulation` tab -> `Edit Filters`).
3. **Exact Command / Action:** e.g., `tracert 10.1.2.10` or `show mac address-table`.
4. **How to Read Expected Sign:** e.g., each numbered hop lists the next Layer-3 gateway IP up to `10.1.2.10` (`Trace complete`); on `tracert`, `*` or `Request timed out` identifies where routing/ACL fails.
5. **Fallback If Screen Differs:** e.g., if `Desktop` shows `Command Prompt` disabled or packet fails at hop 1, check `IP Configuration` default gateway, link lights (red triangle vs green), or `Simulation` panel filters.

### C. `"Chỉ đáp án"` Mode
Return strictly the verified final value or label (e.g., `S1`) matching the current lab evidence—no recap of how you navigated there.

---

## 2. Standardized English Reading & Listening (`IELTS` / Academic English)

### A. Reading (`TRUE/FALSE/NOT GIVEN`, `YES/NO/NOT GIVEN`, Matching, Gap-Fill)
1. **Cite Paragraph & Proving Sentence:** Always identify the exact paragraph letter (e.g., **Paragraph A only**—never lump adjacent paragraphs unless evidence spans both). When requested or explaining an answer, quote the proving English sentence and translate/explain it accurately in the user's language.
2. **Three-Way Verdict Separation:**
   - **`TRUE` / `YES`:** The passage states the same meaning using verified synonyms or entailment.
   - **`FALSE` / `NO`:** The passage explicitly states the **opposite** fact/claim (e.g., contradicting dates, reversed direction, mutually exclusive entity).
   - **`NOT GIVEN`:** The specific claim or comparison is missing or cannot be inferred without outside knowledge.
3. **High-Frequency Trap Checklist:**
   - *Date-Type Trap:* Distinguish **publication/announcement date** (e.g., *"results published in 2018"*) from **event/discovery date** (e.g., *"discovered/built in 2015"*).
   - *Quantifiers & Modality:* Check `all / most / only / always` vs. `some / occasionally / may`.
   - *Scope Shifts:* Verify subject, object, and cause-effect direction (`X caused Y` vs `Y caused X`).

### B. Listening & Incomplete Test Inputs (Anti-Stitching Rule)
- **Never Stitch Unverified External Keys:** If the user uploads partial snippets, cropped questions, or ambiguous Cambridge/IELTS prompts without full context, **do not** guess missing questions or pull unverified answers from memory.
- **Exact Gap Identification Protocol:** List precisely which question numbers lack full stems/choices, and tell the user exactly how to identify or supply the missing test cleanly:
  1. Exact **test page header / section title** (e.g., *Part 2 / Question 11–16*).
  2. Matching **audio file segment / timestamp** (`mm:ss`).
  3. **Transcript snippet** or full-resolution question screenshot showing word-limit instructions (*"ONE WORD AND/OR A NUMBER"*).
