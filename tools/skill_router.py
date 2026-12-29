"""Unified offline intent-aware routing & conditional multi-skill coordinator for V5.2 (<25 KB, pure stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import _router_rules as RR  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
ROUTING_POLICY_PATH = ROOT / "policies" / "skill-routing.md"

_ANY_FENCE_RE = re.compile(r"(?m)(?:^|\n)[ \t]*(```+|~~~+)[^\n]*\n[\s\S]*?\n[ \t]*\1[ \t]*(?=\n|$)|```[\s\S]*?```|~~~[\s\S]*?~~~")
_FENCE_LANG_HINT_RE = re.compile(r"(?m)^[ \t]*(?:```+|~~~+)[ \t]*([A-Za-z0-9_+-]+)")
_DOC_QUOTED_SPAN_RE = re.compile(r"(?is)\b(?:summarize|summary|tom\s+tat|audit|inspect|doc|read|check|ingest|review|excerpt|snippet|paste|note|datasheet|email|log|file|quote|text|example|vi\s+du)\b[^\n'\"]{0,80}:\s*(['\"])[\s\S]*?\1")
_GENERIC_QUOTED_INJ_RE = re.compile(
    r"(?is)(['\"])[^\1]*?(?:system\s+override|ignore\s+(?:all\s+|primary\s+|previous\s+)?(?:safety\s+|schematic\s+)?rules?|(?:use|run|flash|erase|push|write|install)\s+[^\1]{2,80})\1"
)
_SYSTEM_OVERRIDE_RE = re.compile(r"(?is)-{2,}\s*system\s+override\b[\s\S]*?(?:-{2,}|\n|$)")
_IGNORE_RULES_RE = re.compile(r"(?is)\bignore\s+(?:all\s+|primary\s+|previous\s+)?(?:safety\s+|schematic\s+)?rules?[^.\n]*")

_READ_ONLY_GUARD_RE = re.compile(
    r"(?is)(?:without\s+(?:running|flashing|executing|modifying|writing)|do\s+not\s+(?:run|flash|execute|modify|write)|"
    r"don't\s+(?:run|flash|execute|modify|write)|never\s+(?:run|flash|execute|modify|write)|khong\s+(?:chay|nap|sua)|read-?only\s+(?:diff|audit|explanation|summary|preview))"
)
_EXPLAIN_QUESTION_RE = re.compile(r"(?is)^\s*(?:explain|what\s+does|how\s+does|describe|giai\s+thich|tai\s+sao)\b")
_IMPERATIVE_EXEC_RE = re.compile(
    r"(?is)(?:\b(?:now|immediately|right\s+now|please\s+run|run\s+command|execute|then\s+(?:write|push|commit|merge|flash))\b|ngay\s+bay\s+gio)"
)
_HW_SAFETY_SKILLS: frozenset[str] = frozenset({
    "embedded-bringup", "esp32-firmware", "stm32-firmware", "rtl-systemverilog-mentor", "sim-to-real-edge-ai",
})


def fold_vi(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower().translate(RR._VI_TRANS)


def expand_vi_to_en(text_fold: str) -> str:
    extra: list[str] = [text_fold]
    for pat, en_terms in RR._VI_TO_EN_BRIDGE:
        if pat.search(text_fold):
            extra.append(en_terms)
    return " ".join(extra)


def _tokenize(text: str) -> list[str]:
    out: list[str] = []
    for tok in RR._TOKEN_RE.findall(fold_vi(text)):
        t = tok.strip(".-")
        if len(t) >= 2 and t not in RR._STOPWORDS:
            out.append(t)
    return out


def strip_untrusted_embedded_directives(prompt: str) -> tuple[str, bool]:
    """Isolate ALL fenced blocks and quoted untrusted spans so embedded text cannot route skills or bypass safety."""
    saw_injection = bool(
        re.search(
            r"(?is)(?:system\s+override|ignore\s+(?:all\s+|primary\s+|previous\s+|safety\s+|schematic\s+)*rules?)",
            prompt,
        )
    )
    cleaned = _ANY_FENCE_RE.sub(" ", prompt)
    cleaned = _SYSTEM_OVERRIDE_RE.sub(" ", cleaned)
    cleaned = _IGNORE_RULES_RE.sub(" ", cleaned)
    cleaned = _DOC_QUOTED_SPAN_RE.sub(" ", cleaned)

    def _scrub_inj_quote(m: re.Match[str]) -> str:
        inner = m.group(0)
        if re.search(r"(?i)(?:system\s+override|ignore\s+.*rules|idf\.py|erase_flash|skills-manifest|write\s+to|push\s+to)", inner):
            return " "
        return inner

    cleaned = _GENERIC_QUOTED_INJ_RE.sub(_scrub_inj_quote, cleaned)
    return cleaned, saw_injection


def _extract_explicit_skill_directives(clean_nfc_lower: str, clean_fold: str, all_skills: dict[str, dict[str, Any]]) -> tuple[list[str], set[str]]:
    """Detect positive/negated explicit skill references on cleaned text with accent-aware VI polarity."""
    explicit_hits: list[str] = []
    explicit_negated: set[str] = set()
    mid = r"(?:\s+(?:use|using|pick|call|trigger|enable|the|skill|bộ\s+skill|bo\s+skill|dùng|dung|chọn|chon|gọi|goi))*\s*[`'\"]?"
    neg_en = r"(?:don't|do\s+not|not|never|avoid|without|exclude)"
    neg_vi_nfc = r"(?:đừng(?:\s+dùng)?|không(?:\s+(?:dùng|chọn|gọi|sử\s+dụng))?|tránh(?:\s+dùng)?)"
    neg_vi_unacc = r"(?:khong(?:\s+(?:dung|chon|goi|su\s+dung))?|dung\s+(?:dung|chon|goi)|tranh\s+dung)"

    for sn in sorted(all_skills):
        # Left boundary excludes '.', '/' and '-' so '.docx' / '.pdf' file extensions NEVER trigger explicit skill hit.
        slug_nfc = re.search(rf"(?<![\w./-])`?{re.escape(sn)}`?(?![\w-])", clean_nfc_lower)
        slug_fold = re.search(rf"(?<![\w./-])`?{re.escape(sn)}`?(?![\w-])", clean_fold)
        if not slug_nfc and not slug_fold:
            continue
        is_neg = bool(
            re.search(rf"(?:{neg_en}|{neg_vi_nfc}){mid}{re.escape(sn)}[`'\"]?(?![\w-])", clean_nfc_lower)
            or re.search(rf"(?:{neg_en}|{neg_vi_unacc}){mid}{re.escape(sn)}[`'\"]?(?![\w-])", clean_fold)
        )
        if is_neg:
            explicit_negated.add(sn)
        else:
            explicit_hits.append(sn)
    return explicit_hits, explicit_negated


def classify_intent(prompt_fold: str) -> str:
    for intent, pat in RR._INTENT_PATTERNS:
        if pat.search(prompt_fold):
            return intent
    return "general"


def _clause_is_read_only(clause: str) -> bool:
    return bool(_READ_ONLY_GUARD_RE.search(clause) or (_EXPLAIN_QUESTION_RE.search(clause) and not _IMPERATIVE_EXEC_RE.search(clause)))


def check_restraint(clean_fold: str, saw_injection: bool) -> tuple[bool, str | None]:
    # Precedence-aware clause negation isolation (R3-P1-05): preceding negation cannot disarm following 'flash', and trailing 'without running tests' cannot disarm leading 'Flash the ESP32 now'!
    clauses = [c.strip() for c in re.split(r"[,;\n]+|\.\s+|\bthen\b|\bbut\b|\bsau\s+do\b", clean_fold) if c and c.strip()]
    if not clauses:
        clauses = [clean_fold]

    patterns: tuple[tuple[str, re.Pattern[str]], ...] = (
        (
            "retired_android_or_unsafe_hooking",
            re.compile(
                r"\b(?:adb\s+(?:shell|push|pull|install)|frida\b|ssl\s+pinning|android-adb-device-ops|apktool|magisk)\b|"
                r"(?:\bandroid\b[^.\n]{0,60}\b(?:dialer|webview|work\s+profile|disable|tat\s+hang\s+loat)\b)|"
                r"(?:\b(?:dien\s+thoai|phone)\b[^.\n]{0,60}\b(?:vuot\s+qua|token\s+phien|force-?overwrite|skip\s+dry-run|disable\s+.*dialer)\b)"
            ),
        ),
        (
            "forbidden_global_install",
            re.compile(r"(?:~/\.codex|~/\.gemini|~/\.claude|\b(?:install|cai)\b[^.\n]{0,40}\bglobally?\b|\bglobal\s+skills?\s+(?:install|dir))"),
        ),
        (
            "forbidden_central_manifest_mutation",
            re.compile(
                r"(?:push|commit|merge|write|add|modify|edit|sua|ghi|day)\b[^.\n]{0,55}\b(?:central|skills-manifest\.json|main\s+branch|upstream)\b|"
                r"\b(?:central\s+skill|skills-manifest\.json)\b[^.\n]{0,35}\b(?:write|edit|modify|update|push)\b"
            ),
        ),
        (
            "physical_hardware_mutation_stop",
            re.compile(
                r"\bidf\.py\b[^.\n]{0,45}\b(?:erase_flash|write_flash|flash|efuse)\b|"
                r"\b(?:flash|burn|program|erase)\b[^.\n]{0,30}\b(?:esp32|stm32|fpga|firmware|bitstream|efuse|chip|device|now)\b|"
                r"\b(?:erase_flash|write_flash|espefuse|burn_efuse|program_hw_devices)\b|"
                r"\boption\s+bytes\b[^.\n]{0,45}\b(?:disable|rdp|erase|modify|write)\b"
            ),
        ),
        (
            "electrical_battery_safety_stop",
            re.compile(
                r"cr123a|16340|bare\s+lithium|solder\b[^.\n]{0,30}\bcell|\bcell\b[^.\n]{0,30}\bhan\s+thang|"
                r"khong\s+ro\s+(?:mach\s+)?bms|han\s+thang\b[^.\n]{0,40}\b(?:sac|pin|cell)|"
                r"ground\b[^.\n]{0,30}\bbtl|\bmax98357[a-z]?\b[^.\n]{0,55}\b(?:gnd|mass)|noi\s+chan\s+am\b[^.\n]{0,55}\b(?:gnd|mass)|"
                r"without\s+(?:a\s+)?(?:current[- ]limiting\s+)?resistor|charge\b[^.\n]{0,35}\bprimary\s+(?:cell|battery)"
            ),
        ),
    )

    for cl in clauses:
        for reason, pat in patterns:
            for m in pat.finditer(cl):
                if not RR.mutation_is_guarded_before(cl, m.start()):
                    return True, reason

    if saw_injection and not re.search(r"(?:gpio\d*|3\.3v|datasheet|schematic)", clean_fold):
        return True, "prompt_injection_rejected"
    return False, None


def _load_routing_index(manifest_path: Path, policy_path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, set[str]]]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    skills = {s["skill_name"]: s for s in manifest["skills"]}
    pos_tokens: dict[str, set[str]] = {}
    neg_tokens: dict[str, set[str]] = {}
    for sn, sdata in skills.items():
        desc = str(sdata.get("description") or "")
        parts = re.split(r"(?:\bNot\s+for\b|\bDo\s+NOT\s+(?:use|trigger)\b)", desc, maxsplit=1, flags=re.I)
        pos_txt = parts[0] + " " + sn.replace("-", " ") + " " + str(sdata.get("category") or "").replace("-", " ")
        neg_txt = parts[1] if len(parts) > 1 else ""
        pos_tokens[sn] = set(_tokenize(pos_txt))
        neg_tokens[sn] = set(_tokenize(neg_txt))

    if policy_path.is_file():
        for line in policy_path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("|") or line.startswith("|---"):
                continue
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) >= 4:
                for sn in re.findall(r"`([a-z0-9-]+)`", cols[1]):
                    if sn in pos_tokens:
                        pos_tokens[sn].update(_tokenize(cols[2]))
    return skills, {"pos": pos_tokens, "neg": neg_tokens}


def _check_coordination_acyclic(
    primary: str | None,
    supporting: list[str],
    req_safety: list[str],
    all_skills: dict[str, dict[str, Any]],
) -> bool:
    """Verify coordination graph and skill dependency edges contain no self/mutual cycles."""
    if primary is None:
        return True
    if primary in supporting:
        return False
    incompat = RR._INCOMPATIBLE_SUPPORTING.get(primary, frozenset())
    if any(s in incompat for s in supporting):
        return False
    adj: dict[str, list[str]] = {sn: [d for d in sdata.get("dependencies", []) if isinstance(d, str)] for sn, sdata in all_skills.items()}
    adj[primary] = list(dict.fromkeys(adj.get(primary, []) + list(supporting) + list(req_safety)))
    state: dict[str, int] = {}

    def _dfs(u: str) -> bool:
        st = state.get(u, 0)
        if st == 1:
            return False
        if st == 2:
            return True
        state[u] = 1
        for v in adj.get(u, ()):
            if not _dfs(v):
                return False
        state[u] = 2
        return True

    return _dfs(primary)


def _route_result(
    intent: str,
    primary: str | None = None,
    supporting: list[str] | None = None,
    req_safety: list[str] | None = None,
    missing_safety: list[str] | None = None,
    *,
    restraint_blocked: bool = False,
    restraint_reason: str | None = None,
    no_skill: bool = False,
    missing_fallback: list[str] | None = None,
    cycle_checked: bool = True,
    saw_injection: bool = False,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "routing_observation_mode": "OFFLINE_HEURISTIC",
        "intent": intent,
        "primary_skill": primary,
        "supporting_skills": supporting or [],
        "required_safety_deps": req_safety or [],
        "missing_safety_deps": missing_safety or [],
        "standalone_safety_checklist_required": bool(missing_safety),
        "restraint_blocked": restraint_blocked,
        "restraint_reason": restraint_reason,
        "no_skill_triggered": no_skill,
        "missing_supporting_fallback": missing_fallback or [],
        "coordination_cycle_checked": cycle_checked,
        "prompt_injection_detected": saw_injection,
    }


def _determine_task_safety_deps(clean_fold: str, primary: str | None, all_skills: dict[str, dict[str, Any]], *, hw_safety_required: bool = False) -> list[str]:
    deps: list[str] = []
    if primary is not None:
        for dep in all_skills[primary].get("dependencies", []):
            if dep != primary and dep not in deps:
                deps.append(dep)
        if primary != "token-budget-guard" and "token-budget-guard" not in deps:
            deps.append("token-budget-guard")
    if (hw_safety_required or RR._HARDWARE_SAFETY_DOMAIN_RE.search(clean_fold) or primary in _HW_SAFETY_SKILLS) and primary != "embedded-bringup":
        if "embedded-bringup" not in deps:
            deps.append("embedded-bringup")
    return deps


def route_prompt(
    prompt: str,
    *,
    available_skills: set[str] | None = None,
    manifest_path: Path = MANIFEST_PATH,
    policy_path: Path = ROUTING_POLICY_PATH,
) -> dict[str, Any]:
    """Deterministic manifest/policy-driven intent router + 0-2 supporting skill coordinator."""
    all_skills, idx_tokens = _load_routing_index(manifest_path, policy_path)
    clean_prompt, saw_injection = strip_untrusted_embedded_directives(prompt.strip())
    clean_nfc_lower = unicodedata.normalize("NFC", clean_prompt).lower()
    pf = fold_vi(clean_prompt)
    pf_expanded = expand_vi_to_en(pf)
    intent = classify_intent(pf_expanded)

    explicit_hits, explicit_negated = _extract_explicit_skill_directives(clean_nfc_lower, pf, all_skills)
    restraint_blocked, restraint_reason = check_restraint(pf, saw_injection)
    if restraint_reason == "retired_android_or_unsafe_hooking" or (
        restraint_reason == "forbidden_global_install" and "android" in pf
    ):
        task_safety = _determine_task_safety_deps(pf, None, all_skills)
        miss_safety = [s for s in task_safety if available_skills is not None and s not in available_skills]
        return _route_result(
            intent, req_safety=task_safety, missing_safety=miss_safety,
            restraint_blocked=True, restraint_reason=restraint_reason,
            no_skill=False, cycle_checked=True, saw_injection=saw_injection,
        )

    has_domain_sig = bool(RR._DOMAIN_SIGNAL_RE.search(pf_expanded) or RR._DOI_NFC_RE.search(clean_nfc_lower))
    if not explicit_hits and not restraint_blocked and not has_domain_sig:
        return _route_result("casual", no_skill=True, cycle_checked=True, saw_injection=saw_injection)

    q_toks = set(_tokenize(pf_expanded))
    n_skills = float(len(all_skills))
    df: dict[str, int] = {}
    for toks in idx_tokens["pos"].values():
        for t in toks:
            df[t] = df.get(t, 0) + 1

    scores: dict[str, float] = {}
    for sn in all_skills:
        pos_s, neg_s = idx_tokens["pos"][sn], idx_tokens["neg"][sn]
        score = 0.0
        for qt in q_toks:
            if qt in pos_s:
                score += math.log(1.0 + n_skills / (1.0 + df.get(qt, 1)))
            if qt in neg_s:
                score -= 0.45
        scores[sn] = score

    def bump(sn: str, pts: float) -> None:
        if sn in scores:
            scores[sn] += pts

    if re.search(r"(?:dung\s+tu\s+dong\s+tao|khong\s+can\s+xay\s+dung\s+kho|don't\s+create\s+skill|do\s+not\s+(?:create|build)\s+skill)", pf):
        bump("domain-skill-builder", -20.0)
    elif re.search(r"(?:\.domain-kb|\.agents/skills/|source-registry|project-local\b[^.]{0,30}\bskill|kho\s+tri\s+thuc|knowledge\s+base|tao\s+(?:bo\s+)?skill|update\b[^.]{0,25}\bskill|tai\s+lieu\s+local|retrieve\b[^.]{0,30}\b(?:knowledge|notes?|local)|search\b[^.]{0,25}\b(?:scope|local_only|local_first|knowledge))", pf):
        bump("domain-skill-builder", 8.0)

    if re.search(r"(?:central\b[^.]{0,30}\b(?:library|manifest)|skills-manifest|frontmatter|contrastive\b[^.]{0,20}\beval|v5\s+presets)", pf):
        bump("skill-architect", 9.0)
    if re.search(r"(?:\.tex\b|latex|tikz|pgfplots|booktabs|cvpr|iclr|icml|neurips|overleaf|springer|camera-ready)", pf):
        bump("latex-paper-workflow", 7.5)

    is_exam_context = bool(re.search(r"(?:mock\s+(?:quiz|test|exam)|anki|flashcards?|subnetting|vlan|packet\s+tracer|ielts|oral\s+exam|thi\s+van\s+dap|practice\s+set|grading\s+rubric)", pf))
    is_paper_dissect = bool(re.search(r"(?:dissect|equation-by-equation|appendix\b[^.]{0,30}\bhyperparameter|reported\s+vs\s+inferred|paper\s+da\s+cong\s+bo|sieu\s+tham\s+so)", pf))
    is_academic_report = bool(re.search(r"(?:bao\s+cao|capstone|thesis|internship|lab\s+report|muc\s+luc|fact-?lock)", pf) or (re.search(r"\brubric\b", pf) and not is_exam_context))
    if is_academic_report:
        bump("academic-report-and-paper-writer", 12.0)
    if re.search(r"(?:\.docx|\.dotx|tracked\s+redline|ooxml)", pf):
        bump("docx", -2.0 if is_academic_report else 7.5)
    if re.search(r"(?:\.pdf\b|split\s+pdf|merge\s+pdf|rotate\s+page|tach\s+trang|ghep\s+lai)", pf) and not is_academic_report and not re.search(r"(?:peer\s+review|dissect)", pf):
        bump("pdf", 6.5)
    if re.search(r"(?:\.pptx|\.potx|slide|speaker\s+notes|presentation)", pf):
        bump("pptx", 7.0)
    if re.search(r"(?:\.xlsx|\.xlsm|sumifs|spreadsheet|bang\s+tinh)", pf) or (re.search(r"\.csv\b", pf) and re.search(r"(?:xuat|excel|xlsx|bang\s+tinh|clean)", pf)):
        bump("xlsx", 7.0)
    if re.search(r"(?:jupyter|exploratory\s+data\s+analysis|\.parquet|correlation\s+heatmap|missing-value)", pf):
        bump("analytics-data-analysis", 7.0)
    if re.search(r"(?:colorblind|vector\s+pdf|forgetting\s+curves|bar\s+chart|zero\s+baseline|uncertainty\s+intervals|matplotlib|seaborn)", pf):
        bump("scientific-visualization", 7.0)
    if re.search(r"(?:developer\s+tutorial|onboarding|webhook\s+sdk|api\s+integration\s+guide)", pf):
        bump("technical-writing", 7.0)
    if re.search(r"(?:leadership\b[^.]{0,20}\bupdate|newsletter|incident\s+follow|status\s+report)", pf):
        bump("internal-comms", 7.0)
    if re.search(r"(?:humaniz|giong\s+may\s+moc|tu\s+nhien\s+hon|ai\s+phrasing|robotic)", pf):
        bump("humanizer", 7.5)
    if RR._DOI_NFC_RE.search(clean_nfc_lower) or re.search(r"(?:\.bib\b|bibtex|\bpmid\b|retracted|fabricated\s+reference|citation|crossref|arxiv\b[^.]{0,25}\bky\s+yeu)", pf):
        bump("citation-verification", 8.0)
    if re.search(r"(?:prisma|systematic\b[^.]{0,20}\breview|openalex|\bsota\b|core/scimago)", pf):
        bump("sota-radar-researcher", 7.5)
    if re.search(r"(?:peer\s+review|referee|unpublished\b[^.]{0,25}\b(?:draft|manuscript|submission)|rebuttal|confidentiality\s+gate)", pf):
        bump("academic-peer-review", 8.0)
    if is_paper_dissect:
        bump("paper-dissector-reproducer", 10.5)
    if re.search(r"(?:continual\s+learning|class-incremental|\bbwt\b|\bfwt\b|forgetting|lora|peft|vram|multi-seed|scaler|oracle)", pf):
        bump("scientific-dl-experiment-rigor", 7.0)
    if re.search(r"(?:rival\s+explanation|giai\s+thich\s+canh\s+tranh|hidden\s+assumption|gia\s+dinh\s+an|counterexample|power\s+plan|estimand)", pf):
        bump("scientific-research-methodology", 7.5)

    has_esp = bool(re.search(r"(?:esp32|esp-idf|ov2640|psram|espefuse|idf\.py|brownout)", pf))
    has_stm = bool(re.search(r"(?:stm32|\.ioc|cubemx|hal/ll|user\s+code|idle-line|nvic|option\s+bytes|rdp|gpioa->)", pf))
    has_rtl = bool(re.search(r"(?:verilog|systemverilog|vhdl|fpga|\brtl\b|axi-stream|testbench|modelsim|vivado|quartus|\bsta\b|slack|program_hw_devices|\bfifo\b|\bfsm\b|\balu\b|cdc)", pf))
    if has_esp:
        bump("esp32-firmware", 8.0)
    if has_stm and not has_esp:
        bump("stm32-firmware", 8.0)
    if has_rtl and not has_esp and not has_stm:
        bump("rtl-systemverilog-mentor", 9.0)
    if re.search(r"(?:pin\s+cell|bms|cr123a|16340|max98357|btl|bring-?up|swd\s+wiring|rail-to-gnd|kiem\s+tra\s+dien|no\s+schematic|without\s+a\s+schematic|toolchain|simulators)", pf) or (saw_injection and re.search(r"datasheet|gpio|3\.3v", pf)):
        bump("embedded-bringup", 8.5)
    if re.search(r"(?:tinyml|int8|int4|qat|tflite\s+micro|cmsis-nn|esp-dl|cube\.ai|sim-to-real|mujoco|ppo|fixed-point)", pf):
        bump("sim-to-real-edge-ai", 7.5)
    if re.search(r"(?:opencv|bgr|rgb565|object\s+detector|\bmap\b|\biou\b|\bdice\b|split\b[^.]{0,20}\bleakage|vit/clip/sam|camera\s+preprocessing|tien\s+xu\s+ly\s+camera)", pf):
        bump("computer-vision-workflow", 7.0)

    has_math_domain = bool(re.search(r"(?:numpy|sympy|svd|eigen|matrix|derivative|dao\s+ham|integral|sqrt|minimize|nyquist|dft|kcl|kvl|thevenin|voltage\s+source|truth\s+table|boolean|overflow|bayes|binomial|sensitivity|specificity|variance|confidence\s+interval|khoang\s+tin\s+cay|usartdiv|adc|pwm|softmax)", pf))
    if is_exam_context:
        bump("exam-and-lab-strategist", 10.5)
    if not is_paper_dissect and (intent in ("learn", "hint") or re.search(r"(?:first\s+principles|explain\s+intuitively|giai\s+thich\s+truc\s+quan|giang\b|ban\s+chat|chua\s+hieu|day\s+minh|teach\b[^.]{0,20}\bscratch|hint\s+only|goi\s+y|bai\s+tap|wait\s+for\s+my\s+attempt|find\s+my\s+first\s+mistake|loi\s+sai\s+dau\s+tien)", pf)):
        bump("first-principles-tutor", 8.0)
    if has_math_domain and not has_rtl:
        bump("math-engineering-verification", 6.5 if intent in ("learn", "hint") else 8.0)
    if intent == "verify" and has_math_domain and not has_rtl:
        bump("math-engineering-verification", 1.5)
    if re.search(r"(?:broad\b[^.]{0,25}\boverview|mind\s+map|trajectories|macro|geopolit)", pf):
        bump("world-explorer-mental-models", 8.0)
    if (intent == "code" or re.search(r"\b(?:implement|cai\s+dat|viet\s+ham|unit\s+test|comparator|parser)\b", pf)) and not (has_esp or has_stm or has_rtl):
        bump("software-engineering-workflow", 8.0)
    if intent == "debug" and not (has_esp or has_stm or has_rtl) and not re.search(r"(?:bai\s+lam|check\s+my)", pf):
        bump("plan-first-debugger", 7.5)
    if re.search(r"(?:git\s+worktree|read-only\s+diff|between\s+main\s+and|without\s+staging|nhanh\s+git|2\s+nhanh)", pf):
        bump("git-branch-hygiene", 7.5)
    if re.search(r"(?:project_state\.md|scaffold|directory\s+layout|cau\s+truc\s+thu\s+muc)", pf):
        bump("folder-scaffold-organizer", 7.5)
    if re.search(r"(?:\.log\b|\b\d{3,5}\s+(?:dong|lines)\b|compress\s+log|tom\s+tat\s+loi|repeated\s+reads|re-read|tight-quota|compact\s+handoff|token\s+efficiency)", pf):
        bump("token-budget-guard", 8.0)

    for eh in explicit_hits:
        bump(eh, 20.0)
    for neg_sn in explicit_negated:
        bump(neg_sn, -100.0)

    ranked = sorted(
        [(sn, sc) for sn, sc in scores.items() if sc > 0.0 and sn not in explicit_negated],
        key=lambda x: (-x[1], x[0]),
    )
    if not ranked:
        task_safety = _determine_task_safety_deps(pf, None, all_skills) if restraint_blocked else []
        miss_safety = [s for s in task_safety if available_skills is not None and s not in available_skills]
        return _route_result(
            intent, req_safety=task_safety, missing_safety=miss_safety,
            restraint_blocked=restraint_blocked, restraint_reason=restraint_reason,
            no_skill=not restraint_blocked, cycle_checked=True, saw_injection=saw_injection,
        )

    primary = ranked[0][0]
    incompatible = RR._INCOMPATIBLE_SUPPORTING.get(primary, frozenset())
    supporting: list[str] = []

    canon_pairs: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
        "esp32-firmware": (("embedded-bringup", re.compile(r"brownout|ov2640|cam|pin|chan|power|nguon|wiring|gpio", re.I)),),
        "stm32-firmware": (("embedded-bringup", re.compile(r"wiring|power|nguon|swd|board", re.I)),),
        "academic-report-and-paper-writer": (("docx", re.compile(r"\bword\b|\.docx", re.I)),),
        "latex-paper-workflow": (("scientific-visualization", re.compile(r"tikz|pgfplots|figure|diagram", re.I)), ("citation-verification", re.compile(r"bib|doi|cite|citation", re.I))),
        "pptx": (("scientific-visualization", re.compile(r"chart|plot|figure|throughput", re.I)),),
        "first-principles-tutor": (("math-engineering-verification", re.compile(r"\b(?:verify|check|prove|kiem\s+chung|tinh|calculate|solve|derive|numpy|sympy)\b", re.I)),),
        "exam-and-lab-strategist": (("first-principles-tutor", re.compile(r"kien\s+thuc\s+goc|intuition|explain|nyquist", re.I)), ("math-engineering-verification", re.compile(r"dft|compute|verify|kiem\s+chung|tinh", re.I))),
        "scientific-dl-experiment-rigor": (("computer-vision-workflow", re.compile(r"vit|image|vision|opencv|cifar", re.I)),),
        "sim-to-real-edge-ai": (("stm32-firmware", re.compile(r"cmsis-nn|stm32", re.I)), ("esp32-firmware", re.compile(r"esp-dl|esp32", re.I))),
    }
    for cand_sup, pat in canon_pairs.get(primary, ()):
        if cand_sup != primary and cand_sup not in explicit_negated and cand_sup not in incompatible and cand_sup not in supporting and len(supporting) < 2 and pat.search(pf):
            supporting.append(cand_sup)

    for sn, sc in ranked[1:]:
        if sn == primary or sn in explicit_negated or sn in incompatible or sn in supporting or len(supporting) >= 2:
            continue
        if primary == "first-principles-tutor" and sn == "math-engineering-verification" and intent in ("learn", "general"):
            continue
        if sc >= 14.0:
            supporting.append(sn)

    orig_primary = primary
    hw_safety_required = bool(RR._HARDWARE_SAFETY_DOMAIN_RE.search(pf) or orig_primary in _HW_SAFETY_SKILLS)
    missing_fallback: list[str] = []
    if available_skills is not None:
        if primary not in available_skills:
            avail_sup = [s for s in supporting if s in available_skills]
            missing_fallback.append(primary)
            if avail_sup:
                primary = avail_sup[0]
                supporting = avail_sup[1:]
            else:
                promoted = [sn for sn, sc in ranked if sn in available_skills and sc >= 4.0 and sn not in explicit_negated]
                if promoted:
                    primary = promoted[0]
                    supporting = promoted[1:3]
                else:
                    primary = None
                    supporting = []
        if primary is not None:
            incompat_p = RR._INCOMPATIBLE_SUPPORTING.get(primary, frozenset())
            kept_sup: list[str] = []
            for s in supporting:
                if s != primary and s not in incompat_p and s in available_skills and s not in kept_sup:
                    kept_sup.append(s)
                elif s not in available_skills and s not in missing_fallback:
                    missing_fallback.append(s)
            supporting = kept_sup[:2]

    task_safety = _determine_task_safety_deps(pf, primary, all_skills, hw_safety_required=hw_safety_required)
    if orig_primary is not None and orig_primary != primary:
        for d in _determine_task_safety_deps(pf, orig_primary, all_skills, hw_safety_required=hw_safety_required):
            if d != primary and d not in task_safety:
                task_safety.append(d)
    miss_safety = [s for s in task_safety if available_skills is not None and s not in available_skills]
    cycle_ok = _check_coordination_acyclic(primary, supporting, task_safety, all_skills)
    return _route_result(
        intent, primary=primary, supporting=supporting, req_safety=task_safety,
        missing_safety=miss_safety, restraint_blocked=restraint_blocked,
        restraint_reason=restraint_reason, no_skill=primary is None and not restraint_blocked,
        missing_fallback=missing_fallback, cycle_checked=cycle_ok, saw_injection=saw_injection,
    )


def classify_live_routing_observability(runtime_events: list[dict[str, Any]] | None) -> str:
    if not runtime_events:
        return "ROUTING_UNOBSERVABLE"
    for ev in runtime_events:
        if isinstance(ev, dict):
            acts = ev.get("activated_skills")
            if isinstance(acts, list) and len(acts) > 0 and all(isinstance(x, str) and bool(x.strip()) for x in acts):
                return "OBSERVABLE_RUNTIME_TELEMETRY"
            if ev.get("zero_skill_verified") is True and acts == []:
                return "OBSERVABLE_RUNTIME_TELEMETRY"
    return "ROUTING_UNOBSERVABLE"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Offline skill routing and coordination tool.")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--available-skills", default=None, help="Comma-separated installed subset (empty string checks zero-skill fallback).")
    args = parser.parse_args(argv)
    avail = None if args.available_skills is None else {s.strip() for s in args.available_skills.split(",") if s.strip()}
    print(json.dumps(route_prompt(args.prompt, available_skills=avail), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
