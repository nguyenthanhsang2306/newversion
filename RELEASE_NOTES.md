# Release Notes — Personal AI Skills Library `V5.0-RC3-Hardened` (`5.0.0-db4` Follow-up)

**Ngày cập nhật:** `2026-12-24`
**Trạng thái:** **`V5.0-RC3-Hardened` + `domain-skill-builder` (`5.0.0-db4` Follow-up) — PHIÊN BẢN CHÍNH SỬ DỤNG CÁ NHÂN (`CONDITIONAL GO`)**
**Ghi chú:** Thăng cấp lên nhánh `main` thay thế bản `V5.0-RC3-Hardened` `33` skill (commit `8da3636`). Giữ nguyên `library_version: "V5.0-RC3-Hardened"` và bảo toàn nguyên vẹn `33/33` skill cũ; giữ duy nhất một bản sao lưu rollback ngoài repository (`Previous-Main.zip` cho commit `8da3636`); chưa gắn tag `V5.0 Stable`.

## Điểm mới trong đợt thăng cấp `5.0.0-db4` Follow-up (`2026-12-24`)
1. **Skill thứ 34 `domain-skill-builder` (`5.0.0-db4`, `31` tệp / `740,064` B, `tree_sha256: 65ff96f7723df587822c95f9acbc56d0abc6ec4a3f00f675a796e94e6c353480`) & Preset thứ 25 `domain-builder`:**
   - Hoàn thiện **Local-First Knowledge Policy**, ba chế độ nghiên cứu trực giao (`QUICK` / `STANDARD` mặc định / `DEEP`), trích xuất đa định dạng (`extract_document.py`), ma trận bằng chứng 10 chiều (`_evidence.py`), kiểm tra Git privacy fail-closed (`git_privacy.py`), chỉ mục tìm kiếm Schema `2.2.0` (SQLite FTS5 + gập `đ/Đ → d/D` + JSON fallback), và cập nhật tăng dần bảo toàn chỉnh sửa người dùng 3 chiều.
   - Đóng dứt điểm `LF-01..LF-05`, bản vá hậu Round 2 (`R2-01..R2-23`), và hậu kiểm độc lập **`DB4-01..DB4-04`** + **`R2-12`/`R2-15`** (đối soát live state/hash khi truy xuất cả `VERIFIED_ELIGIBLE` lẫn `HISTORICAL_ONLY`, tách chủ đề con khỏi câu hỏi và tên chủ đề bao hàm nhau như `reset` vs `asynchronous reset`, cô lập mô phỏng Windows & báo thiếu PowerShell).
2. **Bảo toàn tuyệt đối di sản & bộ đánh giá:**
   - `33/33` skill nền (`279` tệp) giữ nguyên byte-identical so với commit `8da3636`; giữ nguyên `7/7` bộ eval khóa SHA-256 (`Locked92`, `Holdout30`, `V5_48`, `Supplementary24`, `Language36`, `Discovery64`, `ResearchModes40`), chính sách tiếng Anh nội bộ / tiếng Việt mặc định, `use-skills.ps1 -Upgrade`, và đầy đủ bản quyền/attribution Apache-2.0 (`THIRD_PARTY_NOTICES.md`).
3. **Kết quả kiểm thử & Giới hạn trung thực (`CONDITIONAL GO` / `HOLD` public):**
   - `243/243` tests PASS trên Windows (`242/243` sandbox + `1/1` authorized NTFS hardlink; `137` domain-builder tests), `8/8` `test_release_integrity.py` (`REQUIRE_INTERNAL_CHECKSUMS=1`), `24/24` independent review tests (`3/3` suites), và `4/4` runnable synthetic Local-First demos (`SIMULATED_SYNTHETIC_FIXTURES`).
   - **Giới hạn mở bắt buộc giữ nguyên:** Codex CLI Round 3 cho `5.0.0-db4` bị **`BLOCKED` do hết credit workspace** (**không** tuyên bố Round 3 pass); chưa chạy LLM evaluation/billing benchmark trực tiếp (`LOCKED_OFFLINE_ONLY`, token theo `ESTIMATED_CHARS_DIV_4`); bản chính sẵn sàng cho sử dụng cá nhân (`CONDITIONAL GO`) và **`HOLD`** cho phát hành công khai/production rộng rãi.

---

## Điểm mới trong nền `V5.0-RC3-Hardened` (`8da3636`) so với pre-promotion (`3649679f...`)
1. **Chính sách ngôn ngữ dùng chung (`English internal + Vietnamese default responses`):**
   - `policies/language-policy.md` (`725` B) là nguồn duy nhất; kích hoạt tự động qua `AGENTS.md` (gốc thư viện & project đích cho Codex CLI/Antigravity) và `.agents/rules/language-policy.md` (Antigravity).
   - Không lặp khối hướng dẫn trong `33` skill (`0` byte tăng thêm trên `SKILL.md`); giữ nguyên `7/7` skill Apache-2.0.
   - Không bao giờ ghi đè `AGENTS.md` do người dùng tự quản lý; hỗ trợ `-SkipLanguagePolicy` và `-Rollback` sạch.
2. **Phân biệt phiên bản & nâng cấp an toàn (`-Upgrade`):**
   - `manifests/skills-manifest.json` và `presets/presets-index.json` đặt `V5.0-RC3-Hardened` (giữ nguyên nhãn lịch sử trong `test_records[]`).
   - Trình cài đặt hiển thị rõ `UP-TO-DATE`, `OUTDATED`, `MODIFIED`, `UNMANAGED`, `CONFLICT`, `MISSING`, `VERIFIED` và bổ sung `-Upgrade` (có `-Preview`, backup, kiểm tra SHA-256, `-Rollback`) cùng mục **`13`** trong menu tiếng Việt.
3. **Bộ đánh giá ngôn ngữ độc lập & đính chính rubric:**
   - Thêm `evals/RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca `LANG-01..LANG-36`, `17` nhóm, khóa SHA-256, `0` trùng lặp).
   - Đính chính điểm rubric 14 tiêu chí: `8.01 / 10` → **`8.04 / 10`** (`8.038`) trong `docs/RC3_FINAL_RELEASE_DECISION.md`.
   - Ghi nhận kiểm chứng độc lập của ChatGPT trên ZIP `3649679f...` (`346/346` checksum, `91` Linux PASS / `9` PS skipped, `92/92` CLI cases, `48/48` P1 residual cases, LaTeX smoke test OK) tách biệt rõ với bộ test hậu promotion.

## Nền tảng Hardening đã bao gồm
- `context_opt.py`: tách `--format` khỏi redaction policy (`strict` mặc định cả JSON & compact), `--raw-source` opt-in (`allow_abbrev=False`), `--path-mode relative` lexical, ghi `--raw-out` nguyên tử, xử lý P1 residual `R1-01`/`R1-02`/`R1-03`/`R1-05`/`R1-14`.
- `tests/test_release_integrity.py`: parser Markdown bỏ qua inline/fenced/indented code, Windows dot-path guard, 3 scope cô lập (`standalone_release`/`dev_workspace`/`audit_installed_project`), `CHECKSUMS.sha256` nội bộ.
- `scientific-dl-experiment-rigor` & 5 skill phần cứng: gỡ giả định cứng adapter-only/`ln(C)`/`loss -> 0`, thêm 6 mức bằng chứng phần cứng, guard riêng tư `computer-vision-workflow`.

*Chi tiết: `docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md`, `docs/CHATGPT_FINDINGS_RESOLUTION.md`, `docs/RC3_HARDENING_REPORT.md`, `docs/RC3_SKILL_QUALITY_MATRIX.md`, `docs/RC3_FINAL_RELEASE_DECISION.md`, `docs/INDEPENDENT_REVIEWS.md`, `docs/CODEX_FINAL_REVIEW.md`.*
