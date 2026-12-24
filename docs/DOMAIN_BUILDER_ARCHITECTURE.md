# Kiến trúc `domain-skill-builder` (`DOMAIN_BUILDER_ARCHITECTURE.md`)

**Skill ID / Name:** `domain-skill-builder` (skill thứ `34`, `category: skills-management`, `offline_capability: CORE_OFFLINE_OPTIONAL_NET`, `dependencies: []`, `license: MIT-Custom`).
**Preset mới:** `domain-builder` (canonical thứ `25`; `primary: [domain-skill-builder]`, `required_safety_deps: [token-budget-guard]`, `supporting: [skill-architect, sota-radar-researcher, citation-verification, scientific-research-methodology]`, `optional: [first-principles-tutor, exam-and-lab-strategist, paper-dissector-reproducer, scientific-dl-experiment-rigor]`).

---

## 1. Cấu trúc thư mục (`31` tệp, `740,064` B)

```text
skills/domain-skill-builder/
├── SKILL.md                           # Điều phối ngắn gọn (5,696 B, 5,139 chars = ~1,284.75 est. tok body, <= 1,300)
├── references/                        # 12 tài liệu nạp lười (74,410 B)
│   ├── local-first-policy.md          # Chính sách Local-First, 5 source_role, USER_DESIGNATED_PRIMARY_EXTERNAL, Phase A–E
│   ├── discovery-and-sources.md       # Phase A–D, local_discovery, check-external-gate, cache non-promotion, gap-ID resolution
│   ├── evidence-model.md              # 10 chiều kiểm định, Findings 01–03, LF-01/LF-05 gap-link & completion_eligible gates
│   ├── research-depth.md              # Trục QUICK/STANDARD/DEEP, --required-primary-topics, --topic-aliases, legacy compat
│   ├── knowledge-engineering.md       # Schema 2.2.0, tách nguồn hỗn hợp, fetch --scope fail-closed, 7 distinction tags
│   ├── course-mode.md                 # Mode B: quyền ưu tiên quy ước giảng viên, CLO, prerequisite DAG
│   ├── research-mode.md               # Mode C: bảo toàn giả thuyết local, literature matrix, ranh giới khoa học
│   ├── software-mode.md               # Modes D & G: hành vi codebase/version thực tế vs upstream main
│   ├── hardware-mode.md               # Modes E & J: ESP32/STM32/FPGA, khóa SAFETY_OVERRIDE_REQUIRED cho khuyến nghị 5V/GPIO35
│   ├── skill-generation-and-eval.md   # Modes F & I: statement-level [PRIMARY MATERIAL] trên SKILL.md + references/*.md
│   ├── incremental-update.md          # Mode H: state.json (5.0.0-db4), 3-way preservation, stale_supplementary_mappings
│   └── privacy-and-token-efficiency.md# Local-first, OWASP prompt injection, 6 nhóm chi phí token
├── scripts/                           # 10 script Python 3.10+ thuần stdlib (+ pymupdf tùy chọn cho PDF) (647,704 B)
│   ├── _common.py                     # Bảo mật đường dẫn, GENERATOR_VERSION 5.0.0-db4, Local-First enums, is_external_cache_path()
│   ├── _evidence.py                   # Findings 01–03, LF-01/LF-05 user_designated_primary, gap-ID validation, completion_eligible
│   ├── extract_document.py            # Trích xuất PDF (text-layer/OCR_REQUIRED), HTML, LaTeX, DOCX, PPTX, XLSX, IPYNB, code
│   ├── git_privacy.py                 # Kiểm tra & áp dụng .git/info/exclude độc lập cho .domain-kb/, .agents/, .agents-tx/
│   ├── inspect_workspace.py           # Khảo sát có giới hạn, local_discovery inventory/conflicts, prompt-injection scan
│   ├── research_planner.py            # Finding 05 VI/EN routing, --required-primary-topics, off-topic/gap gates, legacy compat
│   ├── validate_sources.py            # CLI kiểm định nguồn + role/origin, resolved_gap_links, invalid_gap_links, safety_override
│   ├── build_knowledge_index.py       # Schema 2.2.0, citation authority, mixed separation/exclusion, fetch --scope, safety keep
│   ├── validate_generated_skills.py   # YAML, budget, statement-level [PRIMARY MATERIAL] trên SKILL.md + references/*.md
│   └── detect_knowledge_changes.py    # .tx.lock, 3-way cleanup, write-ahead journal v2, stale_supplementary_mappings
└── templates/                         # 8 mẫu chuẩn (12,254 B)
    ├── claims-template.json
    ├── research-plan-template.json
    ├── skill-template.md
    ├── knowledge-index-template.md
    ├── source-registry-template.json
    ├── learning-roadmap-template.md
    ├── project-state-template.md
    └── evaluation-template.json
```

---

## 2. Ngân sách ngữ cảnh & Progressive Disclosure (ước lượng `chars/4`, **KHÔNG** phải token LLM đo trực tiếp)

| Nhóm chi phí (6 buckets) | Kích thước thực tế (byte) | Ước lượng (`chars/4`, **`ESTIMATED`**) | Ghi chú |
|---|---:|---:|---|
| 1. Discovery metadata (`name` + `description`, 54 từ) | `468` B | `~117` tok | Luôn nạp ở Tier 1 khi skill có mặt trong `.agents/skills/` |
| 2. `SKILL.md` body (`5,139` chars) | `5,696` B *(full)* | `~1,284.75` tok *(body)* | Dưới mục tiêu `<= 1,300` est. tok cho phần body |
| 3. Reference nạp lười (trung bình 1 file / lượt) | `3,000–7,500` B | `~750–1,875` tok | Chỉ mở 1 file theo mode/chính sách, không nạp toàn bộ 12 file |
| 4. KB retrieval (`search` Tier 1, `--limit 5`) | `~400–1,200` B | `~100–300` tok | Chỉ trả snippet + metadata; `fetch` Tier 2 chỉ lấy 1 `chunk_id` |
| 5. Generated skill overhead (mỗi skill con) | `~164–265` B T1 / `~681–1,908` B T2 | `~41–66` T1 / `~122–409` T2 | Đo thực tế trên 4 Demo (`1–2` skill/demo) |
| 6. Incremental update (`diff --format compact`) | `~200–500` B | `~50–125` tok | Chỉ đọc lại file nguồn có SHA-256 thay đổi |

*Lưu ý:* `tiktoken` không có sẵn trên host kiểm thử, nên mọi số token đều gắn nhãn **`ESTIMATED_CHARS_DIV_4`**. Số đo token LLM thực tế (`MEASURED`): **`NOT_MEASURED`** (chưa chạy live billing benchmark).

---

## 3. Phân tầng nguồn gốc, độ tin cậy & nhãn nhận thức

- **7 lớp nguồn (`source_type`):** `PRIMARY_SOURCE`, `OFFICIAL_DOCUMENTATION`, `PEER_REVIEWED`, `UNIVERSITY_MATERIAL`, `MAINTAINER_REFERENCE`, `COMMUNITY_REFERENCE`, `UNVERIFIED`.
- **8 trạng thái xác minh (`verification_status`):** `LOCAL_VERIFIED`, `ONLINE_VERIFIED`, `PARTIALLY_VERIFIED`, `ABSTRACT_ONLY`, `UNAVAILABLE`, `OUTDATED`, `CONFLICTING`, `REJECTED`.
- **8 trạng thái trích xuất máy (`machine_extraction_status`):** `NOT_READ`, `METADATA_ONLY`, `ABSTRACT_READ`, `READ_PARTIAL`, `READ_FULL`, `OCR_REQUIRED`, `EXTRACTION_FAILED`, `EXTRACTION_UNAVAILABLE` *(tách biệt với `semantic_review_status`: `UNREVIEWED`, `PARTIALLY_REVIEWED`, `REVIEWED`, `CROSS_VERIFIED`; `NOT_APPLICABLE` bị cấm ở schema v2 cho `READ_FULL`/`READ_PARTIAL`)*.
- **8 nhãn epistemic:** `[VERIFIED FACT]`, `[DOCUMENTED REQUIREMENT]`, `[DERIVATION]`, `[ASSUMPTION]`, `[INFERENCE]`, `[HYPOTHESIS]`, `[PROJECT-SPECIFIC]`, `[UNVERIFIED]`.
- **6 mức bằng chứng phần cứng:** `ASSUMPTION`, `DATASHEET VERIFIED`, `STATIC ANALYSIS`, `COMPILED`, `SIMULATED`, `HARDWARE VERIFIED`.

---

## 4. Kiến trúc tìm kiếm cục bộ (SQLite FTS5 + JSON fallback)

Khắc phục 3 lỗi thực nghiệm của SQLite `3.43.1` FTS5 đã được Codex Round 1 phát hiện:
1. `MATCH 'ESP32-S3'` lỗi `no such column: S3` → chạy **Pass 1 exact identifier match** với biên token trước FTS5.
2. `MATCH 'C++'` lỗi cú pháp hoặc khớp nhầm `C` trần → khớp chính xác token chứa `-`, `+`, `:`, `/`, `.` trong Pass 1.
3. `remove_diacritics 2` không gập `đ/Đ → d/D` (`dien tu` không khớp `điện tử`) → chuẩn hóa Unicode NFC + lưu trường `body_ascii` đã gập cả dấu lẫn `đ/Đ → d/D`.
4. Tự động fallback sang bộ tìm kiếm thuần Python trên `.domain-kb/index.json` khi FTS5 không khả dụng hoặc truyền `--force-fallback`, đồng thời xóa `kb.sqlite` cũ và đối chiếu `kb_meta.index_generation_id`.
5. Redact secret trước khi tạo `body_ascii`/`identifiers`, kiểm tra `INSERT INTO chunks_fts(chunks_fts, rank) VALUES('integrity-check', 1)`, giữ cả hai vùng `<!-- DOMAIN-MAPS -->` và `<!-- USER-NOTES -->`, dùng SQLite Backup API khi tạo backup (`fail-closed` nếu checkpoint bị khóa).

---

## 5. Mô hình quyền sở hữu kép & tương tác với `use-skills.ps1`

| Thành phần | Ai quản lý | Tương tác an toàn |
|---|---|---|
| `<Project>/.agents/skills/<central-skill>/` | `use-skills.ps1` (`.agents/installed-skills.json`) | `domain-skill-builder` **cấm tuyệt đối** ghi/sửa/xóa/snapshot |
| `<Project>/.agents/skills/domain-<topic>-<role>/` | `domain-skill-builder` (`.domain-builder-meta.json` + `.domain-kb/state.json`) | `use-skills.ps1 -Verify` chỉ cảnh báo `UNMANAGED`; `-Upgrade`/`-Remove` không chạm tới |
| `<Project>/.domain-kb/` | `domain-skill-builder` | Lưu ngoài `.agents/`; cả `use-skills.ps1` lẫn Python `git_privacy.py` đều tự exclude `/.domain-kb/` trong `.git/info/exclude` và chặn ghi nếu bị `tracked`/`negated` |
| Sau `use-skills.ps1 -Restore` | Đồng bộ kiểm tra | `validate_generated_skills.py` & `diff` báo `DRIFT_GENERATION_ID` nếu `.agents/` lệch với `.domain-kb/state.json` |

### Ma trận bảo toàn 3 chiều & Giao dịch write-ahead (sau hardening hậu Round 3)
- `live == recorded` → `SAFE_TO_UPDATE` (áp dụng cho cả `.agents/skills/` và `.domain-kb/`, không tự tạo lại skill bị user xóa nguyên thư mục)
- `live != recorded` & nguồn/đề xuất không đổi → `USER_MODIFIED_PRESERVE` (bảo toàn nguyên vẹn)
- `live != recorded` & nguồn hoặc đề xuất cùng đổi → `CONFLICT_USER_AND_SOURCE` (bảo toàn + xuất `<scope>__<rel>__<sha8>__<tx_id>.conflict.diff` không ghi đè diff cũ)
- `state.json` thiếu/hỏng/sai schema hoặc `project_root_tag` → `REFUSE_CORRUPT_OR_FOREIGN_STATE` (dừng); mọi đường dẫn journal đều khóa chặt vào `.domain-kb/` (từ chối drive-absolute Windows / `:`)
- Loại trừ file dẫn xuất (`index.json`, `index.md`, `kb.sqlite*`) khỏi `kb_files` để rebuild sau `apply_update` giữ `has_changes=False` và không phá rollback
- Độc quyền `.domain-kb/.tx.lock` (chỉ unlink khi `acquired=True`; `recover` tự thu hồi lock từ PID đã chết), kiểm tra `CONCURRENT_MODIFICATION` ở phase `staging` (0 ghi khi đụng độ), write-ahead journal từng file ở phase `swapping` (rollback chỉ hoàn tác file do tx ghi, bảo toàn chỉnh sửa đồng thời), standalone `create_backup` lưu đủ `kb_after_files`/`after_skills` (refuse `POST_COMMIT_MODIFIED` trừ khi `--force`)

---

## 6. Ranh giới bảo mật

- Kiểm tra từng thành phần đường dẫn: chặn `..`, đường dẫn tuyệt đối ngoài project, Windows `\\?\`/`\\.\`, Alternate Data Streams (`:`), reserved names (`CON`, `PRN`, `AUX`, `NUL`, `COM0-9`, `LPT0-9`), trailing dot/space, symlink/junction/ReparsePoint (`0x0400`), và hardlink (`st_nlink > 1`) ở đích ghi.
- Tự động loại trừ `.git`, `.agents`, `.agents-tx`, `.domain-kb`, `.venv`, `node_modules`, `__pycache__`, và tệp nhạy cảm (`.env*`, `*.pem`, `*.key`, `*secret*`, `*credential*`, `*token*`).
- Quét cảnh báo prompt injection trong tài liệu chưa tin cậy (`inspect_workspace.py`) và chặn sao chép chỉ dẫn tiêm nhiễm vào skill đã sinh (`validate_generated_skills.py`).
- Toàn bộ script bắt buộc dùng `python -B` và `argparse(..., allow_abbrev=False)`.
