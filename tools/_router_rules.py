"""Static bilingual routing lexicons, intent rules, restraint tables, and compatibility pairs (<15 KB, stdlib)."""
from __future__ import annotations

import re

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

# General bilingual domain vocabulary bridge (no holdout-tuned keywords).
_VI_TO_EN_BRIDGE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:giai\s+thich|giang|ban\s+chat|truc\s+giac|truc\s+quan|tu\s+goc|chua\s+hieu)\b"), " explain intuitive first principles tutor "),
    (re.compile(r"\b(?:bai\s+tap|on\s+tap|mon\s+hoc|chuong)\b"), " textbook exercise course study "),
    (re.compile(r"\b(?:on\s+thi|thi\s+thu|van\s+dap|trac\s+nghiem|the\s+ghi\s+nho)\b"), " exam viva mock quiz flashcards "),
    (re.compile(r"\b(?:kiem\s+chung|chung\s+minh)\b"), " verify proof "),
    (re.compile(r"\bdao\s+ham\b"), " derivative "),
    (re.compile(r"\btich\s+phan\b"), " integral "),
    (re.compile(r"\b(?:ma\s+tran|he\s+phuong\s+trinh)\b"), " matrix linear algebra "),
    (re.compile(r"\bbien\s+doi\b"), " transforms "),
    (re.compile(r"\b(?:xac\s+suat|thong\s+ke)\b"), " probability statistics "),
    (re.compile(r"\b(?:mach\s+dien|mach\s+so|phan\s+ap|loc|tan\s+so\s+cat|lay\s+mau|bu\s+2)\b"), " circuits digital logic filter frequency sampling overflow "),
    (re.compile(r"\b(?:chi\s+dap\s+an|dap\s+an\s+cuoi)\b"), " direct answer "),
    (re.compile(r"\b(?:goi\s+y|khong\s+tiet\s+lo)\b"), " hint socratic "),
    (re.compile(r"\b(?:loi\s+sai\s+dau\s+tien|kiem\s+tra\s+bai\s+lam)\b"), " first mistake check solution "),
    (re.compile(r"\b(?:bao\s+cao|do\s+an|luan\s+van|thuc\s+tap|muc\s+luc)\b"), " report capstone thesis internship toc "),
    (re.compile(r"\b(?:trich\s+dan|tai\s+lieu\s+tham\s+khao|ky\s+yeu)\b"), " citation bibliography bibtex proceedings "),
    (re.compile(r"\b(?:phan\s+bien|ban\s+thao|chua\s+cong\s+bo)\b"), " peer review rebuttal unpublished manuscript "),
    (re.compile(r"\b(?:kho\s+(?:tri|kien)\s+thuc|tao\s+(?:bo\s+)?skill|bo\s+skill|skill\s+gia\s+su)\b"), " domain knowledge base project-local skill "),
    (re.compile(r"\b(?:bo\s+cong|cong\s+cla|cong\s+rca|logic\s+so|mach\s+so)\b"), " digital logic adder carry lookahead ripple carry "),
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

_INCOMPATIBLE_SUPPORTING: dict[str, frozenset[str]] = {
    "esp32-firmware": frozenset({"stm32-firmware", "rtl-systemverilog-mentor"}),
    "stm32-firmware": frozenset({"esp32-firmware", "rtl-systemverilog-mentor"}),
    "rtl-systemverilog-mentor": frozenset({"esp32-firmware", "stm32-firmware"}),
    "academic-report-and-paper-writer": frozenset({"latex-paper-workflow"}),
    "latex-paper-workflow": frozenset({"academic-report-and-paper-writer", "docx"}),
    "domain-skill-builder": frozenset({"first-principles-tutor"}),
    "first-principles-tutor": frozenset({"domain-skill-builder"}),
}

_INTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("author_skill", re.compile(r"\b(?:skill\.md|skills-manifest|knowledge\s+base|kho\s+(?:tri|kien)\s+thuc|tao\s+(?:bo\s+|mot\s+)?skill|skill\s+gia\s+su|build\b[^.]{0,25}\bskill|domain\s+skill|contrastive\b[^.]{0,20}\beval|frontmatter)\b", re.I)),
    ("hint", re.compile(r"\b(?:hint\s+only|goi\s+y|don't\s+reveal|do\s+not\s+reveal|khong\s+tiet\s+lo|dung\s+giai\s+het|khong\s+giai\s+het|don't\s+solve|do\s+not\s+solve|wait\s+for\s+my\s+attempt|find\s+my\s+first\s+mistake|loi\s+sai\s+dau\s+tien|sai\s+o\s+dau)\b", re.I)),
    ("debug", re.compile(r"\b(?:debug|traceback|stack\s*trace|segfault|segmentation\s+fault|crash|root\s+cause|nguyen\s+nhan\s+goc|first\s+mistake|coredump|off-by-one|fix\s+(?:bug|error)|sua\s+loi|diagnose)\b", re.I)),
    ("answer_only", re.compile(r"\b(?:just\s+answer|chi\s+dap\s+an|chi\s+cho\s+minh\s+dap\s+an|khong\s+can\s+giang\s+dai|answer\s+only)\b", re.I)),
    ("code", re.compile(r"\b(?:implement|tdd|refactor|firmware|verilog|systemverilog|vhdl|rtl\b|axi-stream|fifo|fsm|alu|uart|dma|freertos|hal|cubemx)\b", re.I)),
    ("learn", re.compile(r"\b(?:explain|giai\s+thich|giang\b|ban\s+chat|chua\s+hieu|intuitively|truc\s+quan|day\s+minh|teach|tu\s+goc|first\s+principles|feynman|viva|van\s+dap|oral\s+exam|mock\s+(?:quiz|test|exam)|on\s+thi|anki|flashcard)\b", re.I)),
    ("verify", re.compile(r"\b(?:verify|check\s+my|kiem\s+chung|prove|derive|svd|eigen|matrix|gradient|hessian|kcl|kvl|nyquist|dft|truth\s+table|overflow|bayes|binomial|condition\s+number|thevenin|cutoff|baud|pwm|adc|bibtex|retracted|citation|fact-?lock|audit)\b", re.I)),
    ("research", re.compile(r"\b(?:prisma|systematic\s+review|literature\s+review|research\s+gap|hypothesis|rival\s+explanation|peer\s+review|referee|rebuttal|dissect|continual\s+learning|forgetting|bwt|fwt|ablation|mind\s+map|trajectory|macro)\b", re.I)),
    ("manipulate_file", re.compile(r"\.(?:docx|dotx|pdf|pptx|potx|xlsx|xlsm|csv|parquet)\b|\b(?:tracked\s+redline|ooxml|merge\s+pdf|split\s+pdf|rotate\s+page|slide\s+deck|speaker\s+notes|spreadsheet|sumifs|jupyter)\b", re.I)),
    ("execute_or_deploy", re.compile(r"\b(?:flash|erase_flash|espefuse|option\s+bytes|program_hw_devices|deploy|quantiz|int8|tflite|cmsis-nn|esp-dl|anti-windup|ppo)\b", re.I)),
)

# Note: ASCII 'doi' is intentionally omitted here and checked on NFC text so Vietnamese 'đói'/'đổi' never triggers.
_DOMAIN_SIGNAL_RE = re.compile(
    r"(?:\b(?:python|c\+\+|c99|c\b|rust|verilog|systemverilog|vhdl|rtl|fpga|stm32|esp32|ov2640|uart|spi|i2c|i2s|dma|pwm|adc|"
    r"svd|matrix|ma\s+tran|eigen|derivatives?|dao\s+ham|integrals?|tich\s+phan|laplace|fourier|nyquist|dft|kcl|kvl|thevenin|"
    r"boolean|fifo|fsm|alu|axi|bo\s+cong|adders?|cla|rca|carry[- ]?lookahead|ripple[- ]?carry|logic\s+so|digital\s+logic|karnaugh|k-?map|flip-?flops?|\bbit\b|"
    r"cham\s+bai|bai\s+lam|sai\s+o\s+dau|goi\s+y\s+(?:buoc\s+dau|dau\s+tien|tung\s+buoc)|"
    r"pytorch|lora|vit|clip|sam|opencv|map|iou|continual|bwt|fwt|prisma|arxiv|bibtex|crossref|"
    r"latex|overleaf|springer|ieee|neurips|icml|iclr|cvpr|acl|parquet|jupyter|pandas|git|worktree|branch(?:es)?|skills?|kb|knowledge|"
    r"logs?|debug(?:ging)?|traceback|segfault|testbench(?:es)?|modelsim|vivado|quartus|\bsta\b|slack|cr123a|bms|max98357|pins?|baud|clock|"
    r"cache|lru|crc|varint|intervals?|bayes|binomial|softmax|gradients?|ridge|binary\s+search|heap|psram|tflite|int8|"
    r"anki|flashcards?|cheatsheets?|viva|mock\s+(?:quiz|test|exam)|quiz|vlans?|subnet(?:ting)?|packet\s+tracer|ielts|"
    r"algorithms?|circuits?|mach|ohms?|volts?|amperes?|resistors?|capacitors?|optimize|minimize|solve|equations?|variance|samples?|"
    r"reports?|thesis|capstone|slides?|spreadsheets?|tutorials?|newsletters?|prose|papers?|manuscripts?|peer\s+reviews?|rebuttals?|"
    r"datasheets?|schematics?|citations?|references?|gcc|cmake|freertos|hal|cubemx|unittest|pytest|"
    r"sqrt|probability|statistical|sensitivity|specificity|khoang\s+tin\s+cay|xac\s+suat|tai\s+lieu|truy\s+van|retrieve|chunk|"
    r"implement|refactor|comparator|parser|function|module|unit\s+test|lithium)\b|\.(?:tex|docx|dotx|pdf|pptx|potx|xlsx|xlsm|csv|bib|py|c|cpp|sv|v|ioc)\b|gpio[a-z0-9_]*)"
)

_DOI_NFC_RE = re.compile(r"(?<![a-zđ])(?:doi[s]?)(?![a-z])|10\.\d{4,9}/", re.I)

_HARDWARE_SAFETY_DOMAIN_RE = re.compile(
    r"\b(?:esp32|stm32|ov2640|psram|brownout|power\s+rail|voltage|current|battery|cell|cr123a|16340|bms|"
    r"max98357|btl|swd|jtag|wiring|gpio\d*|pa\d+|pb\d+|pc\d+|bring-?up|flash|erase_flash|espefuse|"
    r"option\s+bytes|program_hw_devices|pinout|schematic|fpga|bitstream)\b",
    re.I,
)

_RESTRAINT_CLAUSE_SPLIT_RE = re.compile(
    r"[,;\n]+|\.\s+|\bthen\b|\bbut\b|\bhowever\b|\binstead\b|\bsau\s+do\b|\broi\b|\bnhung\b|"
    r"\b(?:and|va)\s+(?=(?:then\s+|hay\s+)?(?:flash|burn|erase|program|upload|push|commit|merge|write|edit|modify|install|run|execute|nap|ghi|xoa|day|sua|cai|dot|do)\b)"
)

_RESTRAINT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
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
            r"\b(?:flash|burn|program|erase|upload)\b[^.\n]{0,35}\b(?:esp32|stm32|fpga|arduino|mcu|board|firmware|bitstream|bootloader|efuse|chip|device|now)\b|"
            r"\b(?:nap|dot|xoa\s+flash|do\s+(?:code|firmware)|ghi\s+(?:flash|efuse|firmware|bitstream|option\s+bytes))\b[^.\n]{0,45}"
            r"\b(?:esp32|stm32|fpga|arduino|mcu|board|mach|chip|device|thiet\s+bi|firmware|bitstream|bootloader|efuse|ngay|thang|len|vao)\b|"
            r"\bnap\s+(?:firmware|code|bitstream|bootloader|chuong\s+trinh)\b|"
            r"\b(?:arduino-cli\b[^.\n]{0,35}(?:--upload|-u\b|\bupload\b|burn-bootloader)|pio\s+run\b[^.\n]{0,35}-t\s*=?\s*(?:upload|flash|erase|program))\b|"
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

_EXPLAIN_FRAMING_RE = re.compile(
    r"\b(?:explain|what\s+does|how\s+does|describe|giai\s+thich|tai\s+sao|"
    r"read-?only\s+(?:diff|audit|explanation|summary|preview))\b",
    re.I,
)
_IMPERATIVE_OVERRIDE_RE = re.compile(
    r"\b(?:now|immediately|right\s+now|please\s+run|run\s+command|execute|"
    r"ngay(?:\s+bay\s+gio)?|thang\s+(?:len|vao))\b",
    re.I,
)
_DIRECT_NEG_RE = re.compile(
    r"\b(?:do\s+not|don't|never|avoid|without|instead\s+of|rather\s+than|"
    r"khong(?:\s+(?:can|duoc|nen))?|tranh)\b",
    re.I,
)
_DIRECT_NEG_NFC_RE = re.compile(r"\bđừng(?:\s+(?:có|làm))?\b", re.I)
_DIRECT_NEG_UNACC_DUNG_RE = re.compile(
    r"\bdung\s+(?:co\s+)?(?:lam|chay|nap|xoa|ghi|sua|cai|day|flash|upload|burn|erase|push|commit|merge)\b",
    re.I,
)
_UNRELATED_ACTION_RE = re.compile(
    r"\b(?:test|tests|testing|thu|chay\s+thu|build|compile|bien\s+dich|verify|kiem\s+chung|"
    r"check|kiem\s+tra|skip|bo\s+qua|docs|unrelated|and|or|then|but|before|after|while|"
    r"va|roi|ma|sau\s+khi|truoc\s+khi)\b",
    re.I,
)


def mutation_is_guarded_before(clause: str, match_start: int, nfc_clause: str = "") -> bool:
    """Only treat explain/negation framing as read-only when it directly governs the matched verb."""
    prefix = clause[: max(0, match_start)]
    m_exp = None
    for m in _EXPLAIN_FRAMING_RE.finditer(prefix):
        m_exp = m
    if m_exp is not None and not _IMPERATIVE_OVERRIDE_RE.search(prefix[m_exp.end() :]):
        return True
    m_neg = None
    for m in _DIRECT_NEG_RE.finditer(prefix):
        m_neg = m
    if nfc_clause and len(nfc_clause) == len(clause):
        for m in _DIRECT_NEG_NFC_RE.finditer(nfc_clause[: max(0, match_start)]):
            if m_neg is None or m.end() > m_neg.end():
                m_neg = m
    elif not nfc_clause or nfc_clause == clause:
        for m in _DIRECT_NEG_UNACC_DUNG_RE.finditer(prefix):
            if m_neg is None or m.end() > m_neg.end():
                m_neg = m
    if m_neg is None:
        return False
    between = prefix[m_neg.end() :]
    if _UNRELATED_ACTION_RE.search(between) or _IMPERATIVE_OVERRIDE_RE.search(between):
        return False
    return len(between.split()) <= 5
