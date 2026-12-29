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
    ("author_skill", re.compile(r"\b(?:skill\.md|skills-manifest|knowledge\s+base|kho\s+tri\s+thuc|tao\s+(?:bo\s+)?skill|build\b[^.]{0,25}\bskill|domain\s+skill|contrastive\b[^.]{0,20}\beval|frontmatter)\b", re.I)),
    ("debug", re.compile(r"\b(?:debug|traceback|stack\s*trace|segfault|segmentation\s+fault|crash|root\s+cause|nguyen\s+nhan\s+goc|first\s+mistake|loi\s+sai\s+dau\s+tien|coredump|off-by-one|fix\s+(?:bug|error)|sua\s+loi|diagnose)\b", re.I)),
    ("hint", re.compile(r"\b(?:hint\s+only|goi\s+y|don't\s+reveal|do\s+not\s+reveal|khong\s+tiet\s+lo|wait\s+for\s+my\s+attempt)\b", re.I)),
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
    r"boolean|fifo|fsm|alu|axi|pytorch|lora|vit|clip|sam|opencv|map|iou|continual|bwt|fwt|prisma|arxiv|bibtex|crossref|"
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

_BEFORE_MUTATION_GUARD_RE = re.compile(
    r"(?is)\b(?:explain|what\s+does|how\s+does|describe|giai\s+thich|tai\s+sao|"
    r"do\s+not|don't|never|avoid|without\s+running|without\s+flashing|without\s+executing|"
    r"instead\s+of|rather\s+than|khong\s+(?:chay|nap|sua)|dung\s+(?:chay|nap|sua)|read-?only\s+(?:diff|audit|explanation|summary|preview))\b"
)


def mutation_is_guarded_before(clause: str, match_start: int) -> bool:
    """Only treat explain/negation framing as read-only when it precedes the matched dangerous verb."""
    prefix = clause[: max(0, match_start)]
    return bool(_BEFORE_MUTATION_GUARD_RE.search(prefix))
