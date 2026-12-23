# Standalone Regression & Integrity Tests (`tests/`)

Chạy toàn bộ kiểm thử offline độc lập từ thư mục gốc thư viện (không cần thư mục staging, không cần Internet, không dùng Codex credit):

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## Các bộ test đi kèm

| Tệp test | Phạm vi | Ghi chú |
|---|---|---|
| `test_release_integrity.py` | Kiểm tra `33/24/14/11`, vòng phụ thuộc, SHA-256 `33/33` + `7/7` 3P, không cache/symlink/`.git`, pattern tổng quát cấm đường dẫn cá nhân/staging (quét 100% file, không tự loại trừ), liên kết Markdown và cú pháp PowerShell | Chạy thuần offline |
| `test_context_opt.py` | Kiểm thử cơ bản `context_opt.py` | Thuần stdlib |
| `test_rc2_agy_context_opt.py` | Kiểm thử bảo mật/bảo toàn RC2 (`UI-09`, `UI-10a`) | Thuần stdlib |
| `test_rc2_codex_context_opt.py` | Kiểm thử v2 hash-only ledger, redaction, CRLF | Thuần stdlib |
| `test_rc3_agy_adaptive.py` | Kiểm thử adaptive RC3, Unicode tiếng Việt, compact mode | Dùng `tests/fixtures/synthetic_repo/` |
| `test_rc3_codex_adaptive.py` | Kiểm thử `recommend_mode()`, compact output, 2 bản vá P0 (`--raw-out` hardlink, `repo-delta`) | Bài `os.link` cần quyền NTFS tạo hardlink (có thể trả `WinError 5` trong Windows AppContainer hạn chế) |
| `test_soffice_hardening.py` | Kiểm thử vá cô lập profile LibreOffice (`docx`/`pptx`/`xlsx`) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_accept_changes_hardening.py` | Kiểm thử vá `docx/scripts/accept_changes.py` (`UI-01` + `F-07` staged atomic replace + `R3-04` OOXML sạch) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_rc3_round2_fixes.py` | Kiểm thử hồi quy Round 2 Codex review (`F-01`, `F-02`, `F-03`, `F-04`, `F-08`, `F-09`, `F-10`, `F-11`, `F-12`) | Thuần stdlib + PowerShell 5.1 |
| `test_rc3_round3_fixes.py` | Kiểm thử hồi quy Round 3 Codex review (`R3-01..R3-04`, `R3-06..R3-08`, privacy regex tổng quát) | Thuần stdlib + PowerShell 5.1 |

## Các bài test KHÔNG đóng gói / `NOT TESTED` / `BLOCKED` trong bản standalone

- `test_rc2_codex_benchmark_counter.py`, `test_rc2_round3_agy_crosscheck.py` & `test_sa13_codex_probe.py`: `3` tệp test phụ thuộc harness nội bộ staging (`NOT BUNDLED` trong bản release người dùng; đã đính chính danh sách đầy đủ theo errata Round 2 `F-19`).
- Biên dịch LaTeX (`pdflatex`), LibreOffice live (`soffice`), firmware ESP32 (`idf.py`), STM32 (`arm-none-eabi-gcc`), nạp phần cứng thật ESP32/STM32/FPGA: **`NOT TESTED`** (thiếu SDK/phần cứng).
- `15/92` prompt `Locked92` (`V5-39..V5-53`) & Codex CLI Round 3 cross-review: **`BLOCKED`** do hết credit Codex trước thời điểm đóng gói.
