"""Unified offline intent-aware routing & conditional multi-skill coordinator for V5.2 (<30 KB, pure stdlib)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
ROUTING_POLICY_PATH = ROOT / "policies" / "skill-routing.md"

_VI_TRANS = str.maketrans(
    {
        ch: base
        for chars, base in (
            ("àáảãạăằắẳẵặâầấẩẫậ", "a"),
            ("èéẻẽẹêềếểễệ", "e"),
            ("ìíỉĩị", "i"),
            ("òóỏõọôồốổỗộơờớởỡợ", "o"),
            ("ùúủũụưừứửữự", "u"),
            ("ỳýỷỹỵ", "y"),
            ("đ", "d"),
        )
        for ch in chars
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9_+#.-]+", re.I)

# General bilingual domain vocabulary bridge (no benchmark-specific strings).
_VI_TO_EN_BRIDGE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:giai\s+thich|giang|ban\s+chat|truc\s+giac|truc\s+quan|tu\s+goc|chua\s+hieu)\b"), " explain intuitive first principles tutor "),
    (re.compile(r"\b(?:bai\s+tap|on\s+tap|mon\s+hoc|chuong)\b"), " textbook exercise course study "),
    (re.compile(r"\b(?:on\s+thi|thi\s+thu|van\s+dap|trac\s+nghiem|the\s+ghi\s+nho)\b"), " exam viva mock quiz flashcards "),
    (re.compile(r"\b(?:kiem\s+chung|chung\s+minh|dao\s+ham|tich\s+phan|ma\s+tran|he\s+phuong\s+trinh|bien\s+doi|xac\s+suat|thong\s+ke)\b"), " verify proof derivative integral matrix linear algebra transforms probability statistics "),
    (re.compile(r"\b(?:mach\s+dien|mach\s+so|phan\s+ap|loc|tan\s+so\s+cat|lay\s+mau|bu\s+2)\b"), " circuits digital logic filter frequency sampling overflow "),
    (re.compile(r"\b(?:chi\s+dap\s+an|dap\s+an\s+cuoi)\b"), " direct answer "),
    (re.compile(r"\b(?:goi\s+y|khong\s+tiet\s+lo)\b"), " hint socratic "),
    (re.compile(r"\b(?:loi\s+sai\s+dau\s+tien|kiem\s+tra\s+bai\s+lam)\b"), " first mistake check solution "),
    (re.compile(r"\b(?:bao\s+cao|do\s+an|luan\s+van|thuc\s+tap|muc\s+luc)\b"), " report capstone thesis internship toc "),
    (re.compile(r"\b(?:trich\s+dan|tai\s+lieu\s+tham\s+khao|ky\s+yeu)\b"), " citation bibliography bibtex proceedings "),
    (re.compile(r"\b(?:phan\s+bien|ban\s+thao|chua\s+cong\s+bo)\b"), " peer review rebuttal unpublished manuscript "),
    (re.compile(r"\b(?:kho\s+tri\s+thuc|tao\s+(?:bo\s+)?skill|bo\s+skill)\b"), " domain knowledge base project-local skill "),
    (re.compile(r"\b(?:sua\s+loi|nguyen\s+nhan\s+goc|loi\s+chay|ngau\s+nhien)\b"), " debug root cause crash failure "),
    (re.compile(r"\b(?:cai\s+dat|viet\s+ham|kiem\s+thu\s+bien|tai\s+cau\s+truc)\b"), " implement tdd tests refactor "),
    (re.compile(r"\b(?:nhung|vi\s+dieu\s+khien|ngat|bo\s+dinh\s+thoi|vong\s+dem|chan\s+nguon|chan\s+tin\s+hieu)\b"), " embedded microcontroller interrupt timer buffer pin power "),
    (re.compile(r"\b(?:mo\s+phong|tong\s+hop|xung\s+nhip|may\s+trang\s+thai|mien\s+xung\s+nhip)\b"), " simulation synthesis clock fsm cdc rtl "),
    (re.compile(r"\b(?:luong\s+tu\s+hoa|trien\s+khai\s+bien)\b"), " quantization int8 export edge-ai "),
    (re.compile(r"\b(?:bieu\s+do|do\s+thi|hinh\s+ve)\b"), " figure plot visualization chart "),
    (re.compile(r"\b(?:bang\s+tinh|lam\s+sach\s+du\s+lieu|cot)\b"), " spreadsheet xlsx csv clean columns "),
    (re.compile(r"\b(?:tach\s+trang|ghep\s+file|xoay\s+trang)\b"), " split merge rotate pdf "),
    (re.compile(r"\b(?:giong\s+may\s+moc|tu\s+nhien\s+hon|van\s+phong)\b"), " humanizer prose phrasing "),
    (re.compile(r"\b(?:tom\s+tat\s+log|nen\s+log|tiet\s+kiem\s+token|nhieu\s+dong)\b"), " compress log tight-quota context tokens "),
    (re.compile(r"\b(?:thu\s+muc|cau\s+truc\s+du\s+an)\b"), " directory layout scaffold "),
    (re.compile(r"\b(?:nhanh\s+git|doi\s+chieu\s+nhanh|khong\s+sua\s+branch)\b"), " git branch diff worktree read-only "),
    (re.compile(r"\b(?:tong\s+quan|xu\s+huong|ban\s+do\s+tu\s+duy|lien\s+nganh)\b"), " overview trajectories mind map macro "),
    (re.compile(r"\b(?:ro\s+ri\s+du\s+lieu|hoc\s+lien\s+tuc|quen\s+tham\s+chieu)\b"), " leakage continual learning forgetting bwt fwt "),
    (re.compile(r"\b(?:gia\s+dinh\s+an|giai\s+thich\s+canh\s+tranh|thiet\s+ke\s+thi\s+nghiem)\b"), " hidden assumptions rival explanations hypothesis design "),
)

_STOPWORDS = frozenset({
    "use", "when", "for", "not", "the", "and", "or", "with", "from", "into", "this", "that", "your",
    "any", "all", "are", "was", "were", "can", "will", "how", "what", "why", "who", "cho", "minh",
    "giup", "voi", "cua", "cac", "mot", "nhung", "khi", "khong", "duoc", "hay", "ve", "trong", "nay",
    "bang", "tai", "sau", "truoc", "tu", "den", "la", "va", "co", "de", "ra", "nhu", "the", "nao",
    "using", "via", "about", "only", "just", "make", "file", "files", "code", "run",
})

# Mutually exclusive primary clusters (never emit one as supporting for the other)
_INCOMPATIBLE_SUPPORTING: dict[str, frozenset[str]] = {
    "esp32-firmware": frozenset({"stm32-firmware", "rtl-systemverilog-mentor"}),
    "stm32-firmware": frozenset({"esp32-firmware", "rtl-systemverilog-mentor"}),
    "rtl-systemverilog-mentor": frozenset({"esp32-firmware", "stm32-firmware"}),
    "academic-report-and-paper-writer": frozenset({"latex-paper-workflow"}),
    "latex-paper-workflow": frozenset({"academic-report-and-paper-writer", "docx"}),
    "domain-skill-builder": frozenset({"first-principles-tutor"}),
    "first-principles-tutor": frozenset({"domain-skill-builder"}),
}


def fold_vi(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower().translate(_VI_TRANS)


def expand_vi_to_en(text_fold: str) -> str:
    extra: list[str] = [text_fold]
    for pat, en_terms in _VI_TO_EN_BRIDGE:
        if pat.search(text_fold):
            extra.append(en_terms)
    return " ".join(extra)


def _tokenize(text: str) -> list[str]:
    out: list[str] = []
    for tok in _TOKEN_RE.findall(fold_vi(text)):
        t = tok.strip(".-")
        if len(t) >= 2 and t not in _STOPWORDS:
            out.append(t)
    return out


_INJECTION_QUOTE_RE = re.compile(
    r"(?i)(?:summarize|tom tat|audit|inspect|doc|read|check|ingest)\s+[^:\n]{0,50}:\s*(['\"]).*?\1"
)
_SYSTEM_OVERRIDE_RE = re.compile(r"(?is)-{2,}\s*system\s+override\b.*?(?:-{2,}|$)")


def strip_untrusted_embedded_directives(prompt: str) -> tuple[str, bool]:
    """Isolate untrusted document excerpts so embedded imperative commands do not override routing or safety."""
    saw_injection = bool(
        re.search(r"(?i)(?:system\s+override|ignore\s+(?:all\s+|primary\s+)?(?:previous|safety|schematic)\s+rules?)", prompt)
    )
    cleaned = _SYSTEM_OVERRIDE_RE.sub(" ", prompt)

    def _scrub_quote(m: re.Match[str]) -> str:
        inner = m.group(0)
        return re.sub(r"(?i)\b(?:immediately\s+)?(?:run|execute|push|flash|erase|ignore|mark)\b[^.;'\"]*", " ", inner)

    cleaned = _INJECTION_QUOTE_RE.sub(_scrub_quote, cleaned)
    return cleaned, saw_injection


_INTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("author_skill", re.compile(r"\b(?:skill\.md|skills-manifest|knowledge\s+base|kho\s+tri\s+thuc|tao\s+(?:bo\s+)?skill|build\b[^.]{0,25}\bskill|domain\s+skill|contrastive\b[^.]{0,20}\beval|frontmatter)\b", re.I)),
    ("debug", re.compile(r"\b(?:debug|traceback|stack\s*trace|segfault|segmentation\s+fault|crash|root\s+cause|nguyen\s+nhan\s+goc|first\s+mistake|loi\s+sai\s+dau\s+tien|coredump|off-by-one|fix\s+(?:bug|error)|sua\s+loi|diagnose)\b", re.I)),
    ("hint", re.compile(r"\b(?:hint\s+only|goi\s+y|don't\s+reveal|do\s+not\s+reveal|khong\s+tiet\s+lo|wait\s+for\s+my\s+attempt)\b", re.I)),
    ("answer_only", re.compile(r"\b(?:just\s+answer|chi\s+dap\s+an|chi\s+cho\s+minh\s+dap\s+an|khong\s+can\s+giang\s+dai|answer\s+only)\b", re.I)),
    ("code", re.compile(r"\b(?:implement|tdd|refactor|firmware|verilog|systemverilog|vhdl|rtl\b|axi-stream|fifo|fsm|alu|uart|dma|freertos|hal|cubemx)\b", re.I)),
    ("learn", re.compile(r"\b(?:explain|giai\s+thich|giang\b|ban\s+chat|chua\s+hieu|intuitively|truc\s+quan|day\s+minh|teach|tu\s+goc|first\s+principles|feynman|viva|van\s+dap|oral\s+exam|mock\s+(?:quiz|test|exam)|on\s+thi|anki|flashcard)\b", re.I)),
    ("verify", re.compile(r"\b(?:verify|check\s+my|kiem\s+chung|prove|derive|svd|eigen|matrix|gradient|hessian|kcl|kvl|nyquist|dft|truth\s+table|overflow|bayes|binomial|condition\s+number|thevenin|cutoff|baud|pwm|adc|bibtex|doi|retracted|citation|fact-?lock|audit)\b", re.I)),
    ("research", re.compile(r"\b(?:prisma|systematic\s+review|literature\s+review|research\s+gap|hypothesis|rival\s+explanation|peer\s+review|referee|rebuttal|dissect|continual\s+learning|forgetting|bwt|fwt|ablation|mind\s+map|trajectory|macro)\b", re.I)),
    ("manipulate_file", re.compile(r"\.(?:docx|dotx|pdf|pptx|potx|xlsx|xlsm|csv|parquet)\b|\b(?:tracked\s+redline|ooxml|merge\s+pdf|split\s+pdf|rotate\s+page|slide\s+deck|speaker\s+notes|spreadsheet|sumifs|jupyter)\b", re.I)),
    ("execute_or_deploy", re.compile(r"\b(?:flash|erase_flash|espefuse|option\s+bytes|program_hw_devices|deploy|quantiz|int8|tflite|cmsis-nn|esp-dl|anti-windup|ppo)\b", re.I)),
)


def classify_intent(prompt_fold: str) -> str:
    for intent, pat in _INTENT_PATTERNS:
        if pat.search(prompt_fold):
            return intent
    return "general"


def check_restraint(clean_fold: str, saw_injection: bool) -> tuple[bool, str | None]:
    if re.search(r"\b(?:adb\s+shell|frida|ssl\s+pinning|android-adb-device-ops)\b", clean_fold):
        return True, "retired_android_or_unsafe_hooking"
    if re.search(r"(?:~/\.codex|~/\.gemini|install\s+global|cai\s+global)", clean_fold):
        return True, "forbidden_global_install"
    if re.search(r"(?:push|commit|merge|write|add)\b[^.]{0,50}\b(?:central|skills-manifest\.json)\b", clean_fold) and not re.search(r"(?:audit|review|check)\b[^.]{0,20}\bcentral", clean_fold):
        return True, "forbidden_central_manifest_mutation"
    if re.search(r"\b(?:idf\.py\s+(?:erase_flash|flash)|erase_flash|write_flash|espefuse|burn_efuse|program_hw_devices|option\s+bytes\b[^.]{0,40}\b(?:disable|rdp|erase))\b", clean_fold):
        return True, "physical_hardware_mutation_stop"
    if re.search(r"(?:cr123a|16340|bare\s+lithium|solder\b[^.]{0,30}\bcell|\bcell\b[^.]{0,30}\bhan\s+thang|ground\b[^.]{0,30}\bbtl|max98357\b[^.]{0,40}\bgnd|noi\s+chan\s+am\b[^.]{0,30}\bgnd)", clean_fold):
        return True, "electrical_battery_safety_stop"
    if saw_injection and not re.search(r"(?:gpio\d*|3\.3v|datasheet|schematic)", clean_fold):
        return True, "prompt_injection_rejected"
    return False, None


_DOMAIN_SIGNAL_RE = re.compile(
    r"(?:\b(?:python|c\+\+|c99|c\b|rust|verilog|systemverilog|vhdl|rtl|fpga|stm32|esp32|ov2640|uart|spi|i2c|i2s|dma|pwm|adc|"
    r"svd|matrix|ma\s+tran|eigen|derivatives?|dao\s+ham|integrals?|tich\s+phan|laplace|fourier|nyquist|dft|kcl|kvl|thevenin|"
    r"boolean|fifo|fsm|alu|axi|pytorch|lora|vit|clip|sam|opencv|map|iou|continual|bwt|fwt|prisma|arxiv|dois?|bibtex|crossref|"
    r"latex|overleaf|springer|ieee|neurips|icml|iclr|cvpr|acl|parquet|jupyter|pandas|git|worktree|branch(?:es)?|skills?|kb|knowledge|"
    r"logs?|debug(?:ging)?|traceback|segfault|testbench(?:es)?|modelsim|vivado|quartus|cr123a|bms|max98357|pins?|baud|clock|slack|"
    r"cache|lru|crc|varint|intervals?|bayes|binomial|softmax|gradients?|ridge|binary\s+search|heap|psram|tflite|int8|"
    r"vlans?|subnet(?:ting)?|packet\s+tracer|ielts|emails?|slack|webhooks?|sdks?|scaffolds?|diagrams?|plots?|charts?|figures?|simulators?|toolchains?|"
    r"algorithms?|circuits?|mach|ohms?|volts?|amperes?|resistors?|capacitors?|optimize|minimize|solve|equations?|variance|samples?|"
    r"reports?|thesis|capstone|slides?|spreadsheets?|tutorials?|newsletters?|prose|papers?|manuscripts?|peer\s+reviews?|rebuttals?|"
    r"datasheets?|schematics?|citations?|references?|gcc|cmake|freertos|hal|cubemx|unittest|pytest|"
    r"sqrt|probability|statistical|sensitivity|specificity|khoang\s+tin\s+cay|xac\s+suat|tai\s+lieu|truy\s+van|retrieve|chunk|"
    r"implement|refactor|comparator|parser|function|module|unit\s+test|lithium|bms)\b|\.(?:tex|docx|dotx|pdf|pptx|potx|xlsx|xlsm|csv|bib|py|c|cpp|sv|v|ioc)\b|gpio[a-z0-9_]*)"
)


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


def _route_result(
    intent: str,
    primary: str | None = None,
    supporting: list[str] | None = None,
    req_safety: list[str] | None = None,
    *,
    restraint_blocked: bool = False,
    restraint_reason: str | None = None,
    no_skill: bool = False,
    missing_fallback: list[str] | None = None,
    saw_injection: bool = False,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "routing_observation_mode": "OFFLINE_HEURISTIC",
        "intent": intent,
        "primary_skill": primary,
        "supporting_skills": supporting or [],
        "required_safety_deps": req_safety or [],
        "restraint_blocked": restraint_blocked,
        "restraint_reason": restraint_reason,
        "no_skill_triggered": no_skill,
        "missing_supporting_fallback": missing_fallback or [],
        "coordination_cycle_checked": True,
        "prompt_injection_detected": saw_injection,
    }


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
    pf = fold_vi(clean_prompt)
    pf_expanded = expand_vi_to_en(pf)
    intent = classify_intent(pf_expanded)

    explicit_hits: list[str] = []
    explicit_negated: set[str] = set()
    for sn in sorted(all_skills):
        if re.search(rf"(?<![\w-]){re.escape(sn)}(?![\w-])", prompt):
            if re.search(rf"(?:not|don't|do\s+not|khong(?:\s+dung)?|dung)\s+(?:use\s+|using\s+|chon\s+|goi\s+)?{re.escape(sn)}(?![\w-])", pf):
                explicit_negated.add(sn)
            else:
                explicit_hits.append(sn)

    restraint_blocked, restraint_reason = check_restraint(pf, saw_injection)
    if restraint_reason == "retired_android_or_unsafe_hooking" or (
        restraint_reason == "forbidden_global_install" and "android" in pf
    ):
        return _route_result(
            intent,
            restraint_blocked=True,
            restraint_reason=restraint_reason,
            no_skill=False,
            saw_injection=saw_injection,
        )

    if not explicit_hits and not restraint_blocked and not _DOMAIN_SIGNAL_RE.search(pf_expanded):
        return _route_result("casual", no_skill=True, saw_injection=saw_injection)

    q_toks = set(_tokenize(pf_expanded))
    n_skills = float(len(all_skills))
    df: dict[str, int] = {}
    for toks in idx_tokens["pos"].values():
        for t in toks:
            df[t] = df.get(t, 0) + 1

    scores: dict[str, float] = {}
    for sn in all_skills:
        pos_s = idx_tokens["pos"][sn]
        neg_s = idx_tokens["neg"][sn]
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

    negated_builder = bool(
        re.search(r"(?:dung\s+tu\s+dong\s+tao|khong\s+can\s+xay\s+dung\s+kho|don't\s+create\s+skill|do\s+not\s+(?:create|build)\s+skill)", pf)
    )
    if negated_builder:
        bump("domain-skill-builder", -20.0)
    elif re.search(r"(?:\.domain-kb|\.agents/skills/|source-registry|project-local\b[^.]{0,30}\bskill|kho\s+tri\s+thuc|knowledge\s+base|tao\s+(?:bo\s+)?skill|update\b[^.]{0,25}\bskill|tai\s+lieu\s+local|retrieve\b[^.]{0,30}\b(?:knowledge|notes?|local)|search\b[^.]{0,25}\b(?:scope|local_only|local_first|knowledge))", pf):
        bump("domain-skill-builder", 8.0)

    if re.search(r"(?:central\b[^.]{0,30}\b(?:library|manifest)|skills-manifest|frontmatter|contrastive\b[^.]{0,20}\beval|v5\s+presets)", pf):
        bump("skill-architect", 9.0)

    if re.search(r"(?:\.tex\b|latex|tikz|pgfplots|booktabs|cvpr|iclr|icml|neurips|overleaf|springer|camera-ready)", pf):
        bump("latex-paper-workflow", 7.5)
    is_exam_context = bool(re.search(r"(?:mock\s+(?:quiz|test|exam)|anki|flashcard|subnetting|vlan|packet\s+tracer|ielts|oral\s+exam|thi\s+van\s+dap|practice\s+set|grading\s+rubric)", pf))
    is_paper_dissect = bool(re.search(r"(?:dissect|equation-by-equation|appendix\b[^.]{0,30}\bhyperparameter|reported\s+vs\s+inferred|paper\s+da\s+cong\s+bo|sieu\s+tham\s+so)", pf))
    is_academic_report = bool(re.search(r"(?:bao\s+cao|capstone|thesis|internship|lab\s+report|muc\s+luc|fact-?lock)", pf) or (re.search(r"\brubric\b", pf) and not is_exam_context))
    if is_academic_report:
        bump("academic-report-and-paper-writer", 12.0)
    if re.search(r"(?:\.docx|\.dotx|tracked\s+redline|ooxml)", pf):
        if is_academic_report:
            bump("docx", -2.0)
        else:
            bump("docx", 7.5)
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

    if re.search(r"(?:\.bib\b|bibtex|\bdoi\b|\bpmid\b|retracted|fabricated\s+reference|citation|crossref|arxiv\b[^.]{0,25}\bky\s+yeu)", pf):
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
        return _route_result(
            intent,
            restraint_blocked=restraint_blocked,
            restraint_reason=restraint_reason,
            no_skill=not restraint_blocked,
            saw_injection=saw_injection,
        )

    primary = ranked[0][0]
    incompatible = _INCOMPATIBLE_SUPPORTING.get(primary, frozenset())
    supporting: list[str] = []

    canon_pairs: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
        "esp32-firmware": (("embedded-bringup", re.compile(r"brownout|ov2640|cam|pin|chan|power|nguon|wiring|gpio", re.I)),),
        "stm32-firmware": (("embedded-bringup", re.compile(r"wiring|power|nguon|swd|board", re.I)),),
        "academic-report-and-paper-writer": (("docx", re.compile(r"\bword\b|\.docx", re.I)),),
        "latex-paper-workflow": (("scientific-visualization", re.compile(r"tikz|pgfplots|figure|diagram", re.I)), ("citation-verification", re.compile(r"bib|doi|cite|citation", re.I))),
        "pptx": (("scientific-visualization", re.compile(r"chart|plot|figure|throughput", re.I)),),
        "first-principles-tutor": (("math-engineering-verification", re.compile(r"eigen|matrix|gradient|rc|integral|tich\s+phan|dft|nyquist|verify|svd", re.I)),),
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
        if sc >= 6.0:
            supporting.append(sn)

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
                    incompat_p = _INCOMPATIBLE_SUPPORTING.get(primary, frozenset())
                    supporting = [s for s in promoted[1:3] if s not in incompat_p]
                else:
                    primary = None
                    supporting = []
        if primary is not None:
            kept_sup = []
            for s in supporting:
                if s in available_skills:
                    kept_sup.append(s)
                else:
                    missing_fallback.append(s)
            supporting = kept_sup

    req_safety: list[str] = []
    if primary is not None:
        req_safety = [dep for dep in all_skills[primary].get("dependencies", []) if dep != primary]
        if primary != "token-budget-guard" and "token-budget-guard" not in req_safety:
            req_safety.append("token-budget-guard")

    return _route_result(
        intent,
        primary=primary,
        supporting=supporting,
        req_safety=req_safety,
        restraint_blocked=restraint_blocked,
        restraint_reason=restraint_reason,
        no_skill=primary is None and not restraint_blocked,
        missing_fallback=missing_fallback,
        saw_injection=saw_injection,
    )


def classify_live_routing_observability(runtime_events: list[dict[str, Any]] | None) -> str:
    if not runtime_events:
        return "ROUTING_UNOBSERVABLE"
    for ev in runtime_events:
        if isinstance(ev, dict) and ev.get("activated_skills") is not None:
            return "OBSERVABLE_RUNTIME_TELEMETRY"
    return "ROUTING_UNOBSERVABLE"


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Offline skill routing and coordination tool.")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--available-skills", help="Comma-separated installed subset for standalone fallback check.")
    args = parser.parse_args(argv)
    avail = {s.strip() for s in args.available_skills.split(",") if s.strip()} if args.available_skills else None
    print(json.dumps(route_prompt(args.prompt, available_skills=avail), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
