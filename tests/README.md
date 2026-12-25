# Standalone Regression & Integrity Tests (`tests/`)

Chạy toàn bộ kiểm thử offline độc lập từ thư mục gốc thư viện (không cần thư mục staging, không cần Internet, không dùng Codex credit):

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## Các bộ test đi kèm

| Tệp test | Phạm vi | Ghi chú |
|---|---|---|
| `test_release_integrity.py` | Kiểm tra `35/26/16/11`, đồng bộ `tools/office_common/`, vòng phụ thuộc, SHA-256 `35/35` + `7/7` 3P, không cache/symlink/`.git`, pattern tổng quát cấm đường dẫn cá nhân/staging (quét 100% file, không tự loại trừ), liên kết Markdown và cú pháp PowerShell | Chạy thuần offline |
| `test_context_opt.py` | Kiểm thử cơ bản `context_opt.py` | Thuần stdlib |
| `test_rc2_agy_context_opt.py` | Kiểm thử bảo mật/bảo toàn RC2 (`UI-09`, `UI-10a`) | Thuần stdlib |
| `test_rc2_codex_context_opt.py` | Kiểm thử v2 hash-only ledger, redaction, CRLF | Thuần stdlib |
| `test_rc3_agy_adaptive.py` | Kiểm thử adaptive RC3, Unicode tiếng Việt, compact mode | Dùng `tests/fixtures/synthetic_repo/` |
| `test_rc3_codex_adaptive.py` | Kiểm thử `recommend_mode()`, compact output, 2 bản vá P0 (`--raw-out` hardlink, `repo-delta`) | Bài `os.link` cần quyền NTFS tạo hardlink (có thể trả `WinError 5` trong Windows AppContainer hạn chế) |
| `test_soffice_hardening.py` | Kiểm thử vá cô lập profile LibreOffice (`docx`/`pptx`/`xlsx`) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_accept_changes_hardening.py` | Kiểm thử vá `docx/scripts/accept_changes.py` (`UI-01` + `F-07` staged atomic replace + `R3-04` OOXML sạch) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_rc3_round2_fixes.py` | Kiểm thử hồi quy Round 2 Codex review (`F-01`, `F-02`, `F-03`, `F-04`, `F-08`, `F-09`, `F-10`, `F-11`, `F-12`) | Thuần stdlib + PowerShell 5.1 |
| `test_rc3_round3_fixes.py` | Kiểm thử hồi quy Round 3 Codex review (`R3-01..R3-04`, `R3-06..R3-08`, privacy regex tổng quát) | Thuần stdlib + PowerShell 5.1 |
| `test_domain_skill_builder.py` | Kiểm thử nền `domain-skill-builder` (`38` tests: `16` synthetic workspaces, `5` spec FTS5/privacy/standalone/tiers/eval lock, `5` nhóm R2 cũ, `12` post-R3 hardening regressions cũ) | Thuần stdlib + PowerShell 5.1 |
| `test_domain_builder_research_upgrade.py` | Kiểm thử nâng cấp Research Intelligence (`39` tests: Group A trích xuất, Group B bằng chứng/eligibility, Group C phân loại ngữ cảnh, Group D bảo mật Git standalone/PS1, Group E 3 chế độ/ngân sách/nâng cấp/routing 64+40 prompts, Group F retrieval/DOI/VN folding/parity, Group G tương thích + `11` Codex R2 gates + `7` Codex R3 remediation gates) | Thuần stdlib + `pymupdf` (mock cả thiếu `pymupdf`) + PowerShell 5.1 |
| `test_domain_builder_findings_01_05.py` | Kiểm thử `5` phát hiện Findings 01–05 (`test_f01..f05`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_local_first_part1.py`, `test_domain_builder_local_first_part2.py` | Kiểm thử chính sách Local-First (`test_lf01..lf15`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db3_fixes_part1.py`, `test_domain_builder_db3_fixes_part2.py` | `6` ca sửa `5.0.0-db3` (`TestDb3ReviewFixesLF01ToLF05`: `LF-01..LF-05`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_round1_part1.py`, `test_domain_builder_db4_round1_part2.py` | `8` ca `TestCodexDb4Round1Remediation` (`r1_01..r1_35`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_round2_part1.py`, `test_domain_builder_db4_round2_part2.py` | `21` ca `TestCodexDb4Round2Remediation` (`r2_01..r2_22`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_independent_part1.py`, `test_domain_builder_db4_independent_part2.py`, `test_domain_builder_db4_independent_part3.py` | `5` ca `TestDb4IndependentReviewFixes` (`DB4-01..DB4-04`, `R2-12`/`R2-15` portability) (cùng `_domain_builder_test_helpers.py`; tổng `60` tests tách từ monolith cũ -> **`137`** domain-builder tests) | Thuần stdlib + `pymupdf` |
| `test_maintenance_tools.py` | Kiểm thử `audit_skill_budget.py`, `sync_office_common.py`, `update_release_metadata.py`, `verify_release.py`, rollback metadata và isolation hooks (`10` tests) | Thuần stdlib |
| `test_routing_and_android_evals.py` | Kiểm thử khóa SHA-256, schema, 0 trùng lặp `V5_ROUTING_AND_ANDROID_EVALS.json` (`28` ca), heuristic routing offline và đồng bộ `policies/skill-routing.md` (`3` tests) | Thuần stdlib |
| `test_v51_hardening_regressions.py` | Kiểm thử hồi quy filesystem thật cho các phát hiện Codex Round 3 (`R3-01..R3-11`: rollback retry, bảo toàn concurrent edits, `rollback_force`, `kb_mutex`, clean-tree/preflight, lexical root, private hooks, smoke ledger & ZIP guard; `8` tests; tổng **`265`** tests toàn thư viện) | Thuần stdlib |

## Các bài test KHÔNG đóng gói / `NOT TESTED` / `BLOCKED` trong bản standalone

- `test_rc2_codex_benchmark_counter.py`, `test_rc2_round3_agy_crosscheck.py` & `test_sa13_codex_probe.py`: `3` tệp test phụ thuộc harness nội bộ staging (`NOT BUNDLED` trong bản release người dùng; đã đính chính danh sách đầy đủ theo errata Round 2 `F-19`).
- Biên dịch LaTeX (`pdflatex`), LibreOffice live (`soffice`), firmware ESP32 (`idf.py`), STM32 (`arm-none-eabi-gcc`), nạp phần cứng thật ESP32/STM32/FPGA: **`NOT TESTED`** (thiếu SDK/phần cứng).
- `15/92` prompt `Locked92` (`V5-39..V5-53`) & Codex CLI Round 3 (`5.0.0-db4`, sau `NO-GO` ở Round 1 & Round 2): **`BLOCKED`** do hết credit workspace (bản vá `R2-01..R2-23` và hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` đã được Antigravity tự kiểm chứng **`243/243 PASS`** trên Windows gồm `1/1` bài NTFS hardlink chạy ngoài AppContainer + `10/10` `test_db4_followup.py`, nhưng chưa qua tái kiểm toán độc lập Round 3).
