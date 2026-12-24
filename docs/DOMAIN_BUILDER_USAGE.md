# Hướng dẫn Sử dụng `domain-skill-builder` (`DOMAIN_BUILDER_USAGE.md`)

**`domain-skill-builder`** (skill thứ 34) biến một môn học, đề tài nghiên cứu, codebase, GitHub repository, bộ tài liệu PDF/slide/datasheet hoặc project phần cứng thành môi trường trợ lý AI chuyên biệt với **knowledge base cục bộ (`.domain-kb/`)** và **các Agent Skills riêng (`.agents/skills/domain-*/`)**.

---

## 1. Ba phương thức cài đặt (KHÔNG cài global)

### Method A — Cài lẻ bằng PowerShell cục bộ
```powershell
.\use-skills.ps1 -Skill domain-skill-builder -Target "D:\DuAn\MonHoc" -Preview
.\use-skills.ps1 -Skill domain-skill-builder -Target "D:\DuAn\MonHoc"
```
Cài đúng `1` skill (`domain-skill-builder`) + `AGENTS.md` / `.agents/rules/language-policy.md` (không ghi đè `AGENTS.md` có sẵn).

### Method B — Cài bằng Preset `domain-builder` (khuyến nghị)
```powershell
# Mặc định (2 skills: domain-skill-builder + token-budget-guard)
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ResearchProj" -Preview
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ResearchProj"

# Thêm tầng supporting (6 skills: + skill-architect, sota-radar-researcher, citation-verification, scientific-research-methodology)
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ResearchProj" -IncludeSupporting

# Thêm tầng optional (6 skills: + first-principles-tutor, exam-and-lab-strategist, paper-dissector-reproducer, scientific-dl-experiment-rigor)
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ResearchProj" -IncludeOptional

# Cả hai tầng (tối đa 10 skills)
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ResearchProj" -IncludeSupporting -IncludeOptional
```

### Method C — Cài trực tiếp qua `npx skills` (từ nhánh `main` trên GitHub)
```bash
# Khuyến nghị thêm --copy để tạo bản sao vật lý, tránh xung đột symlink với use-skills.ps1
npx skills add nguyenthanhsang2306/newversion --skill domain-skill-builder --agent antigravity codex --copy
```
> **Lưu ý trung thực:** Phiên bản `5.0.0-db4` Follow-up đã được thăng cấp lên nhánh `main` phục vụ sử dụng cá nhân (`CONDITIONAL GO`; broad public/production release vẫn `HOLD` do Codex Round 3 bị `BLOCKED`); cài đặt cục bộ được kiểm chứng bằng `use-skills.ps1` + đối chiếu tree SHA-256 (`65ff96f7...`).

Cả **Antigravity** và **Codex CLI** đều đọc chung `<PROJECT_ROOT>\.agents\skills\domain-skill-builder\SKILL.md`. Khi cài riêng qua `npx` không có `AGENTS.md`, skill vẫn có câu fallback ngắn để mặc định trả lời tiếng Việt và giữ thuật ngữ tiếng Anh.

---

## 2. Cách kích hoạt bằng ngôn ngữ tự nhiên (không cần nhớ tên mode)

| Nhu cầu (Mode tự chọn) | Ví dụ câu lệnh tự nhiên |
|---|---|
| **A — Tự khảo sát project** | *"Tự khảo sát thư mục project này, xác định lĩnh vực, khoảng trống kiến thức và tạo bộ skill chuyên biệt tối thiểu."* |
| **B — Môn học đại học** | *"Tôi sắp học môn Digital Logic Design. Tìm học liệu chính thống, tạo knowledge base và skill gia sư + lab."* |
| **C — Đề tài nghiên cứu** | *"Từ đề tài Continual Learning với PEFT, xây `.domain-kb/` có truy xuất nguồn và skill đọc paper + kiểm toán thực nghiệm."* |
| **D — Software project** | *"Phân tích kiến trúc, API contracts và test conventions của project Python này để sinh skill riêng (không sửa code gốc)."* |
| **E — Hardware project** | *"Tạo KB và skill firmware/bringup cho project ESP32-S3 Camera từ datasheet chính thức và `sdkconfig.defaults`."* |
| **F — Tài liệu → Skill** | *"Chuyển bộ slide, PDF giáo trình và datasheet trong `docs/` thành knowledge base và Agent Skill có `source_id`."* |
| **G — GitHub repo → Skill** | *"Phân tích GitHub repo chính thức (README, docs, examples) mà không chạy code lạ, tạo skill hướng dẫn sử dụng."* |
| **H — Cập nhật tăng dần** | *"Update knowledge"* / *"Cập nhật kiến thức môn này"* / *"Có tài liệu mới, hãy đọc và bổ sung"* / *"Đồng bộ skill với source code hiện tại"* / *"Kiểm tra kiến thức lỗi thời"* |
| **I — Audit skill** | *"Audit lại skill của project này xem nguồn nào lỗi thời, có trùng trigger hay lệch `generation_id` không."* |
| **J — Liên ngành** | *"Project kết hợp ESP32-S3 và Computer Vision INT8 — dựng KB liên ngành và bộ skill tối thiểu."* |

### Chọn Chế độ Nghiên cứu (`QUICK` / `STANDARD` mặc định / `DEEP`)

- **`QUICK`:** *"Nghiên cứu nhanh..."* / *"Tóm tắt nhanh..."* / *"in QUICK mode"* — xây dựng KB gọn nhẹ (`2–5` nguồn), tập trung khái niệm cốt lõi và worked example.
- **`STANDARD` *(mặc định)*:** *"Tạo skill cho môn này..."* / *"Build a project-specific skill..."* — đọc sâu section/API liên quan (`5–12` nguồn), cân bằng chi phí và chất lượng lâu dài.
- **`DEEP`:** *"Nghiên cứu chuyên sâu..."* / *"Đọc kỹ toàn văn..."* / *"Phục vụ viết paper..."* / *"in DEEP mode"* — đọc toàn văn core sources, đối chiếu công thức/code/mâu thuẫn và kiểm tra độ phủ từng RQ.
- Nâng cấp tăng dần từ `QUICK → STANDARD → DEEP` tái sử dụng nguồn chưa đổi hash qua `research_planner.py upgrade-depth`.

---

## 3. Lệnh CLI trực tiếp cho bộ script (tùy chọn)

Luôn chạy bằng **`python -B`** để tránh sinh `__pycache__`:

```powershell
$S = ".agents\skills\domain-skill-builder\scripts"

# 0. Kiểm tra & cô lập Git cục bộ (tự bảo vệ .domain-kb/, .agents/, .agents-tx/)
python -B "$S\git_privacy.py" inspect --project-root . --format json
python -B "$S\git_privacy.py" apply --project-root . --format json

# 1. Chọn chế độ nghiên cứu (Việt/Anh, tôn trọng Deep Learning vs DEEP) & khảo sát local_discovery
python -B "$S\research_planner.py" select-depth --prompt "Tạo skill DEEP cho đề tài PEFT-CL" --format json
python -B "$S\inspect_workspace.py" --project-root . --format compact

# 2. Trích xuất tài liệu có kiểm soát trang/section & kiểm tra OCR
python -B "$S\extract_document.py" --file "docs\lecture.pdf" --project-root . --mode full --max-pages 50 --format json

# 3. Kiểm tra 10 chiều chất lượng, source_role, safety override & claim provenance
python -B "$S\validate_sources.py" --registry ".domain-kb\source-registry.json" --claims ".domain-kb\claims.json" --project-root . --format compact

# 4. Quản lý khoảng trống kiến thức, ngân sách, verified cache reuse & cổng hoàn thành depth
python -B "$S\research_planner.py" init-plan --project-root . --depth STANDARD --modes B --core-topics "k-map,fsm" --core-sources "SRC-01" --primary-sources "SRC-01" --required-primary-topics "k-map,fsm"
python -B "$S\research_planner.py" record-gap --project-root . --gap-id "GAP-01" --gap-type "MISSING_DERIVATION" --topic "k-map"
python -B "$S\research_planner.py" check-external-gate --project-root . --format json
python -B "$S\research_planner.py" reserve-budget --project-root . --sources 1 --documents 1 --pages 15
python -B "$S\research_planner.py" record-progress --project-root . --completed-unit "k-map" --sources-delta 1 --pages-delta 15 --expected-generation 2
python -B "$S\research_planner.py" validate-depth-completion --project-root . --format compact

# 5. Xây index Schema 2.2.0 (SQLite FTS5 + JSON fallback) và tra cứu theo phạm vi Local-First
python -B "$S\build_knowledge_index.py" build --project-root .
python -B "$S\build_knowledge_index.py" search --project-root . --query "ESP32-S3" --scope local_first --intent IMPLEMENTATION_QUERY --limit 5 --format compact
python -B "$S\build_knowledge_index.py" search --project-root . --query "K-map" --scope local_only --limit 5 --format compact
python -B "$S\build_knowledge_index.py" fetch --project-root . --chunk-id "<CHUNK_ID>" --scope local_only --format compact

# 6. Ghi nhận quyền sở hữu & tạo snapshot ban đầu (thêm --adopt-new CHỈ ở lần claim đầu tiên)
python -B "$S\detect_knowledge_changes.py" snapshot --project-root . --skills "domain-topic-role" --adopt-new

# 7. Kiểm tra chất lượng skill đã sinh
python -B "$S\validate_generated_skills.py" --project-root . --format compact

# 8. Cập nhật tăng dần, nâng depth, backup, rollback, recover
python -B "$S\research_planner.py" upgrade-depth --project-root . --target-depth DEEP --add-core-sources "SRC-02" --add-required-primary-topics "timing"
python -B "$S\detect_knowledge_changes.py" diff --project-root . --format compact
python -B "$S\detect_knowledge_changes.py" backup --project-root .
python -B "$S\detect_knowledge_changes.py" apply-update --project-root . --proposed-dir ".domain-kb\_proposed" --dry-run
python -B "$S\detect_knowledge_changes.py" rollback --project-root . --tx-id "<TX_ID>"
python -B "$S\detect_knowledge_changes.py" recover --project-root .

# 9. Chạy bộ demo tổng hợp tái lập được (synthetic fixtures trong thư mục tạm)
python -B examples\domain-skill-builder-demos\run_local_first_demos.py --format compact
```

---

## 4. Chính sách Local-First, chế độ offline & cô lập Git

- **Local-First & Answer Structure:** Tài liệu của người dùng (`PRIMARY_USER_MATERIAL`) luôn giữ quyền gốc; mọi nguồn tải vào thư mục `cache/`/`downloads/` giữ nguyên vai trò ngoài (`EXTERNAL_DOWNLOADED_LOCAL`). Khi trả lời, dùng 5 phần tiếng Việt linh hoạt (`Nội dung theo tài liệu của bạn`, `Giải thích và phân tích`, `Kiến thức bổ sung từ nguồn ngoài`, `Điểm khác biệt hoặc mâu thuẫn`, `Nguồn tham khảo và vị trí trích dẫn`) cùng nhãn `[PRIMARY MATERIAL]`, `[SUPPLEMENTARY]`, `[DERIVED]`, `[PROJECT POLICY]`, `[ASSUMPTION]`, `[CONFLICT]`, `[UNVERIFIED]`.
- **Offline:** Bỏ qua bước tìm kiếm web, tổng hợp từ tài liệu local và đánh dấu phần thiếu là `UNAVAILABLE` / `[UNVERIFIED]`. Nếu thiếu `pymupdf`, PDF được gắn `EXTRACTION_UNAVAILABLE`; nếu thiếu SQLite FTS5, dùng `json-fallback`.
- **Cô lập Git tự động (PowerShell + Standalone Python):** Cả `use-skills.ps1` và module Python `git_privacy.py` đều tự động thêm `/.agents/`, `/.agents-tx/` và `/.domain-kb/` vào `.git/info/exclude` cục bộ, kiểm tra qua `git check-ignore`, từ chối junction/reparse points và chặn ghi `.domain-kb/` nếu phát hiện `TRACKED_PRIVATE_KNOWLEDGE` hoặc `NEGATED_BY_GITIGNORE`.
- **Không xung đột với `use-skills.ps1`:** Generated skills (`domain-*`) nằm ngoài `.agents/installed-skills.json`. Khi chạy `use-skills.ps1 -Remove domain-skill-builder`, các skill đã sinh và `.domain-kb/` vẫn được giữ nguyên.
- **An toàn sau `-Restore`:** Nếu chạy `use-skills.ps1 -Restore` lên `.agents/`, hãy chạy ngay `validate_generated_skills.py` và `detect_knowledge_changes.py diff` để phát hiện `DRIFT_GENERATION_ID`.
