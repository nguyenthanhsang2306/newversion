# Báo cáo Hardening `V5.0-RC3-Hardened` (`RC3_HARDENING_REPORT.md`)

**Ngày hoàn tất:** `2026-12-23`
**Phiên bản:** `V5.0-RC3-Hardened` *(nhánh gia cố kỹ thuật trên `V5.0-RC3` — KHÔNG đổi thành `V5.0 Stable`, KHÔNG bắt đầu `RC4`, KHÔNG thay thế `V4.1`)*

## 1. Xác minh Baseline & Cô lập dữ liệu

- **Gói `V5.0-RC3` gốc (bảo toàn 100%):** `Personal-AI-Skills-Library-V5.0-RC3.zip` (`1,014,652` bytes, `338` tệp), SHA-256 `e3758319e9b53e7fa4f19a0f8005d135dfdfb42e491f82fabf67606a2876c10f`.
- **`skills/` gốc:** SHA-256 `fae87cf67b9bec40aae63b5783bee05b5cb7f11649248cfddfcaa4607f5fa868`.
- **Bộ prompt khóa (SHA-256 bất biến):**
  - `evals/eval_91_prompts_unified.json`: `06de48690220932c284f397ec0884d91ad6ee9da97ee89ac32f6a4c54f9c8ccb`
  - `evals/rc3_holdout_prompts.json`: `6d6a01f89756cd1fbab6093304ed93e6b2b27397b1a5eec4c695dee493d7bedc`
  - `evals/V5_48_prompts.jsonl`: `0767f5f08b8f2172d6a2f3fc7de022781c531e9b6bacd9606cffc6cff98d9c6a`
- Toàn bộ chỉnh sửa diễn ra trong bản sao staging độc lập; bản gốc `V4.1`, backup `V4.1`, `RC2 snapshot`, `candidate/` và `V5.0-RC3` gốc không bị chỉnh sửa.

## 2. Tóm tắt thay đổi theo Phase (1–8)

1. **Phase 1 (Report Verification & TDD Red):** Lập bảng `CG-01..CG-11` (`docs/CHATGPT_FINDINGS_RESOLUTION.md`). Viết `tests/test_rc3_hardening.py` tái hiện `6/6` failures trước khi vá (`CG-01` JSON strict leak, `CG-02` username path leak, `CG-03` Markdown parser & dot-path, `CG-04` workspace scopes).
2. **Phase 2 (`token-budget-guard/scripts/context_opt.py`):**
   - Tách `--format` khỏi redaction policy (`redact=True` mặc định ở cả `json` và `compact`).
   - Thêm `--raw-source` opt-in tường minh trên `read-guard`/`symbols` (cấm ghép với `--redaction-mode`; tắt `allow_abbrev=False` trên mọi parser nên `symbols --raw` bị từ chối với mã thoát `2`).
   - Thêm `--path-mode relative|basename|absolute` (mặc định `relative`, lexical không gọi `resolve()` trên UNC/foreign, redaction cả tên file metadata/stub/warning/footer/`repo-delta`).
   - Quét chuỗi nháy trước bước thế token (`ghp_`/`[REDACTED_...]`), hỗ trợ tiền tố chuỗi Python (`r`/`f`/`b`/`rf`), giá trị xuống dòng có dòng trống, chuỗi adjacent literal, giữ căn dòng chính xác cho multiline mở nháy ở dòng sau.
   - Ghi `--raw-out` nguyên tử (temp + verify + `os.replace`, chặn symlink/reparse), kiểm tra kiểu dữ liệu nghiêm ngặt cho `handoff-pack`, gắn nhãn `redaction_mode=diagnostic` khi bật `diagnostic`.
3. **Phase 3 & 4 (`tests/test_release_integrity.py`):**
   - Thay regex Markdown bằng bộ phân tích bỏ qua backtick/tilde fenced code, indented code, blockquoted fence, inline code spans cấp paragraph; hỗ trợ nested images, reference links, `<path>`, `%20`, tiếng Việt, `#fragment`, escaped punctuation; chặn root escape và Windows dot-path normalization (`...`, trailing dots/spaces).
   - Tách rõ `standalone_release` (mặc định nghiêm ngặt, case-insensitive `FORBIDDEN_RELEASE_DIRS`, nested `.git` cả file và dir), `dev_workspace` (opt-in) và `audit_installed_project()` (single-component + containment + descendant reparse check).
   - Thêm kiểm tra `CHECKSUMS.sha256` nội bộ (bắt buộc khi `REQUIRE_INTERNAL_CHECKSUMS=1`) và fallback `pwsh` / `BLOCKED_ENVIRONMENT` **chỉ** trên non-Windows (Windows luôn FAIL cứng nếu thiếu/lỗi `powershell.exe`).
4. **Phase 5 (`scientific-dl-experiment-rigor`):** Gỡ giả định adapter-only và `ln(C)`/`loss -> 0` cứng; bổ sung kiểm tra identity/multiplicity optimizer, zero-grad init (LoRA), slice/buffer immutability cho expanding head, ma trận sanity theo cấu hình, tách Oracle vs Deployable, gắn nhãn `[Measured]`/`[Simulated]`/`[Estimated]` và cột `Protocol`/`Provenance`/`FWT`/`Raw Seeds` trong `experiment-log-template.md`.
5. **Phase 6 (Audit 33 skills):** Đồng bộ 6 mức bằng chứng phần cứng (`Assumption`, `Datasheet verified`, `Static analysis`, `Compiled`, `Simulated`, `Hardware verified`) trên cả 5 skill phần cứng; bổ sung guard riêng tư ảnh/video và nhãn `NOT MEASURED`/`MISSING` trong `computer-vision-workflow`. Giữ nguyên byte-for-byte 25 skill còn lại (gồm 7/7 Apache-2.0).
6. **Phase 7 (`evals/RC3_SUPPLEMENTARY_EVALS.json`):** Thêm bộ `24` prompt độc lập (SHA-256 `337d40b0c739a72ed46f1c934921b6f4a1133530bede1f53783d19fa4b591dbc`, `0` trùng lặp với `Locked92`/`Holdout30`, `5` ca có `docx` làm primary gồm `4` chuyên biệt + `1` liên ngành, `ZERO_PRIMARY_AFTER_SUP: []`). Chạy benchmark offline với **ledger tươi riêng biệt** cho JSON vs compact (`read-guard_first` `-6.15%`, `symbols_outline` `-75.14%`, `compress-log_pytest` `-23.28%`, `repo-delta_initial` `-43.96%`, `handoff-pack` `-30.59%`).
7. **Phase 8 (E2E trên bản sao độc lập ngoài repo gốc):**
   - CLI core (`List`, `ListPresets`, `Info`, `RejectGlobal`, `WhatIf`, `VietnameseMenu`): **`6/6 PASS`**.
   - Preview (0 mutation): **`24/24`** canonical, **`14/14`** aliases, **`11/11`** legacy.
   - Full lifecycle (`Preview -> Install -> Verify -> Backup -> Idempotent -> Remove -> Restore -> Verify`): **`13/13`** priority presets PASS.
   - Safety (`SharedSkillPreserved`, `UnmanagedRemoveRefused`, `ModifiedSkillPreserved`, `ExactRollback`, `RecoverInterrupted`): **`5/5 PASS`**.
   - Paths (Vietnamese diacritics, spaces, Windows 8.3 short path, long path dir `len=153`, non-Git, Git repo, Git linked worktree): **`7/7 PASS`**.
   - Native discovery: **`UNVERIFIED`** (Antigravity thiếu headless CLI; Codex không chạy live discovery).

## 3. Phản biện độc lập Codex CLI (2 vòng, `gpt-6.3-astra`, `xhigh`, `read-only`)

- **Round 1:** `0 P0`, `6 P1` (`R1-01..R1-06`), `24 P2` (`R1-07..R1-29`, `R1-35`), `5 P3` (`R1-30..R1-34`) = **`35` findings**. Verdict: `REQUEST CHANGES`.
- **Antigravity Remediation + Round 2 (Final — KHÔNG mở Round 3):**
  - `CLOSED`: **`15`** (gồm **`R1-04`** P1, **`R1-06`** P1, `R1-07`, `R1-09`, `R1-10`, `R1-15`, `R1-21`, `R1-25`, `R1-26`, `R1-27`, `R1-30..R1-34`).
  - `PARTIALLY_CLOSED`: **`16`** (gồm residual của 4 P1: `R1-01`, `R1-02`, `R1-03`, `R1-05`; và `R1-08`, `R1-12..R1-14`, `R1-16..R1-20`, `R1-22`, `R1-24`, `R1-28`).
  - `STILL_OPEN`: **`1`** (`R1-23` — staging khi kiểm Round 2 chưa có `CHECKSUMS.sha256`; **đã xử lý khi đóng gói release** kèm `REQUIRE_INTERNAL_CHECKSUMS=1`).
  - `DEFERRED / DOCUMENTED`: **`3`** (`R1-11` phạm vi metadata-only, `R1-29` phản ví dụ log 100% lỗi, `R1-35` fault-injection toàn diện trên cả 24 preset).
  - **Phán quyết Round 2 của Codex:** `Controlled personal use: YES` · `Default personal use (unrestricted sensitive inputs): NO` · `GitHub Private: CONDITIONAL` · `GitHub Public: HOLD` · `Full replacement of V4.1: NO`.

## 4. Bản vá sau Round 2 của Antigravity (KHÔNG do Codex xác nhận lại)

Tuân thủ giới hạn tối đa **2 vòng Codex** (không mở vòng 3), Antigravity đã vá trực tiếp các residual P1 + `R1-14` mà Codex Round 2 tái hiện trong `context_opt.py` và bổ sung test hồi quy `test_post_round2_p1_and_line_alignment_residuals`:
- `R1-01`: lọc bỏ symbol Python AST mà dòng định nghĩa đã bị strict scanner che mất (`# password="unclosed\ndef PRIVATE_MARKER():`).
- `R1-02` & `R1-05`: siết `SECRET_POST_PATTERNS` che nốt phần hậu tố sau `[REDACTED_...]` khi có ký tự nối tiếp (`token=ghp_....PRIVATE_TAIL`, `password=[REDACTED_SECRET]PRIVATE_TAIL`, `token=ghp_....SIDE_MARKER.log`).
- `R1-03`: cho phép nhiều dòng trống giữa `[:=]` và quote mở, nối adjacent Python literals (`r"prefix" "PRIVATE"`), và bao hết Python 3.12 nested f-string quote cùng dòng.
- `R1-14`: chỉ đếm newline sau quote mở (`text[m.end():accepted_end]`) để không nhân đôi newline khi quote nằm ở dòng sau `password=`.
- `R1-23`: nhúng `CHECKSUMS.sha256` vào trong cây release và chạy `REQUIRE_INTERNAL_CHECKSUMS=1` trước khi đóng gói ZIP.

> **Lưu ý trung thực:** Các bản vá mục 4 đã qua unit test cục bộ của Antigravity nhưng **CHƯA được Codex CLI kiểm chứng lại** vì dừng đúng 2 vòng phản biện.

## 5. Kết quả kiểm thử trước và sau

| Giai đoạn | Unit & Integrity Tests | NTFS Hardlink | E2E Installer | Privacy Audit |
|---|---:|---:|---:|---:|
| **`V5.0-RC3` Original** | `84/84 PASS` (`83` AppContainer + `1` NTFS) | `1/1 PASS` | `14/14` Suite A lịch sử | `0` findings (`342` file) |
| **TDD Red (`CG-01..CG-04`)** | `6/6` failures tái hiện đúng | — | — | — |
| **Pre-Codex Hardened** | `92/92 PASS` (`91` AppContainer + `1` NTFS) | `1/1 PASS` | `FAILURES: 0` (`24/14/11/13/6/5/7`) | `0` findings (`342` file) |
| **Post-Round-1 Hardened** | `99/99 PASS` (`98` AppContainer + `1` NTFS) | `1/1 PASS` | *(installer không đổi)* | `0` findings (`342` file) |
| **Final Post-Round-2 Packaged** | `100/100` (kiểm chứng ở cổng đóng gói cuối — xem `RELEASE_NOTES.md`) | `1/1 PASS` | *(installer không đổi)* | `0` findings |
