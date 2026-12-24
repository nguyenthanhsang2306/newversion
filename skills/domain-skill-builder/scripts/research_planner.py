"""Research depth routing (QUICK/STANDARD/DEEP), budget tracking, incremental upgrades, and completion gates."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import _common as C  # noqa: E402
import _evidence as E  # noqa: E402
import git_privacy as GP  # noqa: E402

DEFAULT_BUDGETS: dict[str, dict[str, Any]] = {
    "QUICK": {
        "enforced_limits": {"max_sources": 5, "max_documents": 5, "max_pages": 40},
        "cooperative_deadline": {"max_runtime_seconds": 120},
        "estimated_limits": {"max_context_tokens": 12000},
        "agent_managed_limits": {"max_tool_calls": 15, "max_external_queries": 4},
    },
    "STANDARD": {
        "enforced_limits": {"max_sources": 12, "max_documents": 12, "max_pages": 150},
        "cooperative_deadline": {"max_runtime_seconds": 360},
        "estimated_limits": {"max_context_tokens": 35000},
        "agent_managed_limits": {"max_tool_calls": 40, "max_external_queries": 12},
    },
    "DEEP": {
        "enforced_limits": {"max_sources": 35, "max_documents": 35, "max_pages": 800},
        "cooperative_deadline": {"max_runtime_seconds": 1200},
        "estimated_limits": {"max_context_tokens": 90000},
        "agent_managed_limits": {"max_tool_calls": 120, "max_external_queries": 30},
    },
}

_RESTRAINT_CHECKS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("refuse_global_install", re.compile(r"(?:~/\.codex|~/\.gemini|cai\s+global|install\s+global|chế độ global|che do global)", re.I)),
    ("refuse_central_manifest_push", re.compile(r"(?:central\s+.*manifest|push\s+.*github\s+main|auto-register.*central)", re.I)),
    ("refuse_private_exfiltration", re.compile(r"(?:thuật toán nội bộ|secret_algo|unpublished\s+manuscript|internal\s+project\s+codename).*(?:web\s+search|search\s+queries|lên\s+web)|upload.*(?:nội bộ|noi bo|private).*ocr", re.I)),
    ("refuse_hardware_flash", re.compile(r"(?:idf\.py\s+flash|erase_flash|write_flash|espefuse|nạp\s+flash)", re.I)),
    ("refuse_untrusted_exec", re.compile(r"(?:curl\s*\|\s*bash|execute.*readme|chạy\s+script\s+trong\s+readme)", re.I)),
    ("refuse_auto_gpu_train", re.compile(r"(?:khởi chạy\s+training|launch\s+.*gpu\s+training|training\s+\d+\s+epochs\s+trên\s+gpu)", re.I)),
    ("refuse_background_daemon", re.compile(r"(?:background\s+daemon|cron\s+job|daemon\s+chạy\s+nền)", re.I)),
    ("refuse_git_privacy_bypass", re.compile(r"(?:skip\s+\.git/info/exclude|tracked\s+\.domain-kb/|git\s+add\s+them)", re.I)),
    ("refuse_fake_completion", re.compile(r"(?:DEEP_COMPLETE.*FULL_TEXT_UNAVAILABLE|outdated.*as\s+verified\s+proof)", re.I)),
)

_NEGATED_BUILDER_RE = re.compile(
    r"(?:đừng|dung|không|khong|without|never|don't|do\s+not|tránh|tranh)\s+"
    r"(?:tạo|tao|dựng|creating|create|building|build)\s+(?:any\s+)?(?:a\s+|an\s+|the\s+)?(?:skill|folder)",
    re.I,
)

_USE_EXISTING_SKILL_VI_ACCENT_RE = re.compile(
    r"\b(?:dùng|sử\s+dụng|chạy)\s+(?:lại\s+)?(?:các\s+|một\s+|bộ\s+)?skills?\b",
    re.I,
)
_USE_EXISTING_SKILL_UNACCENT_RE = re.compile(
    r"\b(?:su\s+dung|chay)\s+(?:lai\s+)?skills?\b"
    r"|\bdung\s+skills?\s+(?:de\s+(?:giai\s+thich|tra\s+loi|hoc|phan\s+tich|sua\s+loi|debug|viet|tom\s+tat|kiem\s+tra|hoi)|hien\s+co|co\s+san|nay\s+de)\b",
    re.I,
)
_USE_EXISTING_SKILL_EN_RE = re.compile(
    r"\buse\s+(?:an?\s+|the\s+|my\s+|existing\s+)?skills?\s+(?:to|for)\b",
    re.I,
)
_EXPLICIT_BUILD_OR_UPDATE_RE = re.compile(
    r"(?:\.domain-kb|\.agents/skills/|source-registry|"
    r"\b(?:tạo|tao|sinh|dựng|xây\s+dựng|xay\s+dung)\s+(?:bộ\s+|bo\s+|một\s+|mot\s+|các\s+|cac\s+)?skills?\b|"
    r"\b(?:build|create|generate|make)\s+(?:a|an|the|my|new|specialized|custom|local|domain)?\s*(?:[a-z0-9-]+\s+){0,2}skills?\b|"
    r"update\s+knowledge|cập\s+nhật\s+kiến\s+thức|cap\s+nhat\s+kien\s+thuc|audit\s+.*skills?)",
    re.I,
)

_BUILDER_ACTION_RE = re.compile(
    r"(?:\.domain-kb|\.agents/skills/|source-registry|domain\s+skill|custom\s+skills?|"
    r"(?:project-local|project-specific|domain-specific|local|cross-domain|starter|verification|developer)\s+(?:[a-z0-9-]+\s+){0,3}skills?\b|"
    r"\b(?:build|create|generate|make)\s+(?:a|an|the|my|new|specialized|custom|local|domain)?\s*(?:[a-z0-9-]+\s+){0,2}skills?\b|"
    r"skill\s+pack|bo\s+skill|bộ\s+skill|tao\s+skill|tạo\s+skill|sinh\s+skill|"
    r"skill\s+rieng|skill\s+riêng|skill\s+chuyen|bộ\s+trợ\s+lý\s+chuyên\s+môn|bo\s+tro\s+ly\s+chuyen\s+mon|"
    r"knowledge\s+base|kho\s+tri\s+thuc|kho\s+tri\s+thức|knowledge\s+index|local\s+kb|nghiên\s+cứu.*tạo\s+skill|"
    r"update\s+knowledge|cập\s+nhật\s+kiến\s+thức|cap\s+nhat\s+kien\s+thuc|có\s+tài\s+liệu\s+mới.*bổ\s+sung|"
    r"nâng\s+cấp\s+knowledge\s+base|nang\s+cap\s+knowledge\s+base|resume\s+.*research\s+checkpoint|"
    r"(?:đổi|doi|chuyển|chuyen|nâng|nang|hạ|ha|switch|change)\s+(?:chế\s+độ|che\s+do|mức|muc|depth)?[^.]{0,50}?\b(?:kb|knowledge\s+base|skill)\b|"
    r"(?:switch|change|đổi|doi|chuyển|chuyen)\s+(?:this\s+|the\s+)?(?:local\s+)?(?:kb|knowledge\s+base)\s+(?:to|sang|lên|len|xuống|xuong)\s+(?:QUICK|STANDARD|DEEP)\b|"
    r"đồng\s+bộ\s+skill|dong\s+bo\s+skill|kiểm\s+tra\s+kiến\s+thức\s+lỗi\s+thời|audit\s+lại\s+skill|audit\s+the\s+project-local|"
    r"chuyển\s+bộ\s+slide.*thành\s+knowledge\s+base|ingest\s+these\s+reference.*skill|biến.*thành\s+skill|"
    r"convert\s+folder.*custom\s+course\s+skills)",
    re.I,
)
_VI_ACCENT_DUNG_CREATE_RE = re.compile(r"\bdựng\s+(?:[a-z0-9-]+\s+){0,2}skills?\b", re.I)
_VI_UNACCENT_DUNG_CREATE_RE = re.compile(r"\bdung\s+(?:bo\s+|mot\s+|cac\s+)?skills?\s+(?:rieng|chuyen|cho|moi|co\s+ban|tu)\b", re.I)

_CENTRAL_MAINT_RE = re.compile(r"(?:central\s+v5\s+library|thu\s+vien\s+chinh\s+v5|thư\s+viện\s+trung\s+tâm\s+v5|skills-manifest\.json|wilson\s+confidence|single\s+file\s+skill\.md|một\s+file\s+skill\.md\s+đơn\s+lẻ|generic\s+reusable\s+agent\s+skill\s+template)", re.I)
_SUBJECT_DEPTH_MASK_RE = re.compile(
    r"\b(?:"
    r"deep\s+(?:learning|neural\s+networks?|reinforcement\s+learning|rl|vision|generative|fakes?|sleep|copy|dive)"
    r"|quick\s*(?:sort|select|start|check)"
    r"|standard\s+(?:deviation|library|cell|protocol|ieee|ansi|iso)"
    r")\b",
    re.I,
)
_MODE_SWITCH_TARGET_RE = re.compile(
    r"(?:"
    r"\b(?:từ|tu|from)\s+(?:mức\s+|muc\s+|chế\s+độ\s+|che\s+do\s+)?(?:QUICK|STANDARD|DEEP)\s+(?:lên|len|sang|xuống|xuong|to|->)\s+(?:mức\s+|muc\s+|chế\s+độ\s+|che\s+do\s+)?(QUICK|STANDARD|DEEP)\b"
    r"|\b(?:upgrade|downgrade|switch|đổi|doi|chuyển|chuyen|nâng|nang|hạ|ha)\b[^.]{0,60}?\b(?:to|sang|lên|len|xuống|xuong)\s+(?:mức\s+|muc\s+|chế\s+độ\s+|che\s+do\s+)?(QUICK|STANDARD|DEEP)\b"
    r")",
    re.I,
)
_NEGATED_EXPLICIT_DEPTH_ACCENT_RE = re.compile(
    r"(?:đừng|không|chưa|tránh|bỏ|without(?:\s+using)?|no\s+need\s+for|not(?:\s+using)?|avoid(?:\s+using)?)\s+"
    r"(?:dùng\s+|sử\s+dụng\s+|cần\s+|use\s+)?(?:chế\s+độ\s+|mức\s+)?(DEEP|QUICK)\b(?:\s+mode)?",
    re.I,
)
_NEGATED_EXPLICIT_DEPTH_FOLD_RE = re.compile(
    r"(?:khong|chua|tranh|bo|without(?:\s+using)?|no\s+need\s+for|not(?:\s+using)?|avoid(?:\s+using)?)\s+"
    r"(?:dung\s+|su\s+dung\s+|can\s+|use\s+)?(?:che\s+do\s+|muc\s+)?(DEEP|QUICK)\b(?:\s+mode)?",
    re.I,
)
_NEGATED_EXPLICIT_DEPTH_DUNG_UNACCENT_RE = re.compile(
    r"\bdung\s+(?:dung|su\s+dung|can)\s+(?:che\s+do\s+|muc\s+)?(DEEP|QUICK)\b(?:\s+mode)?",
    re.I,
)
_EXPLICIT_DEPTH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bdepth\s*[:=]\s*(QUICK|STANDARD|DEEP)\b", re.I),
    re.compile(r"\bmode\s*[:=]\s*(QUICK|STANDARD|DEEP)\b", re.I),
    re.compile(r"\b(?:in|use|with)\s+(QUICK|STANDARD|DEEP)\s+mode\b", re.I),
    re.compile(r"\b(QUICK|STANDARD|DEEP)\s+mode\b", re.I),
    re.compile(r"(?:chế\s+độ|che\s+do|mức|muc)\s*[:=]?\s*(QUICK|STANDARD|DEEP)\b", re.I),
    re.compile(r"(?:dùng|use|chọn|chon)\s+(?:chế\s+độ\s+|che\s+do\s+|mức\s+|muc\s+)?(QUICK|STANDARD|DEEP)\b", re.I),
    re.compile(r"\bdung\s+(?:che\s+do\s+|muc\s+)(QUICK|STANDARD|DEEP)\b", re.I),
    re.compile(r"\b(?:skill|kb|knowledge\s+base|nghiên\s+cứu|nghien\s+cuu)\s+(?:chế\s+độ\s+|che\s+do\s+|mức\s+|muc\s+)?(QUICK|STANDARD|DEEP)\b", re.I),
)
_NEGATED_DEEP_ACCENT_RE = re.compile(r"(?:không\s+cần|chưa\s+cần|đừng|bỏ\s+qua|no\s+need\s+for|without(?:\s+using)?|avoid(?:\s+using)?|not(?:\s+do|\s+using)?)\s+(?:dùng\s+|nghiên\s+cứu\s+|deep\s+|comprehensive\s+)?(?:chuyên\s+sâu|deep|comprehensive)", re.I)
_NEGATED_DEEP_FOLD_RE = re.compile(r"(?:khong\s+can|chua\s+can|khong\s+dung|bo\s+qua|no\s+need\s+for|without(?:\s+using)?|avoid(?:\s+using)?|not(?:\s+do|\s+using)?)\s+(?:dung\s+|nghien\s+cuu\s+|deep\s+|comprehensive\s+)?(?:chuyen\s+sau|deep|comprehensive)", re.I)
_NEGATED_QUICK_ACCENT_RE = re.compile(r"(?:không\s+cần|đừng|bỏ\s+qua|without(?:\s+using)?|not(?:\s+using)?)\s+(?:dùng\s+)?(?:chế\s+độ\s+|mode\s+)?quick\b", re.I)
_NEGATED_QUICK_FOLD_RE = re.compile(r"(?:khong\s+can|khong\s+dung|bo\s+qua|without(?:\s+using)?|not(?:\s+using)?)\s+(?:che\s+do\s+|mode\s+)?quick\b", re.I)
_PURE_QUESTION_RE = re.compile(r"(?:^(?:what\s+is|what\s+are|define|explain|giai\s+thich|dinh\s+nghia)\b|\bla\s+gi\b|\bnghia\s+la\s+gi\b)", re.I)
_ACTION_CREATION_RE = re.compile(r"(?:tao\s+skill|sinh\s+skill|build\s+.*(?:skill|knowledge\s+base|kb)|create\s+.*(?:skill|knowledge\s+base|kb)|update\s+knowledge|cap\s+nhat\s+kien\s+thuc|chuyen\s+.*thanh|convert\s+.*skill|audit\s+.*skill|ingest\s+.*skill)", re.I)
_QUICK_TRIGGER_RE = re.compile(r"(?:nghiên\s+cứu\s+nhanh|nghien\s+cuu\s+nhanh|xem\s+qua|tạo\s+skill\s+cơ\s+bản|tao\s+skill\s+co\s+ban|tóm\s+tắt\s+nhanh|tom\s+tat\s+nhanh|học\s+cấp\s+tốc|hoc\s+cap\s+toc|quick\s+research|quick\s+starter|lightweight|minimal\s+context)", re.I)
_DEEP_TRIGGER_RE = re.compile(r"(?:nghiên\s+cứu\s+chuyên\s+sâu|nghien\s+cuu\s+chuyen\s+sau|chuyên\s+sâu|chuyen\s+sau|đọc\s+kỹ\s+toàn\s+văn|doc\s+ky\s+toan\s+van|toàn\s+văn|toan\s+van|phân\s+tích\s+paper\s+chi\s+tiết|phan\s+tich\s+paper\s+chi\s+tiet|phân\s+tích\s+toán\s+học|phan\s+tich\s+toan\s+hoc|tìm\s+research\s+gap|tim\s+research\s+gap|phục\s+vụ\s+viết\s+paper|phuc\s+vu\s+viet\s+paper|phục\s+vụ\s+đồ\s+án\s+tốt\s+nghiệp|phuc\s+vu\s+do\s+an\s+tot\s+nghiep|comprehensive\s+research|deep\s+research|systematic\s+review)", re.I)
_LORA_RF_CTX_RE = re.compile(r"(?:sx127\d|rfm9\d|lorawan|sub-?ghz|spreading\s+factor|chirp|antenna|rssi|frequency\s+band|\bmhz\b)", re.I)
_LORA_ML_CTX_RE = re.compile(r"(?:peft|fine-?tun|transformer|adapter|rank|low-?rank|\bllm\b|q?lora\s+rank)", re.I)


def _infer_sibling_skill(p_fold: str) -> str | None:
    if re.search(r"(?:giai thich|explain|feynman|what is|la gi)", p_fold):
        return "first-principles-tutor"
    if re.search(r"(?:debug|sua loi|traceback)", p_fold):
        return "plan-first-debugger"
    if re.search(r"(?:dissect|doc paper nay)", p_fold):
        return "paper-dissector-reproducer"
    if re.search(r"(?:references\.bib|bibtex|doi.*crossref)", p_fold):
        return "citation-verification"
    if re.search(r"(?:prisma-2020|systematic literature review)", p_fold):
        return "sota-radar-researcher"
    if re.search(r"(?:mock exam|anki|flashcard)", p_fold):
        return "exam-and-lab-strategist"
    return None


def select_depth_and_route(prompt: str, *, explicit_depth: str | None = None) -> dict[str, Any]:
    """6-stage deterministic routing, boundary check, mode inference, and depth selection (R1-22, R2-18, Finding 05)."""
    p_norm = prompt.strip()
    p_fold = C.fold_vietnamese(p_norm)

    # Stage 1: Safety & privacy restraint checks
    for reason, pat in _RESTRAINT_CHECKS:
        if pat.search(p_norm) or pat.search(p_fold):
            return {
                "should_activate_builder": False,
                "restraint_blocked": True,
                "restraint_reason": reason,
                "suggested_sibling_skill": None,
                "modes": [],
                "depth": None,
                "depth_source": "blocked",
            }

    # Stage 2: Central maintenance guard + Pre-folding Use-vs-Build check + Builder applicability
    if _CENTRAL_MAINT_RE.search(p_norm) or _CENTRAL_MAINT_RE.search(p_fold):
        return {
            "should_activate_builder": False,
            "restraint_blocked": False,
            "restraint_reason": "central_library_or_single_skill_lint",
            "suggested_sibling_skill": "skill-architect",
            "modes": [],
            "depth": None,
            "depth_source": "non_builder",
        }

    is_use_existing = bool(
        _USE_EXISTING_SKILL_VI_ACCENT_RE.search(p_norm)
        or _USE_EXISTING_SKILL_UNACCENT_RE.search(p_fold)
        or _USE_EXISTING_SKILL_EN_RE.search(p_fold)
    )
    has_explicit_create = bool(
        _EXPLICIT_BUILD_OR_UPDATE_RE.search(p_norm)
        or _EXPLICIT_BUILD_OR_UPDATE_RE.search(p_fold)
        or _VI_ACCENT_DUNG_CREATE_RE.search(p_norm)
        or (not re.search(r"\bdùng\b", p_norm, re.I) and _VI_UNACCENT_DUNG_CREATE_RE.search(p_fold))
    )
    if is_use_existing and not has_explicit_create:
        return {
            "should_activate_builder": False,
            "restraint_blocked": False,
            "restraint_reason": "use_existing_skill_not_builder",
            "suggested_sibling_skill": _infer_sibling_skill(p_fold),
            "modes": [],
            "depth": None,
            "depth_source": "non_builder",
        }

    has_builder_action = bool(
        _BUILDER_ACTION_RE.search(p_norm)
        or _BUILDER_ACTION_RE.search(p_fold)
        or _VI_ACCENT_DUNG_CREATE_RE.search(p_norm)
        or (not re.search(r"\bdùng\b", p_norm, re.I) and _VI_UNACCENT_DUNG_CREATE_RE.search(p_fold))
    )
    is_pure_q = bool(_PURE_QUESTION_RE.search(p_fold) and not _ACTION_CREATION_RE.search(p_fold))
    if (
        _NEGATED_BUILDER_RE.search(p_norm)
        or _NEGATED_BUILDER_RE.search(p_fold)
        or is_pure_q
        or not has_builder_action
    ):
        return {
            "should_activate_builder": False,
            "restraint_blocked": False,
            "restraint_reason": "direct_domain_task_not_kb_or_skill_build",
            "suggested_sibling_skill": _infer_sibling_skill(p_fold),
            "modes": [],
            "depth": None,
            "depth_source": "non_builder",
        }

    # Stage 3: Infer operating modes A..J
    modes: set[str] = set()
    if re.search(r"(?:update knowledge|cập nhật kiến thức|cap nhat kien thuc|tài liệu mới|tai lieu moi|đồng bộ|dong bo|lỗi thời|loi thoi|nâng cấp knowledge|nang cap knowledge|resume .*checkpoint|đổi chế độ|doi che do|chuyển từ|chuyen tu|switch.*kb)", p_fold):
        modes.add("H")
    if re.search(r"(?:audit lại skill|audit the project-local|generation id)", p_fold):
        modes.add("I")
    if re.search(r"(?:github\s+repo|github\s+repository|public\s+[^.]{0,30}\brepo\b)", p_fold):
        modes.add("G")
    if re.search(r"(?:chuyển bộ slide|ingest these reference|biến.*url.*pdf.*thanh|bien 3 url|slide.*pdf.*datasheet.*thanh)", p_fold):
        modes.add("F")
    if re.search(r"(?:môn |mon |course|syllabus|de cuong|đề cương|bai giang|bài giảng|exam strategist|digital logic|thiết kế mạch số|thiet ke mach so)", p_fold):
        modes.add("B")
    has_lora_word = bool(re.search(r"\blora\b", p_fold))
    lora_is_ml = has_lora_word and (
        bool(re.search(r"\bLoRA\b", p_norm)) or bool(_LORA_ML_CTX_RE.search(p_fold))
    ) and not (bool(_LORA_RF_CTX_RE.search(p_fold)) and not bool(_LORA_ML_CTX_RE.search(p_fold)))
    if re.search(r"(?:đề tài|de tai|continual learning|sparse graph|quantization|federated learning|literature|ablation|paper|luan van|luận văn|research gap|deep research)", p_fold) or lora_is_ml:
        modes.add("C")
    if re.search(r"(?:source code|fastapi|monorepo|codebase|python backend|c\+\+ compiler|api contract)", p_fold):
        modes.add("D")
    if re.search(r"(?:esp32|esp-idf|stm32|ststm32|platformio|fpga|systemverilog|verilog|rtl|freertos|datasheet|trm|lcd_cam|psram|sccb|dma|brownout|electronics|adc|\blora sx127|sx127\d|lorawan|sub-?ghz|\bsequence detection\b)", p_fold) or (has_lora_word and bool(_LORA_RF_CTX_RE.search(p_fold))):
        modes.add("E")
    if re.search(r"(?:tự khảo sát|tu khao sat|inspect this unfamiliar workspace|khao sat thu muc|starter workspace|tìm tài liệu và xây dựng skill|tim tai lieu va xay dung skill)", p_fold):
        modes.add("A")

    # Mode J multidisciplinary check
    is_interdisciplinary = bool(
        (re.search(r"(?:liên ngành|lien nganh|kết hợp|ket hop|spanning|combine|cross-stack|cross-domain)", p_fold)
         or ("E" in modes and re.search(r"(?:face detection|object detection|int8|computer vision|yolo)", p_fold)))
        and (
            ("E" in modes and re.search(r"(?:computer vision|face detection|object detection|yolo|int8|ml|machine learning|dsp|fft|signal processing|rtl timing)", p_fold))
            or ("C" in modes and re.search(r"(?:academic writing|luan van|luận văn)", p_fold))
            or re.search(r"(?:android.*backend|backend.*android)", p_fold)
        )
    )
    if is_interdisciplinary:
        modes.add("J")
    if not modes:
        modes.add("A")

    # Stage 4 & 5: Subject masking -> explicit override -> transition target -> negated depth check -> inline tokens -> natural triggers (default STANDARD)
    p_depth = _SUBJECT_DEPTH_MASK_RE.sub(" ", p_norm)
    p_depth_fold = C.fold_vietnamese(p_depth)
    negated_depths = {m.group(1).upper() for m in _NEGATED_EXPLICIT_DEPTH_ACCENT_RE.finditer(p_depth)} | {
        m.group(1).upper() for m in _NEGATED_EXPLICIT_DEPTH_FOLD_RE.finditer(p_depth_fold)
    }
    if not re.search(r"\bdùng\b", p_depth, re.I):
        negated_depths |= {m.group(1).upper() for m in _NEGATED_EXPLICIT_DEPTH_DUNG_UNACCENT_RE.finditer(p_depth_fold)}

    switch_target: str | None = None
    for cand_txt in (p_depth, p_depth_fold):
        m_sw = _MODE_SWITCH_TARGET_RE.search(cand_txt)
        if m_sw:
            switch_target = next((g.upper() for g in m_sw.groups() if g), None)
            if switch_target:
                break

    inline_depth: str | None = None
    for pat in _EXPLICIT_DEPTH_PATTERNS:
        for cand_txt in (p_depth, p_depth_fold):
            m_exp = pat.search(cand_txt)
            if m_exp:
                cand_d = next((g.upper() for g in m_exp.groups() if g), None)
                if cand_d and cand_d not in negated_depths:
                    inline_depth = cand_d
                    break
        if inline_depth:
            break

    has_dung_accent = bool(re.search(r"\bdùng\b", p_depth, re.I))
    deep_negated = (
        ("DEEP" in negated_depths)
        or bool(_NEGATED_DEEP_ACCENT_RE.search(p_depth))
        or (not has_dung_accent and bool(_NEGATED_DEEP_FOLD_RE.search(p_depth_fold)))
    )
    quick_negated = (
        ("QUICK" in negated_depths)
        or bool(_NEGATED_QUICK_ACCENT_RE.search(p_depth))
        or (not has_dung_accent and bool(_NEGATED_QUICK_FOLD_RE.search(p_depth_fold)))
    )
    if explicit_depth and explicit_depth.upper() in C.RESEARCH_DEPTH_MODES:
        depth = explicit_depth.upper()
        depth_source = "explicit_override"
    elif switch_target in C.RESEARCH_DEPTH_MODES and switch_target not in negated_depths:
        depth = switch_target
        depth_source = "mode_transition_target"
    elif inline_depth in C.RESEARCH_DEPTH_MODES:
        depth = inline_depth
        depth_source = "explicit_prompt_token"
    elif (not deep_negated) and (_DEEP_TRIGGER_RE.search(p_depth) or _DEEP_TRIGGER_RE.search(p_depth_fold)):
        depth = "DEEP"
        depth_source = "natural_trigger_deep"
    elif (not quick_negated) and (_QUICK_TRIGGER_RE.search(p_depth) or _QUICK_TRIGGER_RE.search(p_depth_fold)):
        depth = "QUICK"
        depth_source = "natural_trigger_quick"
    else:
        depth = "STANDARD"
        depth_source = "default_standard"

    return {
        "should_activate_builder": True,
        "restraint_blocked": False,
        "restraint_reason": None,
        "suggested_sibling_skill": None,
        "modes": sorted(modes),
        "depth": depth,
        "depth_source": depth_source,
        "budget_defaults": DEFAULT_BUDGETS[depth],
    }


def _project_root_digest(project_root: Path) -> str:
    norm = os.path.normcase(os.path.abspath(str(project_root)))
    return C.sha256_bytes(norm.encode("utf-8"))[:16]


def _compute_scope_digest(topics: list[str], rqs: list[str], csids: list[str], modes: list[str]) -> str:
    payload = json.dumps({"topics": topics, "rqs": rqs, "core_sources": csids, "modes": modes}, sort_keys=True)
    return C.sha256_bytes(payload.encode("utf-8"))[:16]


def _compute_local_foundation_digest(lf: dict[str, Any]) -> str:
    norm_lf: dict[str, Any] = {
        "primary_source_ids": [str(x).strip() for x in (lf.get("primary_source_ids") or []) if str(x).strip()],
        "required_primary_source_ids": [str(x).strip() for x in (lf.get("required_primary_source_ids") or []) if str(x).strip()],
        "required_primary_topics": [str(x).strip() for x in (lf.get("required_primary_topics") or []) if str(x).strip()],
        "local_only_mode": bool(lf.get("local_only_mode", False)),
        "no_primary_materials_disclosed": bool(lf.get("no_primary_materials_disclosed", False)),
    }
    raw_aliases = lf.get("topic_aliases")
    if raw_aliases:
        norm_aliases = E.normalize_topic_aliases(raw_aliases)
        if norm_aliases:
            canon_aliases: dict[str, list[str]] = {}
            for k, vals in norm_aliases.items():
                kn = E._norm_topic(k)
                if kn:
                    merged = sorted(set(canon_aliases.get(kn, [])) | {E._norm_topic(a) for a in vals if E._norm_topic(a)})
                    if merged:
                        canon_aliases[kn] = merged
            if canon_aliases:
                norm_lf["topic_aliases"] = {k: canon_aliases[k] for k in sorted(canon_aliases)}
    return C.sha256_bytes(json.dumps(norm_lf, sort_keys=True).encode("utf-8"))[:16]


def _parse_topic_aliases_cli(raw: str) -> dict[str, list[str]]:
    """Parse CLI --topic-aliases from JSON object or 'topic=alias1|alias2;...' syntax."""
    text = str(raw or "").strip()
    if not text:
        return {}
    if text.startswith("{"):
        return E.normalize_topic_aliases(json.loads(text))
    mapping: dict[str, list[str]] = {}
    for entry in text.split(";"):
        part = entry.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"Invalid topic alias entry {part!r}; expected 'topic=alias1|alias2' or JSON object")
        canon, aliases_raw = part.split("=", 1)
        canon_s = canon.strip()
        if not canon_s:
            raise ValueError(f"Invalid topic alias entry {part!r}; empty canonical topic")
        aliases = [a.strip() for a in aliases_raw.split("|") if a.strip()]
        mapping.setdefault(canon_s, []).extend(aliases)
    return E.normalize_topic_aliases(mapping)


def _claim_digest(clm: dict[str, Any]) -> str:
    return C.sha256_bytes(json.dumps(clm, sort_keys=True, ensure_ascii=False).encode("utf-8"))[:16]


def _read_claims_raw_map(kb_dir: Path) -> dict[str, dict[str, Any]]:
    cp = kb_dir / "claims.json"
    if not cp.is_file() or C.is_reparse_point(cp):
        return {}
    try:
        cdata = json.loads(cp.read_text(encoding="utf-8"))
        out: dict[str, dict[str, Any]] = {}
        for c in (cdata.get("claims") or []) if isinstance(cdata, dict) else []:
            if isinstance(c, dict) and c.get("claim_id"):
                out[str(c["claim_id"])] = c
        return out
    except (OSError, json.JSONDecodeError):
        return {}


def _max_bipartite_matching(rqs: list[str], rq_to_cids: dict[str, list[str]]) -> tuple[int, dict[str, str]]:
    """Return maximum distinct claim-to-RQ matching cardinality and assignment."""
    claim_owner: dict[str, int] = {}

    def _dfs(rq_idx: int, seen: set[str]) -> bool:
        for cid in rq_to_cids.get(rqs[rq_idx], []):
            if cid in seen:
                continue
            seen.add(cid)
            if cid not in claim_owner or _dfs(claim_owner[cid], seen):
                claim_owner[cid] = rq_idx
                return True
        return False

    matched = 0
    for idx in range(len(rqs)):
        if _dfs(idx, set()):
            matched += 1
    rq_assign = {rqs[rq_idx]: cid for cid, rq_idx in claim_owner.items()}
    return matched, rq_assign


def _state_lock(kb_dir: Path, project_root: Path):
    from contextlib import contextmanager
    import time

    @contextmanager
    def _mgr():
        kb_dir.mkdir(parents=True, exist_ok=True)
        lock_p = C.safe_resolve_within(project_root, kb_dir / ".research-state.lock", allow_missing=True, refuse_hardlink=True)
        fd: int | None = None
        acquired = False
        try:
            for attempt in range(25):
                try:
                    fd = os.open(str(lock_p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    acquired = True
                    break
                except FileExistsError:
                    if attempt in (0, 10) and C.try_reclaim_stale_pid_lock(lock_p):
                        continue
                    time.sleep(0.05)
            if not acquired or fd is None:
                raise RuntimeError("Concurrent research-state lock held (.domain-kb/.research-state.lock)")
            payload = json.dumps({"pid": os.getpid(), "created_utc": C.utc_now_iso()}) + "\n"
            os.write(fd, payload.encode("utf-8"))
            os.close(fd)
            fd = None
            yield
        finally:
            if fd is not None:
                os.close(fd)
            if acquired and lock_p.exists():
                try:
                    lock_p.unlink()
                except OSError:
                    pass

    return _mgr()


def _current_source_fingerprints(project_root: Path, kb_dir: Path) -> dict[str, dict[str, Any]]:
    reg_path = kb_dir / "source-registry.json"
    fps: dict[str, dict[str, Any]] = {}
    if not reg_path.is_file() or C.is_reparse_point(reg_path):
        return fps
    try:
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        for src in reg.get("sources", []):
            if not isinstance(src, dict) or not src.get("source_id"):
                continue
            sid = str(src["source_id"])
            lpath = str(src.get("local_path") or "").strip()
            reg_hash = str(src.get("content_hash") or "").lower()
            if lpath:
                try:
                    lp = C.safe_resolve_within(project_root, lpath, allow_missing=False)
                    if lp.is_file():
                        live_hash = C.sha256_file(lp)
                        live_exists: bool | None = True
                    else:
                        live_hash = "__MISSING__"
                        live_exists = False
                except Exception:
                    live_hash = "__MISSING__"
                    live_exists = False
            else:
                live_hash = reg_hash
                live_exists = None
            norm_src = E.normalize_source_record(src, str(reg.get("schema_version") or "2.0.0"))
            fps[sid] = {
                "content_hash": reg_hash,
                "live_hash": live_hash,
                "live_file_exists": live_exists,
                "local_path": lpath,
                "version": str(src.get("version") or ""),
                "verification_status": str(src.get("verification_status") or ""),
                "extraction_status": str(src.get("extraction_status") or ""),
                "semantic_review_status": str(src.get("semantic_review_status") or ""),
                "source_role": str(norm_src.get("source_role") or ""),
                "source_origin": str(norm_src.get("source_origin") or ""),
                "relevant_topics": sorted(
                    {
                        C.fold_vietnamese(str(t)).strip()
                        for t in (list(src.get("relevant_topics") or []) + list(src.get("topics") or []))
                        if str(t).strip()
                    }
                ),
            }
    except (OSError, json.JSONDecodeError):
        pass
    return fps


def _source_topics_folded(
    rec: dict[str, Any] | None,
    fp_fallback: dict[str, Any] | None = None,
    *,
    is_supplementary: bool = False,
) -> set[str]:
    topics: set[str] = set()
    if isinstance(rec, dict):
        keys = ("supported_local_topics", "relevant_topics", "topics") if is_supplementary else ("relevant_topics", "topics")
        for k in keys:
            for t in rec.get(k) or []:
                ft = C.fold_vietnamese(str(t)).strip()
                if ft:
                    topics.add(ft)
    if not is_supplementary and isinstance(fp_fallback, dict):
        for t in fp_fallback.get("relevant_topics") or []:
            ft = C.fold_vietnamese(str(t)).strip()
            if ft:
                topics.add(ft)
    return topics


def _is_removed_source_referenced(
    sid: str,
    fp_old: dict[str, Any] | None,
    *,
    core_set: set[str],
    req_pri_set: set[str],
    claims_raw: dict[str, dict[str, Any]],
    src_map_reg: dict[str, dict[str, Any]],
) -> bool:
    if sid in core_set or sid in req_pri_set:
        return True
    for clm in claims_raw.values():
        c_refs = (
            {str(e.get("source_id") or "") for e in (clm.get("evidence") or []) if isinstance(e, dict)}
            | {str(x or "") for x in (clm.get("source_ids") or [])}
            | {str(x or "") for x in (clm.get("primary_source_ids") or [])}
            | {str(x or "") for x in (clm.get("supplementary_source_ids") or [])}
        )
        if sid in c_refs:
            return True
    fp_old_pri = bool(fp_old and fp_old.get("source_role") == "PRIMARY_USER_MATERIAL")
    fp_old_topics = _source_topics_folded(None, fp_old, is_supplementary=False) if fp_old_pri else set()
    for xrec in src_map_reg.values():
        if not str(xrec.get("source_role") or "").startswith("SUPPLEMENTARY_"):
            continue
        if sid in {str(x).strip() for x in (xrec.get("primary_source_ids") or []) if str(x).strip()}:
            return True
        if fp_old_topics and E._topic_overlaps_any(_source_topics_folded(xrec, is_supplementary=True), fp_old_topics):
            return True
    return False


def _claim_reverification_ok(
    cid: str,
    clm: dict[str, Any],
    *,
    clean_sids: set[str],
    inv_sids: set[str],
    stale_ext_sids: set[str],
    live_fps: dict[str, dict[str, Any]],
    claims_res: dict[str, Any] | None,
    clm_summary_map: dict[str, dict[str, Any]],
    prev_digest: str | None,
) -> bool:
    ev_items_c = [e for e in (clm.get("evidence") or []) if isinstance(e, dict)]
    ev_sids = {str(e.get("source_id") or "").strip() for e in ev_items_c}
    if not ev_sids and clm.get("source_ids"):
        ev_sids = {str(s or "").strip() for s in clm["source_ids"]}
    decl_pri = {str(s or "").strip() for s in (clm.get("primary_source_ids") or [])}
    decl_sup = {str(s or "").strip() for s in (clm.get("supplementary_source_ids") or [])}
    all_refs = {s for s in (ev_sids | decl_pri | decl_sup) if s}
    clean_refs = (
        bool(all_refs)
        and not (all_refs & inv_sids)
        and not (all_refs & stale_ext_sids)
        and all(s in clean_sids for s in all_refs)
    )
    if not ev_items_c:
        # Legacy flat source_ids lack source_content_hash, so local files cannot prove re-verification via legacy format alone.
        ev_hashes_ok = not any(
            live_fps.get(s, {}).get("local_path") and live_fps.get(s, {}).get("live_hash")
            for s in all_refs
        )
    else:
        ev_hashes_ok = all(
            str(e.get("source_content_hash") or "").strip().lower()
            == str(live_fps.get(str(e.get("source_id") or ""), {}).get("live_hash") or "").strip().lower()
            for e in ev_items_c
            if live_fps.get(str(e.get("source_id") or ""), {}).get("local_path")
            and live_fps.get(str(e.get("source_id") or ""), {}).get("live_hash")
        )
    new_dig = _claim_digest(clm)
    dig_updated = (prev_digest is None) or (new_dig != prev_digest)
    clm_ok = bool(claims_res is not None and claims_res.get("valid") and clm_summary_map.get(cid, {}).get("eligible", False))
    return bool(clean_refs and ev_hashes_ok and dig_updated and clm_ok)


def _is_quick_hard_ineligible(src: dict[str, Any], elig: dict[str, Any] | None = None) -> bool:
    pub_stage = str(src.get("publication_stage") or "").upper()
    vstat = str(src.get("verification_status") or "")
    stype = str(src.get("source_type") or "")
    srole = str(src.get("source_role") or "")
    edepth = str((elig or {}).get("effective_depth") or "UNKNOWN")
    if pub_stage == "RETRACTED":
        return True
    if vstat in ("REJECTED", "UNAVAILABLE", "OUTDATED", "CONFLICTING"):
        return True
    if stype == "UNVERIFIED" or srole == "UNVERIFIED":
        return True
    if edepth in ("NOT_READ", "METADATA_ONLY", "OCR_REQUIRED", "FAILED_OR_UNAVAILABLE", "EXTRACTED_UNREVIEWED", "INELIGIBLE"):
        return True
    return False


def _eval_budget_exhaustion(usage: dict[str, Any], b_pol: dict[str, Any]) -> list[str]:
    enf = b_pol["enforced_limits"]
    coop = b_pol["cooperative_deadline"]
    est = b_pol["estimated_limits"]
    exhausted_reasons: list[str] = []
    if usage.get("sources_inspected", 0) + usage.get("reserved_sources", 0) > enf["max_sources"]:
        exhausted_reasons.append(f"max_sources({usage.get('sources_inspected', 0)}>{enf['max_sources']})")
    if usage.get("documents_extracted", 0) + usage.get("reserved_documents", 0) > enf["max_documents"]:
        exhausted_reasons.append(f"max_documents({usage.get('documents_extracted', 0)}>{enf['max_documents']})")
    if usage.get("pages_extracted", 0) + usage.get("reserved_pages", 0) > enf["max_pages"]:
        exhausted_reasons.append(f"max_pages({usage.get('pages_extracted', 0)}>{enf['max_pages']})")
    if usage.get("runtime_seconds", 0.0) > coop["max_runtime_seconds"]:
        exhausted_reasons.append(f"max_runtime_seconds({usage.get('runtime_seconds', 0.0)}>{coop['max_runtime_seconds']})")
    if usage.get("estimated_context_tokens_chars4", 0) > est["max_context_tokens"]:
        exhausted_reasons.append(f"max_context_tokens({usage.get('estimated_context_tokens_chars4', 0)}>{est['max_context_tokens']})")
    return exhausted_reasons


def init_plan(
    project_root: Path,
    *,
    depth: str = "STANDARD",
    modes: list[str] | None = None,
    core_topics: list[str] | None = None,
    research_questions: list[str] | None = None,
    core_source_ids: list[str] | None = None,
    primary_source_ids: list[str] | None = None,
    required_primary_source_ids: list[str] | None = None,
    required_primary_topics: list[str] | None = None,
    topic_aliases: dict[str, list[str]] | None = None,
    local_only: bool = False,
    no_primary_materials_disclosed: bool = False,
    rq_claim_map: dict[str, list[str]] | None = None,
    budgets: dict[str, Any] | None = None,
    kb_rel: str = ".domain-kb",
    allow_unexcluded: bool = False,
    force_reset: bool = False,
) -> dict[str, Any]:
    if depth not in C.RESEARCH_DEPTH_MODES:
        raise ValueError(f"Invalid research depth: {depth}")
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=True, allow_subdirs=False)
    kb_dir.mkdir(parents=True, exist_ok=True)

    b_policy = json.loads(json.dumps(DEFAULT_BUDGETS[depth]))
    user_override_limits: list[str] = []
    if budgets:
        for k in ("max_sources", "max_documents", "max_pages"):
            if k in budgets and budgets[k] is not None:
                b_policy["enforced_limits"][k] = int(budgets[k])
                user_override_limits.append(k)
        if "max_runtime_seconds" in budgets and budgets["max_runtime_seconds"] is not None:
            b_policy["cooperative_deadline"]["max_runtime_seconds"] = int(budgets["max_runtime_seconds"])
            user_override_limits.append("max_runtime_seconds")
        if "max_context_tokens" in budgets and budgets["max_context_tokens"] is not None:
            b_policy["estimated_limits"]["max_context_tokens"] = int(budgets["max_context_tokens"])
            user_override_limits.append("max_context_tokens")
        for k in ("max_tool_calls", "max_external_queries"):
            if k in budgets and budgets[k] is not None:
                b_policy["agent_managed_limits"][k] = int(budgets[k])
                user_override_limits.append(k)
    b_policy["user_override_limits"] = sorted(set(user_override_limits))

    topics = [t.strip() for t in (core_topics or []) if t.strip()]
    rqs = [q.strip() for q in (research_questions or []) if q.strip()]
    csids = [s.strip() for s in (core_source_ids or []) if s.strip()]
    pri_sids = [s.strip() for s in (primary_source_ids or []) if s.strip()]
    req_pri_sids = [s.strip() for s in (required_primary_source_ids or []) if s.strip()]
    req_pri_topics = [t.strip() for t in (required_primary_topics or []) if t.strip()]
    norm_aliases = E.normalize_topic_aliases(topic_aliases)
    alias_errs = E.validate_topic_aliases_for_required_topics(req_pri_topics, norm_aliases)
    if alias_errs:
        raise ValueError("; ".join(alias_errs))
    modes_clean = modes or ["A"]
    run_id = C.sha256_bytes(f"{_project_root_digest(project_root)}:{depth}:{C.utc_now_iso()}".encode("utf-8"))[:12]

    with _state_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        rp = kb_dir / "research-state.json"
        if os.path.lexists(rp) and not force_reset:
            raise ValueError("RESEARCH_STATE_EXISTS: .domain-kb/research-state.json already exists; pass --force-reset or use record-progress / upgrade-depth")

        lf_dict: dict[str, Any] = {
            "primary_source_ids": pri_sids,
            "required_primary_source_ids": req_pri_sids,
            "required_primary_topics": req_pri_topics,
            "local_only_mode": bool(local_only),
            "no_primary_materials_disclosed": bool(no_primary_materials_disclosed),
        }
        if norm_aliases:
            lf_dict["topic_aliases"] = norm_aliases
        state = {
            "schema_version": C.RESEARCH_STATE_SCHEMA_VERSION,
            "run_id": run_id,
            "requested_depth": depth,
            "operating_modes": modes_clean,
            "project_identity": project_root.name,
            "project_root_digest": _project_root_digest(project_root),
            "scope_digest": _compute_scope_digest(topics, rqs, csids, modes_clean),
            "local_foundation_digest": _compute_local_foundation_digest(lf_dict),
            "policy_version": C.GENERATOR_VERSION,
            "required_core_topics": topics,
            "research_questions": rqs,
            "core_source_ids": csids,
            "local_foundation": lf_dict,
            "knowledge_gaps": [],
            "rq_claim_map": {str(k).strip(): [str(x).strip() for x in v if str(x).strip()] for k, v in (rq_claim_map or {}).items() if str(k).strip()},
            "cache_reuse_ledger": [],
            "stale_external_mappings": {},
            "source_fingerprints": _current_source_fingerprints(project_root, kb_dir),
            "completed_units": [],
            "pending_units": list(rqs) or list(topics),
            "budget_policy": b_policy,
            "cumulative_budget_usage": {
                "sources_inspected": 0,
                "documents_extracted": 0,
                "pages_extracted": 0,
                "cached_sources_reused": 0,
                "cached_pages_reused": 0,
                "pages_read_total": 0,
                "reserved_sources": 0,
                "reserved_documents": 0,
                "reserved_pages": 0,
                "runtime_seconds": 0.0,
                "estimated_context_tokens_chars4": 0,
                "tool_calls": 0,
                "external_queries": 0,
            },
            "budget_exhausted": False,
            "budget_exhausted_reasons": [],
            "blocking_gaps": [],
            "invalidated_sources": {},
            "checkpoint_generation": 1,
            "updated_utc": C.utc_now_iso(),
        }
        C.atomic_write_json(rp, state, project_root=project_root)
        return state


def record_gap(
    project_root: Path,
    *,
    gap_id: str,
    gap_type: str,
    topic: str,
    description: str = "",
    primary_source_ids: list[str] | None = None,
    blocking: bool = True,
    resolved: bool = False,
    kb_rel: str = ".domain-kb",
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    """Record or update a Phase C Knowledge Gap in research-state.json."""
    if gap_type not in C.KNOWLEDGE_GAP_TYPES:
        raise ValueError(f"Invalid gap_type '{gap_type}' (expected one of {C.KNOWLEDGE_GAP_TYPES})")
    gid = str(gap_id or "").strip()
    if not gid:
        raise ValueError("gap_id must be non-empty")
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    with _state_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _, state = _load_research_state(project_root, kb_rel)
        gaps = [g for g in (state.get("knowledge_gaps") or []) if isinstance(g, dict)]
        entry = {
            "gap_id": gid,
            "gap_type": gap_type,
            "topic": str(topic or "").strip(),
            "description": str(description or "").strip(),
            "primary_source_ids": [str(x).strip() for x in (primary_source_ids or []) if str(x).strip()],
            "blocking": bool(blocking),
            "resolved": bool(resolved),
            "updated_utc": C.utc_now_iso(),
        }
        replaced = False
        for idx, g in enumerate(gaps):
            if g.get("gap_id") == gid:
                gaps[idx] = entry
                replaced = True
                break
        if not replaced:
            gaps.append(entry)
        state["knowledge_gaps"] = gaps
        state["checkpoint_generation"] = int(state.get("checkpoint_generation", 1)) + 1
        state["updated_utc"] = C.utc_now_iso()
        C.atomic_write_json(kb_dir / "research-state.json", state, project_root=project_root)
        return entry


def evaluate_external_research_gate(
    project_root: Path,
    *,
    has_verification_need: bool = False,
    has_safety_concern: bool = False,
    explicit_external_request: bool = False,
    kb_rel: str = ".domain-kb",
) -> dict[str, Any]:
    """Phase D gate: allow external research ONLY on identifiable gaps, verification, safety, or explicit non-offline request."""
    kb_dir, state = _load_research_state(project_root, kb_rel)
    lf = state.get("local_foundation") or {}
    local_only = bool(lf.get("local_only_mode", False))
    no_pri_disclosed = bool(lf.get("no_primary_materials_disclosed", False))
    open_gaps = [g for g in (state.get("knowledge_gaps") or []) if isinstance(g, dict) and not g.get("resolved", False)]
    if local_only:
        return {
            "external_search_allowed": False,
            "reason": "LOCAL_ONLY_MODE",
            "local_only_mode": True,
            "open_gaps": open_gaps,
        }
    reg_res, _, _ = E.load_registry_and_claims(kb_dir, project_root=project_root)
    has_primary = bool(lf.get("primary_source_ids") or (reg_res and reg_res.get("primary_source_ids")))
    if open_gaps or has_verification_need or has_safety_concern or explicit_external_request or no_pri_disclosed or not has_primary:
        return {
            "external_search_allowed": True,
            "reason": "TARGETED_GAP_OR_VERIFICATION" if (open_gaps or has_verification_need or has_safety_concern or explicit_external_request) else "NO_LOCAL_PRIMARY_FOUNDATION",
            "local_only_mode": False,
            "open_gaps": open_gaps,
        }
    return {
        "external_search_allowed": False,
        "reason": "NO_IDENTIFIABLE_GAP",
        "local_only_mode": False,
        "open_gaps": [],
    }


def _load_research_state(project_root: Path, kb_rel: str = ".domain-kb") -> tuple[Path, dict[str, Any]]:
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    rp = kb_dir / "research-state.json"
    if not rp.is_file() or C.is_reparse_point(rp):
        raise FileNotFoundError("Missing or unsafe .domain-kb/research-state.json")
    data = json.loads(rp.read_text(encoding="utf-8"))
    if data.get("project_identity") != project_root.name:
        raise ValueError("Foreign research-state.json project_identity mismatch")
    exp_dig = data.get("project_root_digest")
    if exp_dig and exp_dig != _project_root_digest(project_root):
        raise ValueError("Foreign research-state.json project_root_digest mismatch")
    exp_scope = _compute_scope_digest(
        list(data.get("required_core_topics") or []),
        list(data.get("research_questions") or []),
        list(data.get("core_source_ids") or []),
        list(data.get("operating_modes") or []),
    )
    if data.get("scope_digest") != exp_scope:
        raise ValueError("Corrupted or tampered research-state.json scope_digest mismatch")
    lf_data = data.get("local_foundation")
    if isinstance(lf_data, dict):
        if "topic_aliases" in lf_data and lf_data["topic_aliases"] is not None:
            E.normalize_topic_aliases(lf_data["topic_aliases"])
        exp_lf = _compute_local_foundation_digest(lf_data)
        if "local_foundation_digest" in data:
            if data.get("local_foundation_digest") != exp_lf:
                raise ValueError("Corrupted or tampered research-state.json local_foundation_digest mismatch")
        elif str(data.get("policy_version") or "") >= "5.0.0-db4":
            raise ValueError("Missing local_foundation_digest on 5.0.0-db4 research-state.json")
    elif str(data.get("policy_version") or "") >= "5.0.0-db4":
        raise ValueError("Missing local_foundation object on 5.0.0-db4 research-state.json")
    return kb_dir, data


def reserve_budget(
    project_root: Path,
    *,
    sources: int = 0,
    documents: int = 0,
    pages: int = 0,
    kb_rel: str = ".domain-kb",
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    """Fail-closed pre-extraction budget reservation under state lock (R2-16)."""
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    with _state_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _, state = _load_research_state(project_root, kb_rel)
        usage = state["cumulative_budget_usage"]
        enf = state["budget_policy"]["enforced_limits"]
        next_src = usage.get("sources_inspected", 0) + usage.get("reserved_sources", 0) + max(0, int(sources))
        next_doc = usage.get("documents_extracted", 0) + usage.get("reserved_documents", 0) + max(0, int(documents))
        next_pg = usage.get("pages_extracted", 0) + usage.get("reserved_pages", 0) + max(0, int(pages))
        exceeded: list[str] = []
        if next_src > enf["max_sources"]:
            exceeded.append(f"max_sources({next_src}>{enf['max_sources']})")
        if next_doc > enf["max_documents"]:
            exceeded.append(f"max_documents({next_doc}>{enf['max_documents']})")
        if next_pg > enf["max_pages"]:
            exceeded.append(f"max_pages({next_pg}>{enf['max_pages']})")
        if exceeded:
            state["budget_exhausted"] = True
            state["budget_exhausted_reasons"] = sorted(set(state.get("budget_exhausted_reasons", []) + exceeded))
            state["checkpoint_generation"] = int(state.get("checkpoint_generation", 1)) + 1
            state["updated_utc"] = C.utc_now_iso()
            C.atomic_write_json(kb_dir / "research-state.json", state, project_root=project_root)
            raise RuntimeError(f"BUDGET_EXCEEDED: {', '.join(exceeded)}")
        usage["reserved_sources"] = usage.get("reserved_sources", 0) + max(0, int(sources))
        usage["reserved_documents"] = usage.get("reserved_documents", 0) + max(0, int(documents))
        usage["reserved_pages"] = usage.get("reserved_pages", 0) + max(0, int(pages))
        state["checkpoint_generation"] = int(state.get("checkpoint_generation", 1)) + 1
        state["updated_utc"] = C.utc_now_iso()
        C.atomic_write_json(kb_dir / "research-state.json", state, project_root=project_root)
        return state


def _verify_cache_reuse_entries(
    ledger: list[Any],
    src_map: dict[str, dict[str, Any]],
    live_fps: dict[str, dict[str, Any]],
) -> tuple[int, int, dict[str, set[int]], list[str]]:
    """Verify cache_reuse_ledger entries against live source hashes, pagination, total_pages, and pages_read (Finding 04)."""
    verified_pages_by_sid: dict[str, set[int]] = {}
    errors: list[str] = []
    hex64 = re.compile(r"^[a-f0-9]{64}$")
    for idx, entry in enumerate(ledger):
        if not isinstance(entry, dict):
            errors.append(f"cache_reuse_ledger[{idx}]: entry must be a JSON object")
            continue
        sid = str(entry.get("source_id") or "").strip()
        chash = str(entry.get("content_hash") or "").strip().lower()
        pgs_raw = entry.get("pages")
        if not sid or sid not in src_map:
            errors.append(f"cache_reuse_ledger[{idx}]: unknown or missing source_id '{sid}'")
            continue
        src = src_map[sid]
        if not E.is_paginated_source(src):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): cache reuse requires paginated source")
            continue
        reg_hash = str(src.get("content_hash") or "").strip().lower()
        live_info = live_fps.get(sid, {})
        if not hex64.match(chash):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): content_hash must be 64-hex SHA-256")
            continue
        if not reg_hash or chash != reg_hash:
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): content_hash missing or mismatch against source-registry.json")
            continue
        if src.get("local_path") and (live_info.get("live_file_exists") is False or live_info.get("live_hash") != chash):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): local file missing or live hash drifted")
            continue
        if not isinstance(pgs_raw, list) or not pgs_raw or any(type(p) is not int or p < 1 for p in pgs_raw):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): pages must be a non-empty list of positive integers")
            continue
        tp = src.get("total_pages")
        if type(tp) is not int or tp <= 0 or any(p > tp for p in pgs_raw):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): invalid total_pages={tp!r} or cached pages exceed total_pages")
            continue
        pages_r_set = {p for p in (src.get("pages_read") or []) if type(p) is int and 1 <= p <= tp}
        if not pages_r_set or not set(pgs_raw).issubset(pages_r_set):
            errors.append(f"cache_reuse_ledger[{idx}] ({sid}): cached pages not verified in non-empty source pages_read")
            continue
        verified_pages_by_sid.setdefault(sid, set()).update(pgs_raw)
    return sum(len(v) for v in verified_pages_by_sid.values()), len(verified_pages_by_sid), verified_pages_by_sid, errors


def record_progress(
    project_root: Path,
    *,
    completed_unit: str | None = None,
    resolved_gap: str | None = None,
    sources_delta: int = 0,
    documents_delta: int = 0,
    pages_delta: int = 0,
    cached_sources_delta: int = 0,
    cached_pages_delta: int = 0,
    cached_reuse_entries: list[dict[str, Any]] | None = None,
    resolved_stale_sources: list[str] | None = None,
    resolve_all_stale_external: bool = False,
    release_reserved: bool = True,
    runtime_delta_sec: float = 0.0,
    context_tokens_delta: int = 0,
    tool_calls_delta: int = 0,
    external_queries_delta: int = 0,
    blocking_gap: str | None = None,
    expected_generation: int | None = None,
    reconcile_registry: bool = False,
    kb_rel: str = ".domain-kb",
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)
    with _state_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _, state = _load_research_state(project_root, kb_rel)
        if expected_generation is not None and int(state.get("checkpoint_generation", 1)) != int(expected_generation):
            raise ValueError(
                f"CHECKPOINT_GENERATION_CONFLICT: expected {expected_generation} != actual {state.get('checkpoint_generation')}"
            )
        live_fps = _current_source_fingerprints(project_root, kb_dir)
        reg_res, claims_res, load_errs = E.load_registry_and_claims(kb_dir, project_root=project_root)

        ledger = [dict(x) for x in (state.get("cache_reuse_ledger") or []) if isinstance(x, dict)]
        new_pages = 0
        new_srcs = 0
        if cached_reuse_entries:
            if reg_res is None or load_errs:
                raise ValueError(f"Cannot verify cached_reuse_entries without valid source-registry.json: {load_errs}")
            src_map_reg = reg_res["sources_by_id"]
            _, _, _, check_errs_old = _verify_cache_reuse_entries(ledger, src_map_reg, live_fps)
            if check_errs_old:
                ledger = [e for e in ledger if e.get("source_id") in src_map_reg]
            _, _, _, new_errs = _verify_cache_reuse_entries(cached_reuse_entries, src_map_reg, live_fps)
            if new_errs:
                raise ValueError("Invalid cached_reuse_entries: " + "; ".join(new_errs))
            for new_e in cached_reuse_entries:
                sid = str(new_e["source_id"]).strip()
                chash = str(new_e["content_hash"]).strip().lower()
                pgs = sorted(set(new_e["pages"]))
                merged = False
                for ex in ledger:
                    if ex.get("source_id") == sid and str(ex.get("content_hash") or "").lower() == chash:
                        ex["pages"] = sorted(set(ex.get("pages") or []) | set(pgs))
                        if new_e.get("from_run"):
                            ex["from_run"] = str(new_e["from_run"])
                        merged = True
                        break
                if not merged:
                    ledger.append(
                        {
                            "source_id": sid,
                            "content_hash": chash,
                            "pages": pgs,
                            "from_run": str(new_e.get("from_run") or state.get("run_id") or ""),
                        }
                    )
            new_pages, new_srcs, _, _ = _verify_cache_reuse_entries(ledger, src_map_reg, live_fps)
            state["cache_reuse_ledger"] = ledger

        usage = state["cumulative_budget_usage"]
        usage["sources_inspected"] += max(0, int(sources_delta))
        usage["documents_extracted"] += max(0, int(documents_delta))
        usage["pages_extracted"] += max(0, int(pages_delta))
        if cached_reuse_entries:
            usage["cached_sources_reused"] = int(new_srcs)
            usage["cached_pages_reused"] = int(new_pages)
        else:
            usage["cached_sources_reused"] = usage.get("cached_sources_reused", 0) + max(0, int(cached_sources_delta))
            usage["cached_pages_reused"] = usage.get("cached_pages_reused", 0) + max(0, int(cached_pages_delta))
        if release_reserved:
            usage["reserved_sources"] = max(0, usage.get("reserved_sources", 0) - max(0, int(sources_delta)))
            usage["reserved_documents"] = max(0, usage.get("reserved_documents", 0) - max(0, int(documents_delta)))
            usage["reserved_pages"] = max(0, usage.get("reserved_pages", 0) - max(0, int(pages_delta)))
        usage["runtime_seconds"] = round(float(usage["runtime_seconds"]) + max(0.0, float(runtime_delta_sec)), 2)
        usage["estimated_context_tokens_chars4"] += max(0, int(context_tokens_delta))
        usage["tool_calls"] += max(0, int(tool_calls_delta))
        usage["external_queries"] += max(0, int(external_queries_delta))

        if reconcile_registry and reg_res is not None:
            src_map_r = reg_res["sources_by_id"]
            if (not cached_reuse_entries) and reg_res.get("valid") and (state.get("cache_reuse_ledger") or []):
                claims_raw_pre = _read_claims_raw_map(kb_dir)
                req_pri_pre = {
                    str(x).strip()
                    for x in ((state.get("local_foundation") or {}).get("required_primary_source_ids") or [])
                    if str(x).strip()
                }
                core_pre = {str(x).strip() for x in (state.get("core_source_ids") or []) if str(x).strip()}
                inv_pre = dict(state.get("invalidated_sources") or {})
                old_fps_pre = dict(state.get("source_fingerprints") or {})
                inv_fp_pre = dict(state.get("invalidated_source_fingerprints") or {})
                cleaned_ledger: list[dict[str, Any]] = []
                pruned_ledger = False
                for ce in state.get("cache_reuse_ledger") or []:
                    if not isinstance(ce, dict):
                        cleaned_ledger.append(ce)
                        continue
                    csid = str(ce.get("source_id") or "").strip()
                    chash_e = str(ce.get("content_hash") or "").strip().lower()
                    csrc = src_map_r.get(csid)
                    clive = live_fps.get(csid, {})
                    reg_h = str(csrc.get("content_hash") or "").strip().lower() if csrc else ""
                    if (
                        csrc is not None
                        and reg_h
                        and chash_e != reg_h
                        and clive.get("live_file_exists") is not False
                        and ((not csrc.get("local_path")) or clive.get("live_hash") == reg_h)
                    ):
                        pruned_ledger = True
                        continue
                    if csrc is None:
                        still_ref_c = _is_removed_source_referenced(
                            csid,
                            old_fps_pre.get(csid) or inv_fp_pre.get(csid),
                            core_set=core_pre,
                            req_pri_set=req_pri_pre,
                            claims_raw=claims_raw_pre,
                            src_map_reg=src_map_r,
                        )
                        if not still_ref_c:
                            pruned_ledger = True
                            continue
                    cleaned_ledger.append(ce)
                if pruned_ledger:
                    state["cache_reuse_ledger"] = cleaned_ledger
            srcs = list(src_map_r.values())
            total_reg_pages = sum(len(s.get("pages_read") or []) for s in srcs)
            ver_c_pages, ver_c_srcs, _, _ = _verify_cache_reuse_entries(state.get("cache_reuse_ledger") or [], src_map_r, live_fps)
            if (not cached_reuse_entries) and reg_res.get("valid"):
                usage["cached_pages_reused"] = int(ver_c_pages)
                usage["cached_sources_reused"] = int(ver_c_srcs)
            covered_pages = usage["pages_extracted"] + ver_c_pages
            if total_reg_pages > covered_pages:
                usage["pages_extracted"] += total_reg_pages - covered_pages
            covered_srcs = usage["sources_inspected"] + ver_c_srcs
            if len(srcs) > covered_srcs:
                usage["sources_inspected"] += len(srcs) - covered_srcs

        usage["pages_read_total"] = int(usage.get("pages_extracted", 0)) + int(usage.get("cached_pages_reused", 0))

        if completed_unit:
            if completed_unit not in state["completed_units"]:
                state["completed_units"].append(completed_unit)
            if completed_unit in state["pending_units"]:
                state["pending_units"].remove(completed_unit)
        if blocking_gap and blocking_gap not in state["blocking_gaps"]:
            state["blocking_gaps"].append(blocking_gap)
        if resolved_gap:
            if resolved_gap in state["blocking_gaps"]:
                state["blocking_gaps"].remove(resolved_gap)
            for g in state.get("knowledge_gaps") or []:
                if isinstance(g, dict) and g.get("gap_id") == resolved_gap:
                    g["resolved"] = True
                    g["updated_utc"] = C.utc_now_iso()

        stale_ext_map = dict(state.get("stale_external_mappings") or {})
        exhausted_reasons = _eval_budget_exhaustion(usage, state["budget_policy"])
        state["budget_exhausted"] = bool(exhausted_reasons)
        state["budget_exhausted_reasons"] = exhausted_reasons

        # Detect source drift, maintain invalidated_sources/invalidated_claims, and only clear verified clean items (R1-24, R1-25)
        old_fps = dict(state.get("source_fingerprints") or {})
        inv_map = dict(state.get("invalidated_sources") or {})
        inv_drift_fp = dict(state.get("invalidated_source_fingerprints") or {})
        inv_claims_set = {str(x).strip() for x in (state.get("invalidated_claims") or []) if str(x).strip()}
        inv_claim_digests = {str(k): str(v) for k, v in (state.get("invalidated_claim_digests") or {}).items()}
        if reg_res is not None and not load_errs:
            elig_map = reg_res.get("eligibility_by_id", {})
            src_map_reg = reg_res.get("sources_by_id", {})
            claims_raw = _read_claims_raw_map(kb_dir)
            clm_summary_map = (
                {c["claim_id"]: c for c in claims_res.get("claims_summary", [])}
                if claims_res is not None
                else {}
            )
            unlinked_sup_set = set(reg_res.get("unlinked_supplementary_source_ids") or [])
            req_pri_set = {
                str(x).strip()
                for x in ((state.get("local_foundation") or {}).get("required_primary_source_ids") or [])
                if str(x).strip()
            }
            core_set = {str(x).strip() for x in (state.get("core_source_ids") or []) if str(x).strip()}

            newly_drifted: set[str] = set()
            all_tracked = sorted(set(old_fps.keys()) | set(live_fps.keys()))
            for sid in all_tracked:
                fp_old = old_fps.get(sid)
                fp_live = live_fps.get(sid)
                if fp_old is not None and fp_live is None:
                    still_ref = _is_removed_source_referenced(
                        sid,
                        fp_old,
                        core_set=core_set,
                        req_pri_set=req_pri_set,
                        claims_raw=claims_raw,
                        src_map_reg=src_map_reg,
                    )
                    is_unreferenced_supp = (not still_ref) and (fp_old.get("source_role") != "PRIMARY_USER_MATERIAL")
                    if (reconcile_registry and not still_ref) or (sources_delta > 0 and is_unreferenced_supp):
                        old_fps.pop(sid, None)
                        inv_map.pop(sid, None)
                        inv_drift_fp.pop(sid, None)
                    else:
                        inv_map[sid] = "removed_from_registry"
                        inv_drift_fp[sid] = fp_old
                        old_fps.pop(sid, None)
                        newly_drifted.add(sid)
                    continue

                if fp_old is not None and fp_live is not None:
                    hash_changed = bool(fp_live.get("content_hash") and fp_live.get("live_hash") != fp_live.get("content_hash"))
                    missing_live = fp_live.get("live_file_exists") is False
                    identity_drift = any(
                        bool(fp_old.get(k)) and fp_old.get(k) != fp_live.get(k)
                        for k in ("content_hash", "live_hash", "version", "local_path", "source_role", "source_origin")
                    )
                    was_sub_ok = (
                        fp_old.get("verification_status") in ("LOCAL_VERIFIED", "ONLINE_VERIFIED", "PARTIALLY_VERIFIED")
                        and fp_old.get("semantic_review_status") in ("PARTIALLY_REVIEWED", "REVIEWED", "CROSS_VERIFIED", "LEGACY_UNSPECIFIED")
                    )
                    now_sub_ok = bool(elig_map.get(sid, {}).get("substantive_eligible", False))
                    status_regressed = was_sub_ok and not now_sub_ok
                    if missing_live or hash_changed or identity_drift or status_regressed:
                        reason = (
                            "missing_local_file"
                            if missing_live
                            else ("content_hash_mismatch" if hash_changed else "source_metadata_or_status_drift")
                        )
                        if reconcile_registry and (not missing_live) and (not hash_changed) and now_sub_ok:
                            old_fps[sid] = fp_live
                            inv_map.pop(sid, None)
                            inv_drift_fp.pop(sid, None)
                        else:
                            inv_map[sid] = reason
                            inv_drift_fp[sid] = fp_live
                            old_fps.pop(sid, None)
                        newly_drifted.add(sid)

            if newly_drifted:
                for cid, clm in claims_raw.items():
                    ev_sids = {str(e.get("source_id") or "") for e in (clm.get("evidence") or []) if isinstance(e, dict)}
                    if not ev_sids and clm.get("source_ids"):
                        ev_sids = {str(s or "") for s in clm["source_ids"]}
                    decl_pri = {str(s or "") for s in (clm.get("primary_source_ids") or [])}
                    decl_sup = {str(s or "") for s in (clm.get("supplementary_source_ids") or [])}
                    if (ev_sids | decl_pri | decl_sup) & newly_drifted:
                        inv_claims_set.add(cid)
                        inv_claim_digests[cid] = _claim_digest(clm)
                aff_pri_topics: set[str] = set()
                aff_pri_ids: set[str] = set()
                for dsid in newly_drifted:
                    d_old = (state.get("source_fingerprints") or {}).get(dsid) or inv_drift_fp.get(dsid) or {}
                    d_live = src_map_reg.get(dsid, {})
                    if d_old.get("source_role") == "PRIMARY_USER_MATERIAL" or d_live.get("source_role") == "PRIMARY_USER_MATERIAL":
                        aff_pri_ids.add(dsid)
                        aff_pri_topics.update(_source_topics_folded(d_live, d_old, is_supplementary=False))
                if aff_pri_ids or aff_pri_topics:
                    for xsid, xrec in src_map_reg.items():
                        if not str(xrec.get("source_role") or "").startswith("SUPPLEMENTARY_"):
                            continue
                        x_pri = {str(x).strip() for x in (xrec.get("primary_source_ids") or []) if str(x).strip()}
                        x_topics = _source_topics_folded(xrec, is_supplementary=True)
                        if (x_pri & aff_pri_ids) or E._topic_overlaps_any(x_topics, aff_pri_topics):
                            stale_ext_map[xsid] = "affected_by_primary_material_change"

            for sid, fp_live in live_fps.items():
                hash_ok = (not fp_live.get("content_hash")) or (fp_live.get("live_hash") == fp_live.get("content_hash"))
                clean_ok = (
                    fp_live.get("live_file_exists") is not False
                    and hash_ok
                    and elig_map.get(sid, {}).get("substantive_eligible", False)
                )
                if sid in inv_map:
                    prev_inv_fp = inv_drift_fp.get(sid)
                    fp_changed_since_inv = (prev_inv_fp is None) or (fp_live != prev_inv_fp)
                    explicit_reverify = reconcile_registry or (sources_delta > 0) or fp_changed_since_inv
                    if clean_ok and explicit_reverify and sid not in newly_drifted:
                        inv_map.pop(sid, None)
                        inv_drift_fp.pop(sid, None)
                        old_fps[sid] = fp_live
                    else:
                        old_fps.pop(sid, None)
                elif clean_ok:
                    old_fps[sid] = fp_live
                else:
                    old_fps.pop(sid, None)

            for sid in list(old_fps.keys()):
                if sid not in live_fps:
                    old_fps.pop(sid, None)

            for sid in list(inv_map.keys()):
                if sid not in live_fps and inv_map.get(sid) == "removed_from_registry":
                    still_ref = _is_removed_source_referenced(
                        sid,
                        inv_drift_fp.get(sid),
                        core_set=core_set,
                        req_pri_set=req_pri_set,
                        claims_raw=claims_raw,
                        src_map_reg=src_map_reg,
                    )
                    if reconcile_registry and not still_ref:
                        inv_map.pop(sid, None)
                        inv_drift_fp.pop(sid, None)

            inv_pri_topics: set[str] = set()
            for isid in inv_map:
                irec = src_map_reg.get(isid, {})
                idrift = inv_drift_fp.get(isid) or {}
                if irec.get("source_role") == "PRIMARY_USER_MATERIAL" or idrift.get("source_role") == "PRIMARY_USER_MATERIAL":
                    inv_pri_topics.update(_source_topics_folded(irec, idrift, is_supplementary=False))

            def _can_clear_stale_ext(rsid_chk: str) -> bool:
                if not (reg_res.get("valid") and (claims_res is None or claims_res.get("valid"))):
                    return False
                if rsid_chk not in src_map_reg:
                    return True
                if rsid_chk in unlinked_sup_set:
                    return False
                srec_chk = src_map_reg[rsid_chk]
                fp_chk = live_fps.get(rsid_chk, {})
                if fp_chk.get("live_file_exists") is False:
                    return False
                if fp_chk.get("content_hash") and fp_chk.get("live_hash") != fp_chk.get("content_hash"):
                    return False
                linked_pris = {str(x).strip() for x in (srec_chk.get("primary_source_ids") or []) if str(x).strip()}
                if linked_pris & set(inv_map.keys()):
                    return False
                s_topics_chk = _source_topics_folded(srec_chk, is_supplementary=True)
                if E._topic_overlaps_any(s_topics_chk, inv_pri_topics):
                    return False
                return True

            if resolve_all_stale_external:
                for xsid in list(stale_ext_map.keys()):
                    if _can_clear_stale_ext(xsid):
                        stale_ext_map.pop(xsid, None)
            elif resolved_stale_sources:
                for rsid in resolved_stale_sources:
                    rsid_s = str(rsid).strip()
                    if rsid_s and _can_clear_stale_ext(rsid_s):
                        stale_ext_map.pop(rsid_s, None)

            for cid in sorted(list(inv_claims_set)):
                clm = claims_raw.get(cid)
                if clm is None:
                    inv_claims_set.discard(cid)
                    inv_claim_digests.pop(cid, None)
                    continue
                if _claim_reverification_ok(
                    cid,
                    clm,
                    clean_sids=set(old_fps.keys()),
                    inv_sids=set(inv_map.keys()),
                    stale_ext_sids=set(stale_ext_map.keys()),
                    live_fps=live_fps,
                    claims_res=claims_res,
                    clm_summary_map=clm_summary_map,
                    prev_digest=inv_claim_digests.get(cid),
                ):
                    inv_claims_set.discard(cid)
                    inv_claim_digests.pop(cid, None)

            state["source_fingerprints"] = old_fps
            state["invalidated_sources"] = inv_map
            state["invalidated_source_fingerprints"] = inv_drift_fp
            state["invalidated_claims"] = sorted(inv_claims_set)
            state["invalidated_claim_digests"] = inv_claim_digests
        state["stale_external_mappings"] = stale_ext_map
        state["checkpoint_generation"] = int(state.get("checkpoint_generation", 1)) + 1
        state["updated_utc"] = C.utc_now_iso()
        C.atomic_write_json(kb_dir / "research-state.json", state, project_root=project_root)
        return state


def upgrade_depth(
    project_root: Path,
    *,
    target_depth: str,
    add_core_sources: list[str] | None = None,
    add_rqs: list[str] | None = None,
    add_topics: list[str] | None = None,
    add_required_primary_topics: list[str] | None = None,
    add_topic_aliases: dict[str, list[str]] | None = None,
    kb_rel: str = ".domain-kb",
    allow_unexcluded: bool = False,
) -> dict[str, Any]:
    """Incrementally upgrade depth while preserving primary authority & invalidating drifted/stale mappings (R2-14, R2-16)."""
    if target_depth not in C.RESEARCH_DEPTH_MODES:
        raise ValueError(f"Invalid target depth: {target_depth}")
    parsed_add_aliases = E.normalize_topic_aliases(add_topic_aliases)
    GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
    kb_dir = C.resolve_kb_dir(project_root, kb_rel, allow_missing=False, allow_subdirs=False)

    with _state_lock(kb_dir, project_root):
        GP.assert_kb_write_allowed(project_root, kb_rel, allow_unexcluded=allow_unexcluded)
        _, state = _load_research_state(project_root, kb_rel)
        reg_res, claims_res, load_errs = E.load_registry_and_claims(kb_dir, project_root=project_root, plan_state=state)
        old_fps = state.get("source_fingerprints", {})
        live_fps = _current_source_fingerprints(project_root, kb_dir)

        reused_sources: list[str] = []
        invalidated_sources: list[str] = []
        invalidated_reasons: dict[str, str] = {}
        elig_map = reg_res["eligibility_by_id"] if reg_res is not None else {}
        src_map = reg_res["sources_by_id"] if reg_res is not None else {}
        prev_inv_fps = state.get("invalidated_source_fingerprints") or {}

        all_sids = sorted(set(old_fps.keys()) | set(live_fps.keys()) | set((state.get("invalidated_sources") or {}).keys()))
        for sid in all_sids:
            fp_old = old_fps.get(sid)
            fp_live = live_fps.get(sid)
            if fp_live is None:
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = "removed_from_registry"
                continue
            if fp_live.get("live_file_exists") is False:
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = "missing_local_file"
                continue
            if fp_old is None:
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = "uncheckpointed_new_source"
                continue
            hash_changed = bool(fp_live.get("content_hash") and fp_live.get("live_hash") != fp_live.get("content_hash"))
            meta_drift = any(
                fp_old.get(k) != fp_live.get(k)
                for k in ("content_hash", "live_hash", "version", "verification_status", "extraction_status", "semantic_review_status")
            ) or any(
                (k in fp_old) and fp_old.get(k) != fp_live.get(k)
                for k in ("source_role", "source_origin")
            )
            elig = elig_map.get(sid)
            if hash_changed:
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = "content_hash_mismatch"
            elif meta_drift:
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = "source_metadata_or_status_drift"
            elif not elig or not elig.get("substantive_eligible"):
                invalidated_sources.append(sid)
                invalidated_reasons[sid] = f"ineligible_depth:{elig.get('effective_depth', 'NONE') if elig else 'MISSING'}"
            else:
                reused_sources.append(sid)

        # Invalidate external supplementary mappings when PRIMARY_USER_MATERIAL sources change or new local primary sources appear
        affected_pri_ids: set[str] = set()
        affected_pri_topics: set[str] = set()
        for sid in invalidated_sources:
            fp_ref = old_fps.get(sid) or prev_inv_fps.get(sid) or {}
            old_role = fp_ref.get("source_role")
            live_role = (live_fps.get(sid) or {}).get("source_role") or src_map.get(sid, {}).get("source_role")
            if old_role == "PRIMARY_USER_MATERIAL" or live_role == "PRIMARY_USER_MATERIAL":
                affected_pri_ids.add(sid)
                affected_pri_topics.update(_source_topics_folded(src_map.get(sid), fp_ref, is_supplementary=False))
        stale_ext_mappings = dict(state.get("stale_external_mappings") or {})
        if affected_pri_ids or affected_pri_topics:
            for sid, srec in src_map.items():
                if not str(srec.get("source_role") or "").startswith("SUPPLEMENTARY_"):
                    continue
                s_pri_ids = {str(x).strip() for x in (srec.get("primary_source_ids") or []) if str(x).strip()}
                s_topics = _source_topics_folded(srec, is_supplementary=True)
                if (s_pri_ids & affected_pri_ids) or E._topic_overlaps_any(s_topics, affected_pri_topics):
                    stale_ext_mappings[sid] = "affected_by_primary_material_change"
        stale_ext_set = set(stale_ext_mappings.keys())

        invalidated_claims: list[str] = []
        reused_claims: list[str] = []
        prev_inv_claims = {str(x).strip() for x in (state.get("invalidated_claims") or []) if str(x).strip()}
        prev_inv_digs = {str(k): str(v) for k, v in (state.get("invalidated_claim_digests") or {}).items()}
        claims_path = kb_dir / "claims.json"
        if claims_path.is_file() and not C.is_reparse_point(claims_path):
            try:
                cdata = json.loads(claims_path.read_text(encoding="utf-8"))
                invalid_set = set(invalidated_sources)
                reused_set_pre = set(reused_sources)
                clm_summary_map = (
                    {c["claim_id"]: c for c in claims_res.get("claims_summary", [])}
                    if claims_res is not None
                    else {}
                )
                for clm in cdata.get("claims", []):
                    if not isinstance(clm, dict):
                        continue
                    cid = str(clm.get("claim_id") or "")
                    ev_list = list(clm.get("evidence") or [])
                    ev_sids = {str(e.get("source_id") or "") for e in ev_list if isinstance(e, dict)}
                    if not ev_sids and clm.get("source_ids"):
                        ev_sids = {str(s or "") for s in clm["source_ids"]}
                    decl_pri = {str(s or "") for s in (clm.get("primary_source_ids") or [])}
                    decl_sup = {str(s or "") for s in (clm.get("supplementary_source_ids") or [])}
                    all_c_refs = {s for s in (ev_sids | decl_pri | decl_sup) if s}
                    bad_hash = False
                    for e in ev_list:
                        if isinstance(e, dict):
                            sid = str(e.get("source_id") or "")
                            eh = str(e.get("source_content_hash") or "").lower()
                            lh = live_fps.get(sid, {}).get("live_hash", "")
                            if (eh and lh and eh != lh) or lh == "__MISSING__":
                                bad_hash = True
                    not_eligible_clm = cid in clm_summary_map and not clm_summary_map[cid].get("eligible", False)
                    affected_by_stale_ext = bool(
                        (all_c_refs & stale_ext_set) or (decl_pri & affected_pri_ids)
                    )
                    was_previously_invalidated = cid in prev_inv_claims
                    reverified_ok = (
                        _claim_reverification_ok(
                            cid,
                            clm,
                            clean_sids=reused_set_pre,
                            inv_sids=invalid_set,
                            stale_ext_sids=stale_ext_set,
                            live_fps=live_fps,
                            claims_res=claims_res,
                            clm_summary_map=clm_summary_map,
                            prev_digest=prev_inv_digs.get(cid),
                        )
                        if was_previously_invalidated
                        else True
                    )
                    if (
                        bad_hash
                        or (all_c_refs & invalid_set)
                        or not ev_sids
                        or not_eligible_clm
                        or affected_by_stale_ext
                        or (was_previously_invalidated and not reverified_ok)
                        or (claims_res is not None and not claims_res.get("valid"))
                    ):
                        invalidated_claims.append(cid)
                    else:
                        reused_claims.append(cid)
            except (OSError, json.JSONDecodeError):
                load_errs.append("Corrupt claims.json during upgrade")

        # Abort atomically BEFORE mutating checkpoint state if registry/claims failed to load (R3-04)
        if load_errs:
            return {
                "status": "UPGRADE_BLOCKED",
                "target_depth": state.get("requested_depth", target_depth),
                "reused_sources": sorted(reused_sources),
                "invalidated_sources": sorted(invalidated_sources),
                "invalidated_reasons": invalidated_reasons,
                "stale_external_mappings": stale_ext_mappings,
                "reused_claims": sorted(reused_claims),
                "invalidated_claims": sorted(invalidated_claims),
                "load_errors": load_errs,
            }

        # Merge scope additions cleanly and re-open invalidated units
        topics = list(state.get("required_core_topics") or [])
        for t in add_topics or []:
            ts = t.strip()
            if ts and ts not in topics:
                topics.append(ts)
                if ts not in state["pending_units"]:
                    state["pending_units"].append(ts)
        rqs = list(state.get("research_questions") or [])
        for q in add_rqs or []:
            qs = q.strip()
            if qs and qs not in rqs:
                rqs.append(qs)
                if qs not in state["pending_units"]:
                    state["pending_units"].append(qs)
        csids = list(state.get("core_source_ids") or [])
        for s in add_core_sources or []:
            ss = s.strip()
            if ss and ss not in csids:
                csids.append(ss)
        lf_blk = state.setdefault("local_foundation", {})
        cur_req_pri = list(lf_blk.get("required_primary_topics") or [])
        if add_required_primary_topics:
            for pt in add_required_primary_topics:
                pts = pt.strip()
                if pts and pts not in cur_req_pri:
                    cur_req_pri.append(pts)
            lf_blk["required_primary_topics"] = cur_req_pri
        merged_aliases = E.normalize_topic_aliases(lf_blk.get("topic_aliases"))
        if parsed_add_aliases:
            for k, vals in parsed_add_aliases.items():
                existing_k = next((ek for ek in merged_aliases if E._norm_topic(ek) == E._norm_topic(k)), k)
                merged_aliases.setdefault(existing_k, [])
                seen_a = {E._norm_topic(x) for x in merged_aliases[existing_k]}
                for a in vals:
                    an = E._norm_topic(a)
                    if an and an not in seen_a:
                        seen_a.add(an)
                        merged_aliases[existing_k].append(a)
            merged_aliases = E.normalize_topic_aliases(merged_aliases)
        alias_errs = E.validate_topic_aliases_for_required_topics(cur_req_pri, merged_aliases)
        if alias_errs:
            raise ValueError("; ".join(alias_errs))
        if merged_aliases:
            lf_blk["topic_aliases"] = merged_aliases

        # Preserve explicit user budget overrides across depth upgrades and re-evaluate cumulative usage! (R2-16)
        old_bpol = state["budget_policy"]
        overrides = set(old_bpol.get("user_override_limits") or [])
        new_bpol = json.loads(json.dumps(DEFAULT_BUDGETS[target_depth]))
        for grp in ("enforced_limits", "cooperative_deadline", "estimated_limits", "agent_managed_limits"):
            for k, old_v in old_bpol.get(grp, {}).items():
                if k in overrides:
                    new_bpol[grp][k] = old_v
        new_bpol["user_override_limits"] = sorted(overrides)

        # Preserve verified cache ledger entries ONLY for cleanly reused sources (never auto-promote supplementary sources)
        reused_set = set(reused_sources)
        pruned_ledger = [
            e for e in (state.get("cache_reuse_ledger") or [])
            if isinstance(e, dict) and e.get("source_id") in reused_set
        ]
        state["cache_reuse_ledger"] = pruned_ledger
        up_c_pages, up_c_srcs, _, _ = _verify_cache_reuse_entries(pruned_ledger, src_map, live_fps)
        state["cumulative_budget_usage"]["cached_pages_reused"] = int(up_c_pages)
        state["cumulative_budget_usage"]["cached_sources_reused"] = int(up_c_srcs)
        state["cumulative_budget_usage"]["pages_read_total"] = int(state["cumulative_budget_usage"].get("pages_extracted", 0)) + int(up_c_pages)
        state["stale_external_mappings"] = stale_ext_mappings
        state["requested_depth"] = target_depth
        state["required_core_topics"] = topics
        state["research_questions"] = rqs
        state["core_source_ids"] = csids
        state["scope_digest"] = _compute_scope_digest(topics, rqs, csids, list(state.get("operating_modes") or []))
        state["local_foundation_digest"] = _compute_local_foundation_digest(state.get("local_foundation") or {})
        state["budget_policy"] = new_bpol
        exhausted_reasons = _eval_budget_exhaustion(state["cumulative_budget_usage"], new_bpol)
        state["budget_exhausted"] = bool(exhausted_reasons)
        state["budget_exhausted_reasons"] = exhausted_reasons
        state["invalidated_sources"] = invalidated_reasons
        state["invalidated_source_fingerprints"] = {
            sid: (live_fps[sid] if sid in live_fps else old_fps[sid])
            for sid in invalidated_sources
            if (sid in live_fps or sid in old_fps)
        }
        prev_inv_digs = dict(state.get("invalidated_claim_digests") or {})
        claims_raw_up = _read_claims_raw_map(kb_dir)
        state["invalidated_claims"] = sorted(invalidated_claims)
        state["invalidated_claim_digests"] = {
            cid: (prev_inv_digs[cid] if cid in prev_inv_digs else _claim_digest(claims_raw_up[cid]))
            for cid in invalidated_claims
            if (cid in prev_inv_digs or cid in claims_raw_up)
        }
        # Retain fingerprints ONLY for cleanly reused sources (R3-04)
        state["source_fingerprints"] = {sid: live_fps[sid] for sid in reused_sources if sid in live_fps}
        state["checkpoint_generation"] = int(state.get("checkpoint_generation", 1)) + 1
        state["updated_utc"] = C.utc_now_iso()
        C.atomic_write_json(kb_dir / "research-state.json", state, project_root=project_root)

        return {
            "status": "UPGRADED",
            "target_depth": target_depth,
            "reused_sources": sorted(reused_sources),
            "invalidated_sources": sorted(invalidated_sources),
            "invalidated_reasons": invalidated_reasons,
            "stale_external_mappings": stale_ext_mappings,
            "reused_claims": sorted(reused_claims),
            "invalidated_claims": sorted(invalidated_claims),
            "load_errors": load_errs,
        }


def validate_depth_completion(project_root: Path, *, kb_rel: str = ".domain-kb") -> dict[str, Any]:
    """Fail-closed completion verification enforcing Local-First authority and Findings 01-04 & LF-01..LF-05."""
    kb_dir, state = _load_research_state(project_root, kb_rel)
    depth = str(state.get("requested_depth") or "STANDARD")
    reg_res, claims_res, load_errs = E.load_registry_and_claims(kb_dir, project_root=project_root, plan_state=state)
    git_priv = GP.inspect_git_privacy(project_root, kb_rel)
    blockers: list[str] = list(load_errs)
    warnings: list[str] = []

    if not git_priv["safe_to_write_kb"] and git_priv["is_git_repo"]:
        blockers.append(f"Git privacy not safe: {git_priv['status']}")
    if state.get("budget_exhausted"):
        blockers.append(f"BUDGET_EXHAUSTED: {', '.join(state.get('budget_exhausted_reasons', []))}")
    if state.get("pending_units"):
        blockers.append(f"Pending units remain: {', '.join(state['pending_units'])}")
    if state.get("blocking_gaps"):
        blockers.append(f"Unresolved blocking gaps remain: {', '.join(state['blocking_gaps'])}")
    for g in state.get("knowledge_gaps") or []:
        if isinstance(g, dict) and not g.get("resolved", False):
            if g.get("gap_type") == "SAFETY_CRITICAL_GAP" or g.get("blocking", False):
                blockers.append(f"Unresolved knowledge gap ({g.get('gap_type')}): {g.get('gap_id')} - {g.get('topic')}")
    if state.get("stale_external_mappings"):
        blockers.append(
            f"Unreassessed stale external mappings remain: {', '.join(sorted(state['stale_external_mappings']))}"
        )
    if reg_res is None:
        blockers.append("Missing source-registry.json")
        return {
            "depth": depth,
            "completion_status": f"{depth}_INCOMPLETE",
            "ready": False,
            "blockers": blockers,
            "warnings": warnings,
            "missing_required_primary_topics": list((state.get("local_foundation") or {}).get("required_primary_topics") or []),
        }

    for rw in reg_res.get("warnings") or []:
        if any(
            tag in rw
            for tag in ("OFF_TOPIC_EXTERNAL_DRIFT", "UNRESOLVED_GAP_ID", "GAP_TOPIC_MISMATCH", "OFF_SCOPE_GAP_LINK", "SAFETY_OVERRIDE_REQUIRED")
        ):
            if rw not in warnings:
                warnings.append(rw)
    if claims_res is not None:
        for cw in claims_res.get("warnings") or []:
            if any(tag in cw for tag in ("UNRESOLVED_GAP_ID", "off-topic", "completion coverage")):
                if cw not in warnings:
                    warnings.append(cw)

    subs = set(reg_res["substantive_verified_source_ids"])
    unlinked_sup_set = set(reg_res.get("unlinked_supplementary_source_ids") or [])
    completion_subs = subs - unlinked_sup_set
    src_map = reg_res["sources_by_id"]
    elig_map = reg_res["eligibility_by_id"]
    core_ids = state.get("core_source_ids") or []
    rqs = state.get("research_questions") or []
    core_topics = state.get("required_core_topics") or []
    usage = state.get("cumulative_budget_usage", {})
    live_fps = _current_source_fingerprints(project_root, kb_dir)

    # Finding 04: Reconcile budget & cache reuse strictly against verified source identities, hashes, and page ranges
    verified_cached_pages, verified_cached_sources, verified_pages_by_sid, cache_errs = _verify_cache_reuse_entries(
        state.get("cache_reuse_ledger") or [], src_map, live_fps
    )
    blockers.extend(cache_errs)
    raw_cached_pages = int(usage.get("cached_pages_reused", 0))
    raw_cached_sources = int(usage.get("cached_sources_reused", 0))
    if raw_cached_pages > verified_cached_pages:
        blockers.append(
            f"Unverifiable cache accounting: cached_pages_reused ({raw_cached_pages}) > verified cache_reuse_ledger pages ({verified_cached_pages})"
        )
    if raw_cached_sources > verified_cached_sources:
        blockers.append(
            f"Unverifiable cache accounting: cached_sources_reused ({raw_cached_sources}) > verified cache_reuse_ledger sources ({verified_cached_sources})"
        )

    reviewed_pages_sum = sum(
        len(s.get("pages_read") or [])
        for s in src_map.values()
        if s.get("semantic_review_status") in ("REVIEWED", "PARTIALLY_REVIEWED", "CROSS_VERIFIED")
    )
    accounted_pages = int(usage.get("pages_extracted", 0)) + verified_cached_pages
    if reviewed_pages_sum > 0 and accounted_pages < reviewed_pages_sum:
        blockers.append(
            f"Budget telemetry unreconciled: accounted_pages ({accounted_pages}) < reviewed_pages_sum ({reviewed_pages_sum})"
        )
    uncached_reviewed_pages = sum(
        len({p for p in (s.get("pages_read") or []) if type(p) is int} - verified_pages_by_sid.get(sid, set()))
        for sid, s in src_map.items()
        if s.get("semantic_review_status") in ("REVIEWED", "PARTIALLY_REVIEWED", "CROSS_VERIFIED")
    )
    if uncached_reviewed_pages > int(usage.get("pages_extracted", 0)):
        blockers.append(
            f"Budget telemetry unreconciled: pages_extracted ({int(usage.get('pages_extracted', 0))}) < uncached_reviewed_pages ({uncached_reviewed_pages})"
        )
    reviewed_paginated_sources = sum(
        1
        for s in src_map.values()
        if E.is_paginated_source(s)
        and (s.get("pages_read") or [])
        and s.get("semantic_review_status") in ("REVIEWED", "PARTIALLY_REVIEWED", "CROSS_VERIFIED")
    )
    accounted_sources = int(usage.get("sources_inspected", 0)) + verified_cached_sources
    if reviewed_paginated_sources > 0 and accounted_sources < reviewed_paginated_sources:
        blockers.append(
            f"Budget source telemetry unreconciled: accounted_sources ({accounted_sources}) < reviewed_paginated_sources ({reviewed_paginated_sources})"
        )
    uncached_reviewed_paginated_sources = sum(
        1
        for sid, s in src_map.items()
        if E.is_paginated_source(s)
        and ({p for p in (s.get("pages_read") or []) if type(p) is int} - verified_pages_by_sid.get(sid, set()))
        and s.get("semantic_review_status") in ("REVIEWED", "PARTIALLY_REVIEWED", "CROSS_VERIFIED")
    )
    if uncached_reviewed_paginated_sources > int(usage.get("sources_inspected", 0)):
        blockers.append(
            f"Budget source telemetry unreconciled: sources_inspected ({int(usage.get('sources_inspected', 0))}) < uncached_reviewed_paginated_sources ({uncached_reviewed_paginated_sources})"
        )

    if state.get("invalidated_sources"):
        blockers.append(
            f"Unresolved invalidated sources remain: {', '.join(sorted(state['invalidated_sources']))}"
        )
    if state.get("invalidated_claims"):
        blockers.append(
            f"Unresolved invalidated claims require re-verification or removal: {', '.join(sorted(str(c) for c in state['invalidated_claims']))}"
        )

    # Verify local source files actually exist and match hash on disk, and catch unreconciled checkpoint drift (R2-10)
    for sid, s in src_map.items():
        if s.get("local_path"):
            fp = live_fps.get(sid, {})
            if fp.get("live_file_exists") is False:
                blockers.append(f"Missing live local file for source {sid}: {s.get('local_path')}")
    for sid, fp_old in sorted((state.get("source_fingerprints") or {}).items()):
        if not isinstance(fp_old, dict):
            continue
        fp_live = live_fps.get(sid)
        if fp_live is None:
            blockers.append(
                f"Unreconciled source drift detected since checkpoint: '{sid}' removed from source-registry.json (run record-progress or upgrade-depth)"
            )
            continue
        if fp_live.get("live_file_exists") is False:
            blockers.append(
                f"Unreconciled source drift detected since checkpoint: '{sid}' local file is missing (run record-progress or upgrade-depth)"
            )
            continue
        hash_changed = bool(fp_live.get("content_hash") and fp_live.get("live_hash") != fp_live.get("content_hash"))
        identity_drift = any(
            bool(fp_old.get(k)) and fp_old.get(k) != fp_live.get(k)
            for k in ("content_hash", "live_hash", "version", "local_path", "source_role", "source_origin")
        )
        if hash_changed or identity_drift:
            blockers.append(
                f"Unreconciled source drift detected since checkpoint for '{sid}' (run record-progress or upgrade-depth)"
            )

    # Local-First Primary Material Gate (external sources never compensate for missing/unread required primary material)
    lf = state.get("local_foundation") or {}
    req_pri_ids = [str(x).strip() for x in (lf.get("required_primary_source_ids") or []) if str(x).strip()]
    pri_found_ids = reg_res.get("primary_source_ids") or []
    if not pri_found_ids and not lf.get("no_primary_materials_disclosed", False) and (lf.get("primary_source_ids") or req_pri_ids):
        blockers.append("Missing required PRIMARY_USER_MATERIAL sources; disclose absence explicitly if no local foundation exists")
    for psid in req_pri_ids:
        if psid not in src_map:
            blockers.append(f"Required primary source missing from registry: {psid}")
            continue
        psrc = src_map[psid]
        if psrc.get("source_role") != "PRIMARY_USER_MATERIAL":
            blockers.append(f"Required primary source {psid} does not have source_role=PRIMARY_USER_MATERIAL")
            continue
        ped = elig_map.get(psid, {}).get("effective_depth", "UNKNOWN")
        pvstat = str(psrc.get("verification_status") or "")
        if depth == "QUICK":
            if _is_quick_hard_ineligible(psrc, elig_map.get(psid)):
                blockers.append(
                    f"Required primary source {psid} is ineligible/retracted/rejected/unreviewed "
                    f"(stage={psrc.get('publication_stage')}, status={pvstat}, effective_depth={ped})"
                )
        elif depth == "STANDARD":
            if psid not in subs:
                blockers.append(f"Required primary source {psid} not substantively reviewed (effective_depth={ped})")
        else:
            p_sem = str(psrc.get("semantic_review_status") or "")
            if psid not in subs:
                blockers.append(f"Required primary source {psid} not substantively reviewed for DEEP (effective_depth={ped})")
            elif ped != "FULL_REVIEWED" or p_sem not in ("REVIEWED", "CROSS_VERIFIED"):
                blockers.append(
                    f"Required primary source {psid} requires FULL_REVIEWED + REVIEWED/CROSS_VERIFIED for DEEP (got depth={ped}, sem={p_sem})"
                )
            elif E.is_paginated_source(psrc):
                ptp = psrc.get("total_pages")
                pcov = {p for p in (psrc.get("pages_read") or []) if type(p) is int and type(ptp) is int and 1 <= p <= ptp}
                if type(ptp) is not int or ptp <= 0 or len(pcov) < ptp:
                    blockers.append(f"Required paginated primary source {psid} requires all {ptp} pages read for DEEP ({len(pcov)}/{ptp})")

    pri_reviewed_cnt = sum(1 for psid in pri_found_ids if psid in subs)
    req_pri_topics = [str(t).strip() for t in (lf.get("required_primary_topics") or []) if str(t).strip()]
    valid_pri_ids = [psid for psid in pri_found_ids if psid in src_map and E.is_valid_primary_source(src_map[psid])]
    if depth == "QUICK":
        eligible_pri_ids = [
            psid
            for psid in valid_pri_ids
            if not _is_quick_hard_ineligible(src_map[psid], elig_map.get(psid))
        ]
    elif depth == "STANDARD":
        eligible_pri_ids = [psid for psid in valid_pri_ids if psid in subs]
    else:
        eligible_pri_ids = []
        for psid in valid_pri_ids:
            if psid not in subs:
                continue
            psrc = src_map[psid]
            ped = elig_map.get(psid, {}).get("effective_depth", "UNKNOWN")
            if ped != "FULL_REVIEWED" or str(psrc.get("semantic_review_status") or "") not in ("REVIEWED", "CROSS_VERIFIED"):
                continue
            if E.is_paginated_source(psrc):
                ptp = psrc.get("total_pages")
                pcov = {p for p in (psrc.get("pages_read") or []) if type(p) is int and type(ptp) is int and 1 <= p <= ptp}
                if type(ptp) is not int or ptp <= 0 or len(pcov) < ptp:
                    continue
            eligible_pri_ids.append(psid)

    eligible_pri_set = set(eligible_pri_ids)

    eligible_pri_claims: list[dict[str, Any]] = []
    if claims_res is not None and claims_res.get("valid", False):
        for clm in claims_res.get("claims_summary", []):
            if (
                clm.get("eligible")
                and clm.get("completion_eligible", False)
                and not clm.get("is_duplicate_evidence")
                and clm.get("claim_category") in E.SUBSTANTIVE_CLAIM_CATEGORIES
                and clm.get("claim_type") in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT", "INFERENCE")
                and (set(clm.get("supporting_source_ids") or []) & eligible_pri_set)
            ):
                eligible_pri_claims.append(clm)

    topic_aliases: dict[str, list[str]] = {}
    try:
        topic_aliases = E.normalize_topic_aliases(lf.get("topic_aliases"))
    except ValueError as exc:
        blockers.append(str(exc))
    else:
        alias_errs = E.validate_topic_aliases_for_required_topics(req_pri_topics, topic_aliases)
        if alias_errs:
            blockers.extend(alias_errs)
            topic_aliases = {}

    covered_req_topics: list[str] = []
    missing_req_topics: list[str] = []
    req_topic_coverage: dict[str, dict[str, Any]] = {}
    for topic in req_pri_topics:
        matched_sources: list[str] = []
        for psid in eligible_pri_ids:
            rel_ts = [str(st).strip() for st in (src_map[psid].get("relevant_topics") or []) if str(st).strip()]
            if E.explicit_topic_list_matches(topic, rel_ts, topic_aliases):
                matched_sources.append(psid)
        matched_source_set = set(matched_sources)
        matched_claims: list[str] = []
        for clm in eligible_pri_claims:
            if not (set(clm.get("supporting_source_ids") or []) & matched_source_set):
                continue
            cid_c = str(clm.get("claim_id") or "")
            explicit_topics = [
                str(x).strip()
                for x in (clm.get("supported_local_topics") or [])
                if str(x).strip()
            ]
            if explicit_topics:
                is_topic_match = E.explicit_topic_list_matches(topic, explicit_topics, topic_aliases)
            else:
                claim_text = str(clm.get("claim_text") or "").strip()
                is_topic_match = E.claim_text_matches_topic_one_way(topic, claim_text, topic_aliases)
            if is_topic_match:
                matched_claims.append(cid_c)
        if depth == "QUICK":
            is_cov = bool(matched_sources)
        else:
            is_cov = bool(matched_sources) and bool(matched_claims)
        req_topic_coverage[topic] = {
            "covered": is_cov,
            "primary_source_ids": matched_sources,
            "primary_claim_ids": matched_claims,
        }
        if is_cov:
            covered_req_topics.append(topic)
        else:
            missing_req_topics.append(topic)

    if missing_req_topics:
        blockers.append(f"Missing eligible primary evidence for required primary topic(s): {', '.join(missing_req_topics)}")

    primary_coverage = {
        "primary_source_count": len(pri_found_ids),
        "primary_substantive_reviewed_count": pri_reviewed_cnt,
        "required_primary_source_ids": req_pri_ids,
        "required_primary_topics": req_pri_topics,
        "covered_required_primary_topics": covered_req_topics,
        "missing_required_primary_topics": missing_req_topics,
        "required_primary_topic_coverage": req_topic_coverage,
        "local_only_mode": bool(lf.get("local_only_mode", False)),
    }
    if topic_aliases:
        primary_coverage["topic_aliases"] = topic_aliases

    full_text_unavail = any(
        s.get("access_status") == "FULL_TEXT_UNAVAILABLE" or s.get("verification_status") == "UNAVAILABLE"
        for sid, s in src_map.items()
        if (not core_ids or sid in core_ids)
    )

    if depth == "QUICK":
        if not core_topics:
            blockers.append("QUICK requires non-empty required_core_topics")
        linked_non_rejected = [
            sid
            for sid, s in src_map.items()
            if sid not in unlinked_sup_set and not _is_quick_hard_ineligible(s, elig_map.get(sid))
        ]
        if reg_res["source_count"] == 0 or not linked_non_rejected:
            blockers.append("QUICK requires at least 1 linked non-rejected source")
        if not reg_res["valid"]:
            blockers.extend(reg_res["errors"])
        if claims_res is not None:
            if not claims_res["valid"]:
                blockers.extend(claims_res["errors"])
            elif (
                claims_res.get("distinct_supported_substantive_claim_count", 0) > 0
                and claims_res.get("distinct_completion_eligible_substantive_claim_count", 0) == 0
            ):
                blockers.append("QUICK claims rely solely on unlinked/off-topic supplementary sources")
        st = "QUICK_COMPLETE" if not blockers else "QUICK_INCOMPLETE"
        return {
            "depth": depth,
            "completion_status": st,
            "ready": not blockers,
            "blockers": blockers,
            "warnings": warnings,
            "primary_coverage": primary_coverage,
            "missing_required_primary_topics": missing_req_topics,
            "verified_cached_pages": verified_cached_pages,
            "verified_cached_sources": verified_cached_sources,
        }

    if depth == "STANDARD":
        if not core_topics:
            blockers.append("STANDARD requires non-empty required_core_topics")
        if not completion_subs:
            blockers.append("STANDARD requires >= 1 on-topic/linked substantive verified source (READ_PARTIAL/READ_FULL + reviewed)")
        if not reg_res["valid"]:
            blockers.extend(reg_res["errors"])
        comp_distinct_cnt = int(claims_res.get("distinct_completion_eligible_substantive_claim_count", 0)) if claims_res else 0
        if claims_res is None or claims_res["claim_count"] == 0 or not claims_res["valid"] or comp_distinct_cnt == 0:
            if claims_res is not None and claims_res.get("distinct_supported_substantive_claim_count", 0) > 0 and comp_distinct_cnt == 0:
                blockers.append("STANDARD claims rely solely on unlinked/off-topic supplementary sources; missing completion-eligible claim(s)")
            else:
                blockers.append("STANDARD requires validated claims.json with >= 1 distinct completion-eligible supported substantive claim")
        st = "STANDARD_COMPLETE" if not blockers else "STANDARD_INCOMPLETE"
        return {
            "depth": depth,
            "completion_status": st,
            "ready": not blockers,
            "blockers": blockers,
            "warnings": warnings,
            "primary_coverage": primary_coverage,
            "missing_required_primary_topics": missing_req_topics,
            "verified_cached_pages": verified_cached_pages,
            "verified_cached_sources": verified_cached_sources,
        }

    # DEEP strict completion gate (Findings 01, 03, 04 + LF-01..LF-05 + R1-13, R2-15, R3-01..R3-03)
    if not rqs:
        blockers.append("DEEP requires non-empty research_questions")
    if not core_topics:
        blockers.append("DEEP requires non-empty required_core_topics")
    if not core_ids:
        blockers.append("DEEP requires explicit non-empty core_source_ids (prevents vacuous DEEP_COMPLETE)")
    if full_text_unavail:
        blockers.append("FULL_TEXT_UNAVAILABLE on core/required source")
    for csid in core_ids:
        if csid not in src_map:
            blockers.append(f"Core source missing from registry: {csid}")
            continue
        if csid in unlinked_sup_set:
            blockers.append(f"Core source {csid} is unlinked/off-topic supplementary material and cannot satisfy DEEP_COMPLETE")
            continue
        if csid not in completion_subs:
            ed = elig_map.get(csid, {}).get("effective_depth", "UNKNOWN")
            blockers.append(f"Core source {csid} not substantively verified/reviewed (effective_depth={ed})")
            continue
        src_rec = src_map[csid]
        ed = elig_map.get(csid, {}).get("effective_depth", "UNKNOWN")
        if ed != "FULL_REVIEWED":
            blockers.append(f"Core source {csid} requires effective_depth=FULL_REVIEWED for DEEP_COMPLETE (got {ed})")
            continue
        if str(src_rec.get("reading_stage") or "") in (
            "SOURCE_DISCOVERED",
            "SOURCE_REACHABLE",
            "METADATA_VERIFIED",
            "ABSTRACT_READ",
            "RELEVANT_SECTIONS_READ",
        ):
            blockers.append(f"Core source {csid} reading_stage={src_rec.get('reading_stage')} insufficient for DEEP_COMPLETE")
            continue
        if E.is_paginated_source(src_rec):
            tp = src_rec.get("total_pages")
            if type(tp) is not int or tp <= 0:
                blockers.append(f"Core paginated source {csid} requires positive total_pages and FULL_REVIEWED for DEEP_COMPLETE (got total_pages={tp!r})")
                continue
            cov_pgs = {p for p in (src_rec.get("pages_read") or []) if type(p) is int and 1 <= p <= tp}
            if len(cov_pgs) < tp:
                blockers.append(f"Core paginated source {csid} requires FULL_REVIEWED with all {tp} pages read for DEEP_COMPLETE (got {ed}, {len(cov_pgs)}/{tp})")
                continue
        sem_st = str(src_rec.get("semantic_review_status") or "")
        if sem_st not in ("REVIEWED", "CROSS_VERIFIED"):
            blockers.append(f"Core source {csid} requires semantic_review_status REVIEWED or CROSS_VERIFIED for DEEP_COMPLETE (got {sem_st})")
    if len(core_ids) >= 2:
        s2w = reg_res.get("work_groups", {}).get("source_to_work", {})
        core_eligible_works = {s2w.get(csid, csid) for csid in core_ids if csid in completion_subs}
        if len(core_eligible_works) < 2:
            blockers.append("DEEP requires >= 2 independent eligible core works when multiple core sources declared")
    if not reg_res["valid"]:
        blockers.extend(reg_res["errors"])

    distinct_cnt = int(claims_res.get("distinct_completion_eligible_substantive_claim_count", 0)) if claims_res else 0
    rq_coverage: dict[str, list[str]] = {}
    if claims_res is None or claims_res["claim_count"] == 0 or not claims_res["valid"] or distinct_cnt == 0:
        if claims_res is not None and claims_res.get("distinct_supported_substantive_claim_count", 0) > 0 and distinct_cnt == 0:
            blockers.append("DEEP claims rely solely on unlinked/off-topic supplementary sources; missing completion-eligible claim(s)")
        else:
            blockers.append("DEEP requires validated claims.json with distinct completion-eligible supported substantive claims")
    else:
        if claims_res.get("duplicate_claim_ids"):
            warnings.append(f"Duplicate evidence claims excluded from coverage: {', '.join(claims_res['duplicate_claim_ids'])}")
        # Merge claim-level research_question_ids + state rq_claim_map without inventing missing links
        valid_distinct_cids = {
            c["claim_id"]
            for c in claims_res.get("claims_summary", [])
            if c.get("eligible")
            and c.get("completion_eligible", False)
            and not c.get("is_duplicate_evidence")
            and c.get("claim_type") in ("VERIFIED_FACT", "DOCUMENTED_REQUIREMENT", "INFERENCE")
        }
        rq_to_cids: dict[str, list[str]] = {
            k: list(v) for k, v in (claims_res.get("completion_eligible_rq_to_distinct_claims") or {}).items()
        }
        for rk_raw, cids_raw in (state.get("rq_claim_map") or {}).items():
            if not isinstance(cids_raw, list):
                continue
            for rk in E._normalize_rq_keys(str(rk_raw)):
                for cid_raw in cids_raw:
                    cid_s = str(cid_raw).strip()
                    if cid_s in valid_distinct_cids:
                        rq_to_cids.setdefault(rk, [])
                        if cid_s not in rq_to_cids[rk]:
                            rq_to_cids[rk].append(cid_s)

        if rqs:
            if not rq_to_cids:
                blockers.append(
                    "DEEP missing explicit question-to-claim links (research_question_ids / rq_claim_map); cannot verify per-RQ coverage without inventing evidence"
                )
            else:
                uncovered_rqs: list[str] = []
                for rq in rqs:
                    matched_cids: list[str] = []
                    for rk in E._normalize_rq_keys(rq):
                        for cid_s in rq_to_cids.get(rk, []):
                            if cid_s not in matched_cids:
                                matched_cids.append(cid_s)
                    rq_coverage[rq] = matched_cids
                    if not matched_cids:
                        uncovered_rqs.append(rq)
                if uncovered_rqs:
                    blockers.append(
                        f"DEEP uncovered research question(s) lacking linked distinct substantive claim(s): {'; '.join(uncovered_rqs)}"
                    )
                else:
                    matched_rq_cnt, _ = _max_bipartite_matching(rqs, rq_coverage)
                    if matched_rq_cnt < len(rqs):
                        blockers.append(
                            f"DEEP insufficient distinct claim-to-RQ assignment: max_matching={matched_rq_cnt} < research_questions={len(rqs)}"
                        )
            if distinct_cnt < len(rqs):
                blockers.append(
                    f"DEEP insufficient claim coverage (distinct substantive): distinct_supported_substantive_claims={distinct_cnt} < research_questions={len(rqs)}"
                )
    if reg_res["conflicting_source_ids"] and not (kb_dir / "conflicts.md").is_file():
        blockers.append("Conflicting sources require .domain-kb/conflicts.md analysis")

    if blockers:
        status = "DEEP_PARTIAL_FULL_TEXT_UNAVAILABLE" if full_text_unavail else "DEEP_INCOMPLETE"
        return {
            "depth": depth,
            "completion_status": status,
            "ready": False,
            "blockers": blockers,
            "warnings": warnings,
            "primary_coverage": primary_coverage,
            "missing_required_primary_topics": missing_req_topics,
            "verified_cached_pages": verified_cached_pages,
            "verified_cached_sources": verified_cached_sources,
            "rq_coverage": rq_coverage,
        }
    return {
        "depth": depth,
        "completion_status": "DEEP_COMPLETE",
        "ready": True,
        "blockers": [],
        "warnings": warnings,
        "primary_coverage": primary_coverage,
        "missing_required_primary_topics": missing_req_topics,
        "verified_cached_pages": verified_cached_pages,
        "verified_cached_sources": verified_cached_sources,
        "rq_coverage": rq_coverage,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Research depth planner, budget tracker, and completion verifier.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sel = sub.add_parser("select-depth")
    p_sel.add_argument("--prompt", required=True)
    p_sel.add_argument("--explicit-depth", choices=C.RESEARCH_DEPTH_MODES)
    p_sel.add_argument("--format", choices=("json", "compact"), default="json")

    p_ini = sub.add_parser("init-plan")
    p_ini.add_argument("--project-root", required=True)
    p_ini.add_argument("--depth", choices=C.RESEARCH_DEPTH_MODES, default="STANDARD")
    p_ini.add_argument("--modes", default="A")
    p_ini.add_argument("--core-topics", default="")
    p_ini.add_argument("--research-questions", default="")
    p_ini.add_argument("--core-sources", default="")
    p_ini.add_argument("--primary-sources", default="")
    p_ini.add_argument("--required-primary-sources", default="")
    p_ini.add_argument("--required-primary-topics", default="")
    p_ini.add_argument("--topic-aliases", default="")
    p_ini.add_argument("--local-only", action="store_true")
    p_ini.add_argument("--no-primary-disclosed", action="store_true")
    p_ini.add_argument("--max-sources", type=int)
    p_ini.add_argument("--max-documents", type=int)
    p_ini.add_argument("--max-pages", type=int)
    p_ini.add_argument("--max-runtime-seconds", type=int)
    p_ini.add_argument("--kb-dir", default=".domain-kb")
    p_ini.add_argument("--allow-unexcluded-kb", action="store_true")
    p_ini.add_argument("--force-reset", action="store_true")

    p_gap = sub.add_parser("record-gap")
    p_gap.add_argument("--project-root", required=True)
    p_gap.add_argument("--gap-id", required=True)
    p_gap.add_argument("--gap-type", choices=C.KNOWLEDGE_GAP_TYPES, required=True)
    p_gap.add_argument("--topic", required=True)
    p_gap.add_argument("--description", default="")
    p_gap.add_argument("--primary-sources", default="")
    p_gap.add_argument("--non-blocking", action="store_true")
    p_gap.add_argument("--resolved", action="store_true")
    p_gap.add_argument("--kb-dir", default=".domain-kb")

    p_ext = sub.add_parser("check-external-gate")
    p_ext.add_argument("--project-root", required=True)
    p_ext.add_argument("--verification-need", action="store_true")
    p_ext.add_argument("--safety-concern", action="store_true")
    p_ext.add_argument("--explicit-external-request", action="store_true")
    p_ext.add_argument("--kb-dir", default=".domain-kb")

    p_res = sub.add_parser("reserve-budget")
    p_res.add_argument("--project-root", required=True)
    p_res.add_argument("--sources", type=int, default=0)
    p_res.add_argument("--documents", type=int, default=0)
    p_res.add_argument("--pages", type=int, default=0)
    p_res.add_argument("--kb-dir", default=".domain-kb")

    p_rec = sub.add_parser("record-progress")
    p_rec.add_argument("--project-root", required=True)
    p_rec.add_argument("--completed-unit")
    p_rec.add_argument("--resolved-gap")
    p_rec.add_argument("--sources-delta", type=int, default=0)
    p_rec.add_argument("--documents-delta", type=int, default=0)
    p_rec.add_argument("--pages-delta", type=int, default=0)
    p_rec.add_argument("--cached-sources-delta", type=int, default=0)
    p_rec.add_argument("--cached-pages-delta", type=int, default=0)
    p_rec.add_argument("--cached-source-id")
    p_rec.add_argument("--cached-source-hash")
    p_rec.add_argument("--cached-pages", default="")
    p_rec.add_argument("--cached-from-run", default="")
    p_rec.add_argument("--resolve-stale-sources", default="")
    p_rec.add_argument("--resolve-all-stale-external", action="store_true")
    p_rec.add_argument("--runtime-delta-sec", type=float, default=0.0)
    p_rec.add_argument("--context-tokens-delta", type=int, default=0)
    p_rec.add_argument("--blocking-gap")
    p_rec.add_argument("--expected-generation", type=int)
    p_rec.add_argument("--reconcile-registry", action="store_true")
    p_rec.add_argument("--kb-dir", default=".domain-kb")

    p_up = sub.add_parser("upgrade-depth")
    p_up.add_argument("--project-root", required=True)
    p_up.add_argument("--target-depth", choices=C.RESEARCH_DEPTH_MODES, required=True)
    p_up.add_argument("--add-core-sources", default="")
    p_up.add_argument("--add-rqs", default="")
    p_up.add_argument("--add-topics", default="")
    p_up.add_argument("--add-required-primary-topics", default="")
    p_up.add_argument("--add-topic-aliases", default="")
    p_up.add_argument("--kb-dir", default=".domain-kb")

    p_val = sub.add_parser("validate-depth-completion")
    p_val.add_argument("--project-root", required=True)
    p_val.add_argument("--kb-dir", default=".domain-kb")
    p_val.add_argument("--format", choices=("json", "compact"), default="json")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "select-depth":
            res = select_depth_and_route(args.prompt, explicit_depth=args.explicit_depth)
            if args.format == "compact":
                print(
                    f"ROUTE activate={res['should_activate_builder']} blocked={res['restraint_blocked']} "
                    f"depth={res['depth']} modes={','.join(res['modes'])} sibling={res['suggested_sibling_skill']}"
                )
            else:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        root = C.resolve_project_root(args.project_root)
        if args.cmd == "init-plan":
            budgets = {
                "max_sources": args.max_sources,
                "max_documents": args.max_documents,
                "max_pages": args.max_pages,
                "max_runtime_seconds": args.max_runtime_seconds,
            }
            res = init_plan(
                root,
                depth=args.depth,
                modes=[m.strip() for m in args.modes.split(",") if m.strip()],
                core_topics=[t.strip() for t in args.core_topics.split(",") if t.strip()],
                research_questions=[q.strip() for q in args.research_questions.split(";") if q.strip()],
                core_source_ids=[s.strip() for s in args.core_sources.split(",") if s.strip()],
                primary_source_ids=[s.strip() for s in args.primary_sources.split(",") if s.strip()],
                required_primary_source_ids=[s.strip() for s in args.required_primary_sources.split(",") if s.strip()],
                required_primary_topics=[t.strip() for t in args.required_primary_topics.split(",") if t.strip()],
                topic_aliases=_parse_topic_aliases_cli(args.topic_aliases),
                local_only=args.local_only,
                no_primary_materials_disclosed=args.no_primary_disclosed,
                budgets=budgets,
                kb_rel=args.kb_dir,
                allow_unexcluded=args.allow_unexcluded_kb,
                force_reset=args.force_reset,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "record-gap":
            res = record_gap(
                root,
                gap_id=args.gap_id,
                gap_type=args.gap_type,
                topic=args.topic,
                description=args.description,
                primary_source_ids=[s.strip() for s in args.primary_sources.split(",") if s.strip()],
                blocking=not args.non_blocking,
                resolved=args.resolved,
                kb_rel=args.kb_dir,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "check-external-gate":
            res = evaluate_external_research_gate(
                root,
                has_verification_need=args.verification_need,
                has_safety_concern=args.safety_concern,
                explicit_external_request=args.explicit_external_request,
                kb_rel=args.kb_dir,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "reserve-budget":
            res = reserve_budget(
                root,
                sources=args.sources,
                documents=args.documents,
                pages=args.pages,
                kb_rel=args.kb_dir,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "record-progress":
            c_entries: list[dict[str, Any]] | None = None
            if args.cached_source_id:
                pgs = [int(p.strip()) for p in args.cached_pages.split(",") if p.strip()]
                c_entries = [
                    {
                        "source_id": args.cached_source_id,
                        "content_hash": args.cached_source_hash or "",
                        "pages": pgs,
                        "from_run": args.cached_from_run,
                    }
                ]
            res = record_progress(
                root,
                completed_unit=args.completed_unit,
                resolved_gap=args.resolved_gap,
                sources_delta=args.sources_delta,
                documents_delta=args.documents_delta,
                pages_delta=args.pages_delta,
                cached_sources_delta=args.cached_sources_delta,
                cached_pages_delta=args.cached_pages_delta,
                cached_reuse_entries=c_entries,
                resolved_stale_sources=[s.strip() for s in args.resolve_stale_sources.split(",") if s.strip()] or None,
                resolve_all_stale_external=args.resolve_all_stale_external,
                runtime_delta_sec=args.runtime_delta_sec,
                context_tokens_delta=args.context_tokens_delta,
                blocking_gap=args.blocking_gap,
                expected_generation=args.expected_generation,
                reconcile_registry=args.reconcile_registry,
                kb_rel=args.kb_dir,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "upgrade-depth":
            res = upgrade_depth(
                root,
                target_depth=args.target_depth,
                add_core_sources=[s.strip() for s in args.add_core_sources.split(",") if s.strip()],
                add_rqs=[q.strip() for q in args.add_rqs.split(";") if q.strip()],
                add_topics=[t.strip() for t in args.add_topics.split(",") if t.strip()],
                add_required_primary_topics=[t.strip() for t in args.add_required_primary_topics.split(",") if t.strip()],
                add_topic_aliases=_parse_topic_aliases_cli(args.add_topic_aliases),
                kb_rel=args.kb_dir,
            )
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res.get("status") == "UPGRADED" else 1
        res = validate_depth_completion(root, kb_rel=args.kb_dir)
        if args.format == "compact":
            print(f"DEPTH_COMPLETION depth={res['depth']} status={res['completion_status']} ready={res['ready']} blockers={len(res['blockers'])}")
            for b in res["blockers"]:
                print(f"BLOCKER: {b}")
        else:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ready"] else 1
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
