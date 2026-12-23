# Changelog

## `V5.0-RC3-Hardened` — Final Promotion, Language Policy & Safe Upgrade (`2026-12-23`)

- **Promotion chính thức thay thế `V4.1`** tại gốc repository (sau khi sao lưu độc lập `V4.1` gồm `243` tệp, ZIP và Git bundle; giữ nguyên bản ZIP Hardened `3649679f...` đã được ChatGPT kiểm chứng).
- **Chính sách ngôn ngữ dùng chung (`English internal + Vietnamese default responses`):**
  - Thêm nguồn duy nhất `policies/language-policy.md` (`725` B, `100` từ, `~181.2` est. tok) và `AGENTS.md` (`839` B) ở gốc thư viện — `0` nhân bản hướng dẫn vào `33` skill (`7/7` Apache-2.0 giữ nguyên byte-for-byte).
  - `use-skills.ps1` tự cài `.agents/rules/language-policy.md` (Antigravity) và `AGENTS.md` (Codex CLI + Antigravity) qua giao dịch nguyên tử có hỗ trợ `-Rollback`; **không bao giờ ghi đè** `AGENTS.md` có sẵn của người dùng; hỗ trợ `-SkipLanguagePolicy`.
  - Thêm bộ đánh giá độc lập `evals/RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca `LANG-01..LANG-36`, `17` nhóm, khóa SHA-256, `0` trùng lặp với 4 bộ eval cũ). Xác nhận `3/3` smoke prompt trực tiếp trên Codex CLI.
- **Trạng thái & cơ chế nâng cấp an toàn (`-Upgrade`):**
  - Phân biệt rõ `library_version: "V5.0-RC3-Hardened"` trong `manifests/skills-manifest.json` và `presets/presets-index.json` (giữ nguyên nhãn bằng chứng lịch sử trong `test_records[]`), cập nhật schema Draft 2020-12 (hỗ trợ `managed_instructions`).
  - `tools/use-skills.ps1` phân biệt rõ `UP-TO-DATE`, `OUTDATED`, `MODIFIED`, `UNMANAGED`, `CONFLICT`, `MISSING`, `VERIFIED`; bổ sung cờ `-Upgrade` (có `-Preview`, backup nguyên tử, SHA-256 và `-Rollback`; từ chối ghi đè skill `MODIFIED` khi thiếu `-Force`). Thêm mục `13` vào `tools/use-skills-menu.ps1` (giữ UTF-8 BOM).
- **Đính chính số học & Git hygiene:** sửa tổng điểm rubric `8.01 / 10` → **`8.04 / 10`** (`8.038`) trong `docs/RC3_FINAL_RELEASE_DECISION.md`; ghi nhận bằng chứng kiểm chứng độc lập `RC3-Hardened-Independent-Review-VI.md` (trên ZIP `3649679f...`); gộp đầy đủ quy tắc loại trừ trong `.gitignore` mà vẫn giữ `4` fixture kiểm thử.

## `V5.0-RC3-Hardened` — Independent Review Hardening & Release Readiness (`2026-12-23`)

- Nhánh gia cố kỹ thuật dựa trên phản biện độc lập của **ChatGPT** (`RC3-Independent-Review-VI.md`, `11/11` mục `CG-01..CG-11`) và **Codex CLI** (`gpt-6.3-astra`, `xhigh`, `read-only`, **2 vòng** — không mở vòng 3). Giữ nguyên tuyệt đối `V4.1`, `V5.0-RC3` gốc (`e3758319...`), `Locked92`, `Holdout30` và `7/7` skill Apache-2.0.
- **`token-budget-guard/scripts/context_opt.py` (`CG-01`, `CG-02`, `R1-01..R1-05`, `R1-07..R1-16`, `R1-34`):**
  - Tách `--format` khỏi redaction policy (`redact=True` mặc định ở cả `json` và `compact`, kiểm tra `bool` nghiêm ngặt); thêm `--raw-source` opt-in tường minh (tắt `allow_abbrev=False`, chặn `symbols --raw`/`--ra`/`--raw-s`, cấm ghép `--redaction-mode`).
  - Thêm `--path-mode relative|basename|absolute` (mặc định `relative`, lexical không gọi `resolve()` trên UNC/foreign, redaction tên file metadata/stub/warning/footer/`repo-delta`, ghi rõ giới hạn metadata-only).
  - Quét chuỗi nháy trước bước thế token, hỗ trợ tiền tố chuỗi Python (`r`/`f`/`b`/`rf`), dòng trống JSON, ghi `--raw-out` nguyên tử (temp + verify + `os.replace`, chặn symlink/reparse), validate payload `handoff-pack`, gắn nhãn `redaction_mode=diagnostic`.
  - Bản vá hậu Round 2 (không do Codex xác nhận lại): đóng thêm các residual `R1-01` (AST Python trong comment unclosed), `R1-02`/`R1-05` (hậu tố unquoted `ghp_...`/`[REDACTED_...]`), `R1-03` (adjacent Python literals, Python 3.12 nested f-string quote, dòng trống JSON), `R1-14` (căn dòng khi mở nháy ở dòng sau).
- **`tests/test_release_integrity.py` (`CG-03`, `CG-04`, `CG-08`, `CG-09`):** thay regex Markdown bằng bộ phân tích bỏ qua inline code/fenced/indented/blockquote fence, chặn root escape và Windows dot-path (`...`, trailing dot/space); tách `standalone_release`/`dev_workspace`/`audit_installed_project()` (`R1-06` `CLOSED`); thêm kiểm tra `CHECKSUMS.sha256` nội bộ (`REQUIRE_INTERNAL_CHECKSUMS=1`); fallback `pwsh`/`BLOCKED_ENVIRONMENT` **chỉ** trên non-Windows.
- **Chất lượng 33 skills (`CG-05`, Phase 5–6):** cập nhật `scientific-dl-experiment-rigor` (gỡ giả định adapter-only và `ln(C)`/`loss -> 0`, kiểm tra optimizer multiplicity, zero-grad init, slice/buffer immutability, Oracle vs Deployable, cột `Protocol`/`Provenance`/`FWT`/`Raw Seeds`), đồng bộ 6 mức bằng chứng phần cứng trên 5/5 skill phần cứng, thêm guard riêng tư ảnh/video trong `computer-vision-workflow`.
- **Eval & Benchmark (`CG-06`, `CG-07`):** thêm `evals/RC3_SUPPLEMENTARY_EVALS.json` (`24` prompt, khóa SHA-256 `337d40b0...`, `5` ca `docx` primary, `0` trùng lặp với `Locked92`/`Holdout30`); đo lại benchmark offline `context_opt.py` với ledger tươi riêng biệt; phân loại rõ `185` bản ghi bằng chứng (`90` lịch sử + `89` doc/manifest/prompt + `6` test); ghi rõ `live_llm_tokens = NOT_REBENCHMARKED`.
- **Kiểm thử & Đóng gói:** `tests/test_rc3_hardening.py` (TDD red `6/6` → green), `100` unit/integrity tests (gồm NTFS hardlink ngoài AppContainer), E2E installer độc lập (`24/24` canonical, `14/14` aliases, `11/11` legacy, `13/13` priority E2E, `6/6` CLI, `5/5` safety, `7/7` paths, `FAILURES: 0`), `AUDIT_FINDINGS=0`, nhúng `CHECKSUMS.sha256` nội bộ vào gói `Personal-AI-Skills-Library-V5.0-RC3-Hardened.zip`.

## `V5.0-RC3` — Final Security Patch: `R3-03` (`STRICT` / `DIAGNOSTIC` Redaction Modes, `2026-12-23`)

- Theo quyết định của Người dùng sau khi tham khảo phản biện độc lập từ ChatGPT: **không chấp nhận rủi ro `R3-03` ở chế độ mặc định**. Chỉ thực hiện bản vá mục tiêu cho `R3-03` (không mở RC4, không thêm skill/repo, không live benchmark, không sửa V4.1, không gọi thêm vòng Codex).
- **Bổ sung 2 chế độ tường minh (`--redaction-mode strict|diagnostic`) trong `skills/token-budget-guard/scripts/context_opt.py`:**
  - **`strict` *(mặc định)*:** khi gặp chuỗi chứa secret chưa đóng dấu nháy, che toàn bộ nội dung mơ hồ phía sau bằng `[REDACTED_AMBIGUOUS_CONTENT]` mà vẫn giữ lại loại lỗi an toàn theo allowlist (`ERROR:`, `KeyError:`, `WARNING:`, `[ERR]`, `E (ts) [REDACTED_AMBIGUOUS_CONTENT]:`, `Lỗi:`, traceback boilerplate) và mã thoát (`exit code: 1`, `rc=137`).
  - **`diagnostic` *(opt-in tường minh)*:** giữ nguyên dòng chẩn đoán/khoa học và phép gán `key=value` cấp cao sau chuỗi nháy chưa đóng; gắn nhãn `redaction_mode=diagnostic` ở header compact; không bao giờ tự động hạ cấp từ `strict`; ledger v2 vẫn chỉ lưu hash (`0` plaintext); không gửi dữ liệu ra ngoài.
- **Thay đổi đặc tả kiểm thử (không xóa/làm yếu test bảo toàn lỗi):** tách rõ kiểm chứng `strict` vs `diagnostic` trong `test_rc3_round2_fixes.py` (`test_f02`) và `test_rc3_round3_fixes.py` (`test_r3_03`), đồng thời thêm lớp `TestR303StrictAndDiagnosticModes` kiểm thử toàn bộ phản ví dụ Codex Round 4 & Round 5 (`84/84 PASS`: `83/84` AppContainer + `1/1` NTFS hardlink `0.015s`).
- Giữ nguyên `skills/token-budget-guard/SKILL.md` (`3,204 B`) và `32/33` skill còn lại byte-identical; đồng bộ checksum `token-budget-guard` (`17e44c97...`) trong `manifests/skills-manifest.json`, cập nhật `SECURITY.md`, `README.md`, `token-optimization-protocols.md`, `docs/CODEX_FINAL_REVIEW.md`, `docs/INDEPENDENT_REVIEWS.md`.

## `V5.0-RC3` — Round 3 Targeted Defect Remediation (`2026-12-23`)

- Backup toàn bộ gói phát hành trước khi sửa tại bản sao lưu nội bộ ngoài gói (ZIP SHA-256 `29d78731...`, `337` tệp).
- **Khắc phục triệt để các phát hiện Round 3 (không mở RC4, không thêm skill/repo, không sửa V4.1, không chạy live benchmark):**
  - `R3-01`: Cô lập stdout engine trong `tools/use-skills-menu.ps1` bằng `| Out-Host` (hủy ghi đúng sau `-Preview` có output trước khi throw), bổ sung `[void](...)` cho các lệnh chỉ đọc, và thay `[IO.Path]::IsPathRooted` bằng `Test-FullyQualifiedPath` (chặn `D:project`, `\project`, `/project`, `D:\`, `\\?\D:\proj`); giữ nguyên UTF-8 BOM.
  - `R3-02`: Siết `_validate_ledger_dict()` trong `context_opt.py` kiểm tra nghiêm ngặt schema lồng nhau của `files` (v2 đầy đủ / v1 tối thiểu) và `repo_files` (chống traversal `..`, trường thừa, `schema_version` boolean, `repo_root` tương đối) đồng nhất ở cả `read-guard` và `repo-delta`.
  - `R3-03`: Thay regex multiline giới hạn `4,096` ký tự bằng bộ quét `_redact_quoted_assignments()` tuyến tính không giới hạn độ dài (hỗ trợ `'`, `"`, `'''`, `"""`), dừng trước dòng chẩn đoán/khoa học và phép gán mới để không nuốt dòng lỗi (`ERROR`, `exit code: 1`).
  - `R3-04`: `skills/docx/scripts/accept_changes.py` (giữ nguyên CRLF) kiểm tra no-op (`mtime_ns`/SHA-256) và xác thực OOXML ZIP sạch không còn thẻ tracked change (`w:ins`, `w:del`, `w:rPrChange`, v.v.) trong `word/*.xml` trước khi `os.replace`; tái sinh `patches/accept_changes_hardening.patch` và kiểm chứng round-trip forward/reverse khớp SHA-256.
  - `R3-06`: `tools/use-skills.ps1` (`-Verify`) bắt buộc có và khớp chính xác `implementation_version` + `release_version` (cập nhật `manifests/skills-manifest.schema.json`); `Get-RequiredSkills` và `Get-LedgerText` tính lại `required_safety_deps` khi `-Remove` để tránh giữ phụ thuộc cũ sau khi gỡ preset.
  - `R3-07`: `_is_reparse_or_link()` trong `context_opt.py` không nuốt `OSError`/`PermissionError` từ `os.lstat` trong `repo_delta()` (bảo toàn ledger, không báo `removed` giả).
  - `R3-08`: Đồng bộ bảng `AND`/`OR` trong `skills/token-budget-guard/references/token-optimization-protocols.md` khớp `recommend_mode()` (giữ nguyên `SKILL.md` `3,204 B`).
  - **Privacy regex (`tests/test_release_integrity.py`):** Chuyển danh sách định danh cá nhân/mã dự án nội bộ sang công cụ audit nội bộ ngoài gói, xuất `BANNED_PATTERNS` tổng quát và bỏ tự loại trừ để quét 100% file trong gói.
- **Kiểm chứng:** Bổ sung `tests/test_rc3_round3_fixes.py` (tái hiện 41 failures trước khi vá → `81/81 PASS` sau khi vá: `80/81` AppContainer + `1/1` NTFS hardlink), đồng bộ checksum `skills/docx` và `skills/token-budget-guard` trong `manifests/skills-manifest.json` và `manifests/third_party_audit.json`.
- **Phản biện sau sửa (Codex CLI Round 4 & Round 5, `gpt-6-sol`, `high`, `-s read-only`):** Round 4 tái mở `R3-03` (`P1`) trên 5 ca chuỗi nháy chưa đóng; Antigravity vá fail-closed dòng nối tiếp trong `context_opt.py` và mở rộng test (`81/81 PASS`, `skills/` SHA-256 `86ae4527...`). Round 5 xác nhận cả 5/5 ca Round 4 `VERIFIED_CLOSED`, `339/339` checksum, `338/338` ZIP parity, `7/7` `test_release_integrity.py`, `0` P0/P2/P3 mới; giữ bất đồng duy nhất về 2 ca đối kháng ranh giới từ vựng `ERROR: SECOND_SECRET` và `key='SECOND_SECRET'` (ghi rõ trong `SECURITY.md` & `docs/CODEX_FINAL_REVIEW.md`). Không sửa code sau Round 5.

## `V5.0-RC3` — Independent Codex Review 3-Round Audit (`2026-12-23`)

- Hoàn tất phản biện độc lập 3 vòng với Codex CLI (`gpt-6.3-astra`, `xhigh`, `-s read-only`, không sửa file, không mở RC4, không thay V4.1).
- **Sửa đổi Round 2 (trước Round 3):** xử lý `15 ACCEPT`, `4 PARTIALLY ACCEPT`, `1 DEFER` trên `F-01..F-20` (`context_opt.py`, `accept_changes.py` + `accept_changes_hardening.patch`, `use-skills.ps1`, `tools/use-skills.ps1`, `tools/use-skills-menu.ps1` UTF-8 BOM, `.gitignore`, `.gitattributes`, `LICENSE.txt` cho `2` skill Mindrally, `skills-manifest.schema.json`, `evidence_origin` trên `183/183` records, thêm `tests/test_rc3_round2_fixes.py`). `token-budget-guard/SKILL.md`: `3,073 B → 3,204 B` (`+131 B`, tổng `+229 B` so với live `2,975 B`).
- **Kiểm chứng Round 2:** `72/72` unit tests PASS (`71/72` AppContainer + `1/1` NTFS hardlink), clean Git clone (`core.autocrlf=true`) PASS (`0` ignored, `4/4` fixtures, `0` SHA mismatch, `72/72` trong clone).
- **Ghi nhận Round 3 (`docs/CODEX_FINAL_REVIEW.md`):** code/skill/test giữ nguyên 100% sau Round 3; Codex phán quyết `CONDITIONAL PASS` cho `Controlled Use` only, `NOT READY` cho `Default Use`/`Full Replacement`, `HOLD` cho `GitHub Private`/`Public` (các điểm mở `R3-01..R3-04`, `R3-06`, `R3-07`, privacy regex `tests/test_release_integrity.py` và `AND`/`OR` trong `token-optimization-protocols.md`; metadata `R3-05`/`R3-08` đã đồng bộ).

## `V5.0-RC3` — Standalone Controlled-Use Release (`2026-12-22`)

### Chấp nhận & Đóng gói độc lập
- Chấp nhận **`V5.0 RC3`** ở mức **`CONTROLLED USE`** (không thay thế V4.1, không phát triển RC4).
- Đóng gói thư viện độc lập không phụ thuộc thư mục staging: root launcher `use-skills.ps1`, menu tương tác tiếng Việt `tools/use-skills-menu.ps1` (`12` chức năng + `0. Thoát`), `QUICKSTART.md`, `examples/`, `presets/presets-index.json`, `docs/`, `tests/test_release_integrity.py`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `SECURITY.md`, `.gitignore`.
- **Khắc phục P2 metadata lag:** Cập nhật `manifests/skills-manifest.json` và `skills-manifest.schema.json` phân tách rõ `release_version`, `implementation_version` (`9` RC3, `16` RC2, `3` patched 3P, `5` V4.1 keep), `last_verified_version`, `verification_scope`, `environment` và giữ nguyên toàn bộ bản ghi lịch sử M4/RC2 (không đổi nhãn máy móc).
- **Dọn dẹp tính di động (3 dòng trong `skills/token-budget-guard/`):** loại bỏ tham chiếu thư mục staging nội bộ khỏi `scripts/context_opt.py` (`DEFAULT_EXCLUDES`), `references/powershell51-context-playbook.md` và `references/token-optimization-protocols.md`; mã băm cây `token-budget-guard` mới được ghi nhận trong `manifests/skills-manifest.json` và `RELEASE_MANIFEST.json`.

## `V5.0 RC3` — Adaptive Optimization & Discovery Refinement (`2026-12-22`)
- Nâng cấp `context_opt.py` thích ứng 5 chế độ (`DIRECT`, `COMPACT`, `COMPRESSED`, `INCREMENTAL`, `RAW`), `--format compact` (`-19.4%` đến `-75.8%` byte so với JSON), `recommend_mode()` + CLI `recommend`.
- Vá 2 lỗi P0 từ Codex Round 1 RCA: `--raw-out` từ chối ghi đè file nguồn/NTFS hardlink; `repo-delta` reset baseline khi đổi `repo_root` và bỏ qua chính file ledger trong `root`.
- Rút gọn `token-budget-guard/SKILL.md` xuống `3,073 B` (live benchmark chạy tại `2,975 B` trước khi thêm `+98 B` liên kết tương đối `SA-14`).
- Tinh chỉnh ranh giới 8 skill first-party không nhồi keyword.
- Live benchmark (`WL-01..07`, `n=1`): `-22.65%` total tokens vs RC2, `-11.59%` vs preopt, `+0.27%` uncached vs preopt, `-8.40%` trên workload lớn vs preopt.
- Discovery `Locked92`: `77/92` hoàn tất (`62/72 = 86.11%`, trần tối đa `77/87 = 88.51%`, `15` ca `BLOCKED: QUOTA_EXHAUSTED`); Holdout phụ trợ `23/24` (`95.83%`), `0/6` FA.

## `V5.0 RC2` — Hardening & Fair Benchmarking (`2026-12-22`)
- Đóng `UI-09` (bảo toàn `exit code 0/0/1`, warning, traceback, BibTeX/DOI), `UI-10a` (ledger v2 hash-only, `0` `snapshot_lines`, redact bí mật), `UI-10b` (chấm điểm độc lập + fairness gate + `5/5` NC), `SA-13` (fallback có kiểm soát), `UI-01` (vá `docx/scripts/accept_changes.py` dùng `TemporaryDirectory`), `UI-11` (`verification_evidence` trong manifest).

## `V5.0 M1–M5` — Initial V5 Architecture (`2026-12-22`)
- Mở rộng từ `23` skill (V4.1) lên `33` skill (`24` canonical presets, `14` aliases, `11` legacy presets); audit `25` repository GitHub (`1,432` external `SKILL.md`); triển khai `use-skills.ps1` giao dịch nguyên tử + rollback `4/4 = 100%`; kiểm thử `Suite A 14/14` và `Suite B 12/12`.

## `V4.1` — Baseline
- 23 skill cục bộ (`16` tự viết + `7` third-party Apache-2.0) và 11 preset nền tảng.
