# Release Notes — Personal AI Skills Library `V5.0-RC3-Hardened`

**Ngày cập nhật:** `2026-12-23`
**Trạng thái:** **`V5.0-RC3-Hardened` — PHIÊN BẢN CHÍNH (PROMOTED, THAY THẾ `V4.1`)**
**Ghi chú:** Không gắn tag `V5.0 Stable`, không phát triển `RC4`. Bản sao lưu độc lập `V4.1` (`243` tệp, ZIP + Git bundle) và gói ZIP Hardened pre-language-policy (`3649679f...`) đã được lưu trữ ngoài repository.

## Điểm mới so với bản `V5.0-RC3-Hardened` pre-promotion (`3649679f...`)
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
