# Báo cáo Kiểm thử `domain-skill-builder` (`DOMAIN_BUILDER_TEST_REPORT.md`)

**Ngày cập nhật:** `2026-12-24` · **Phiên bản:** `V5.0-RC3-Hardened` + `domain-skill-builder` (`5.0.0-db4` Local-First Provenance & Completion Hardening `LF-01..LF-05`)
**Môi trường:** Windows 11, PowerShell 5.1, Python `3.12.2` (`sqlite3 3.43.1` có FTS5, `PyYAML`, `pymupdf`; không có `jsonschema`/`tiktoken`/`pytest`/`soffice`/`pdflatex`/`idf.py`/`arm-none-eabi-gcc`), Node `v24.22.1`, npm/npx `11.19.1`.
**Quy tắc tái lập:** mọi lệnh Python đều chạy với `PYTHONDONTWRITEBYTECODE=1` và `python -B`.

---

## 1. Phân biệt rõ mức độ bằng chứng (`5.0.0-db4`)

| Nhóm kiểm tra | Trạng thái | Chi tiết thực tế |
|---|---|---|
| Kiểm tra toàn vẹn gói (`tests/test_release_integrity.py`, `REQUIRE_INTERNAL_CHECKSUMS=1`) | **8/8 PASS** | `34/25/14/11`, vòng phụ thuộc, SHA-256 `34/34` + `7/7` 3P, `412/412` entries trong `CHECKSUMS.sha256`, privacy/personal paths, Markdown links, cú pháp PowerShell 5.1 |
| Bộ nền (`tests/test_domain_skill_builder.py`) | **38 PASS** | `16` synthetic workspaces + `5` spec + `5` nhóm R2 + `12` R3 (`test_r3_01..test_r3_12`) |
| Bộ nâng cấp (`tests/test_domain_builder_research_upgrade.py`) | **39 PASS** | Group A–G + `11` Codex R2 gates + `7` Codex R3 remediation gates (`3` fixture `DEEP` có `research_question_ids`) |
| Bộ Local-First & Review Fixes (`tests/test_domain_builder_local_first_and_review_fixes.py`) | **60 PASS** | `test_lf01..lf15` (`15` kịch bản Local-First) + `test_f01..f05` (`5/5` Findings 01–05) + `6` ca `TestDb3ReviewFixesLF01ToLF05` (`control` + `LF-01..LF-05`) + `8` ca `TestCodexDb4Round1Remediation` + `21` ca `TestCodexDb4Round2Remediation` + `5` ca `TestDb4IndependentReviewFixes` (`DB4-01..DB4-04`, `R2-12`/`R2-15` portability) (tổng **`137`** domain-builder tests = `38 + 39 + 60`) |
| Kiểm thử độc lập ngoài repo (`run_review.py`: `test_db3_local_first_review.py` + `test_db4_local_first_review.py` + `test_db4_followup.py`) | **24/24 PASS (3/3 suites)** | Chạy trực tiếp 3 bộ test độc lập trên bản `5.0.0-db4` Follow-up: `test_db3_local_first_review.py` (`8/8 PASS`), `test_db4_local_first_review.py` (`6/6 PASS`), và `test_db4_followup.py` (`10/10 PASS`: 6 ca lỗi mới `RETRACTED`/`UNREVIEWED`/nested topics + 4 ca đối chứng) |
| Hồi quy toàn thư viện (`REQUIRE_INTERNAL_CHECKSUMS=1 python -B -m unittest discover -s tests -p "test_*.py" -v` + authorized NTFS hardlink run) | **243/243 PASS** | **`242/243` PASS** trong sandbox Windows (`0` lỗi/skip ngoài lỗi môi trường duy nhất `PermissionError: [WinError 5]` khi tạo hardlink `os.link` trong AppContainer tại `tests.test_rc3_codex_adaptive.CompactCLI.test_raw_out_cannot_overwrite_source_or_hardlink`) + **`1/1` PASS** khi chạy chính bài test Windows NTFS hardlink đó ngoài AppContainer (`0` skipped trên Windows; host Linux không chạy trực tiếp trong phiên này nhưng cô lập `R2-12` & fallback `BLOCKED_ENVIRONMENT` cho `R2-15` đã được kiểm chứng bằng unit test) |
| **4 Runnable Synthetic Demonstrations** (`examples/domain-skill-builder-demos/run_local_first_demos.py`) | **4/4 PASS** | **`SIMULATED_SYNTHETIC_FIXTURES`** tách riêng **`measured_script_results`**: `all_ready=true`, `all_vgs_valid=true`, `all_git_clean=true`, parity FTS5 & JSON fallback |
| Cài đặt cục bộ `use-skills.ps1` / `npx skills add` | **PS1 PASS / NPX OFFLINE 403** | `use-skills.ps1` kiểm thử trong suite + smoke test (`-List`, `-ListPresets`, `-Preset domain-builder`, `-Verify`) + hash SHA-256 `65ff96f7...`; `npx --yes skills add` trong sandbox offline bị `403` (bản `5.0.0-db4` Follow-up thăng cấp lên `main` phục vụ sử dụng cá nhân `CONDITIONAL GO`) |
| Discovery evals (`64` Locked + `40` Research Modes) | **LOCKED_OFFLINE_ONLY** | Khóa SHA-256 byte-identical (`b1409a1a...`, `44fb47ba...`); định tuyến offline `PASS`; **chưa** chạy LLM live |
| Đo token LLM thực tế (`actual_llm_tokens`) | **NOT_MEASURED** | Mọi số token dùng `ESTIMATED_CHARS_DIV_4` |
| Xác minh Codex CLI cho `5.0.0-db4` | **R1 & R2 DONE (`NO-GO`) / R3 BLOCKED** | Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`): Round 1 (`15m14s`, `NO-GO`: `36` findings), Round 2 (`15m5s`, `NO-GO`: `15 FIXED`/`21 PARTIAL` + `23` findings `R2-01..R2-23`). Antigravity đã xử lý toàn bộ `R2-01..R2-23` + bản vá hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` (`243/243 PASS`, `10/10` `test_db4_followup.py`); Round 3 bị chặn sau `6m56s` do hết credit workspace (không tự chạy lại phiên bị chặn) |

*(Ghi chú: Tệp harness phản biện ngoài repo lịch sử `test_db3_local_first_review.py` từ `5.0.0-db3` KHÔNG đóng gói trong repo độc lập; toàn bộ regression `LF-01..LF-05` nằm trực tiếp trong `TestDb3ReviewFixesLF01ToLF05` tại `tests/test_domain_builder_local_first_and_review_fixes.py` — `6/6 PASS`.)*

---

## 2. Bộ kiểm thử `tests/test_domain_skill_builder.py` (`38` tests)

- **16 Synthetic Workspaces (`test_01..test_16`):** môn học trống, ghi chú tiếng Việt, PDF/bài tập fallback, ML research, Continual Learning, ESP32-S3 CAM, STM32, FPGA SystemVerilog, Python software, GitHub docs + prompt injection, mixed HW+AI, cách ly custom/managed skills, offline/`UNAVAILABLE`, JSON fallback thiếu FTS5, tài liệu `CONFLICTING`, cập nhật 3 chiều + backup + rollback + state hỏng/foreign + `DRIFT_GENERATION_ID`.
- **5 Kiểm thử chuyên biệt:** FTS5 đối kháng (`ESP32-S3`, `C++`, `dien tu`, bảo toàn `USER-NOTES`), bảo mật/loại trừ file nhạy cảm, bản copy standalone ngoài repo, ma trận installer `domain-builder` (`1/2/6/6/10` + `-Skill` trước `-Preset` + `-Remove` từ chối unmanaged), khóa & uniqueness 64 prompt.
- **5 Nhóm Regression sau Codex Round 2:** `test_r2_01`, `test_r2_02`, `test_r2_03_to_r2_05`, `test_r2_06_r2_07_r2_14_r2_16`, `test_r2_08_r2_09_r2_11_r2_12_r2_13`.
- **12 Regression hậu Codex Round 3 (`TestCodexRound3Regressions`):**
  - `test_r3_01`: journal chứa đường dẫn tuyệt đối Windows bị từ chối khi rollback.
  - `test_r3_02`: standalone backup từ chối ghi đè sau khi user sửa file (`POST_COMMIT_MODIFIED`).
  - `test_r3_03`: `CONCURRENT_MODIFICATION` trước swap không ghi đè chỉnh sửa đồng thời.
  - `test_r3_04`: lỗi giữa phase `swapping` xóa đúng file KB mới tạo, giữ nguyên file người dùng không liên quan, đánh dấu journal `rolled_back`.
  - `test_r3_05`: `build_knowledge_index.py build` sau `apply_update` giữ `has_changes=False` và rollback vẫn thành công.
  - `test_r3_06`: `recover` thu hồi `.tx.lock` của PID đã chết nhưng vẫn từ chối PID đang chạy.
  - `test_r3_07`: skill chuyển sang `.agents/installed-skills.json` không bao giờ bị ghi đè `.domain-builder-meta.json`.
  - `test_r3_08`: skill bị user xóa nguyên thư mục không bị tự tạo lại khi `apply_update`.
  - `test_r3_09`: credential JSON và file `token.txt` bị chặn/redact (không false positive `token-budget-guard`, `privacy-and-token-efficiency.md`, `tokenizer.py`, `token: estimated`).
  - `test_r3_10`: thiếu `.agents/skills` fail-closed khi `snapshot --skills` hoặc khi `state.json` đang theo dõi skill.
  - `test_r3_11`: citation token boundary (`SRC-10` không thỏa `SRC-1`) và từ chối chỉ trích dẫn nguồn `REJECTED`/`UNAVAILABLE`.
  - `test_r3_12`: hai conflict nối tiếp trên cùng scope/path giữ nguyên cả hai file `.conflict.diff` nhờ `tx_id`.

*Giới hạn kiểm thử còn mở:* chưa tạo mock stress test riêng cho file > 10 MB OOM hay WAL `busy` (WAL `busy` đã được Codex Round 3 tự mock xác nhận `PASS` ở `R2-06`). AppContainer chặn tạo NTFS junction/hardlink nên `test_raw_out_cannot_overwrite_source_or_hardlink` chạy xác minh ngoài sandbox.

---

## 3. Kết quả 4 Demonstration Thực tế Mới (Nguồn công khai thật, sau hardening hậu Round 3)

*(Ghi chú: 3 demonstration lịch sử `run_demos.py` `3/3 PASS` trước nâng cấp được giữ làm mốc so sánh nền; bảng dưới là kết quả chạy mới từ đầu trên các repo Git sạch.)*

| Demo & Độ sâu | Phương thức cài | Nguồn & Mức đọc | Truy xuất FTS5 & JSON Fallback | Generated Skills & KB Size | Diff & Git |
|---|---|---|---|---|---|
| **Demo 1 (`QUICK` — Digital Logic Design)** | Standalone Python + `git_privacy.py` | `5` nguồn (machine: `5 READ_FULL`, semantic: `5 REVIEWED` → `5 FULL_REVIEWED`; `0 METADATA_ONLY`), `4` claims (`CLM-03`=`INFERENCE`/`DERIVED`), `99` pages (`34+35+30`) | `10/10` checks (`FORMULA`, `CONCEPT`, `example` Setup Slack, `SOURCE_LOOKUP`->`SRC-05`, out-of-scope->`INSUFFICIENT_KNOWLEDGE`), `UNVERIFIED: 0` | `domain-digital-logic-tutor` (`1,908` B); KB `5,556` B (`~1,385.5` est. tok), `index.md` `1,058` B | `git status --short == ""` (`PROTECTED`) |
| **Demo 2 (`STANDARD` — ESP32-S3 Camera)** | `tools/use-skills.ps1 -Preset domain-builder -SkipLanguagePolicy` | `8` nguồn (machine: `6 READ_FULL`, `2 READ_PARTIAL`; semantic: `4 REVIEWED`, `4 PARTIALLY_REVIEWED` → `4 FULL_REVIEWED`, `4 PARTIAL_REVIEWED`), `4` claims, `262` pages (`42+220`) | `10/10` checks (`TROUBLESHOOTING`, `CONCEPT`, `IMPLEMENTATION`, `SOURCE_LOOKUP`->`SRC-02`, out-of-scope->`INSUFFICIENT_KNOWLEDGE`), `UNVERIFIED: 0` | `domain-esp32s3-camera-firmware` (`1,736` B), `domain-esp32s3-camera-troubleshooting` (`1,680` B); KB `7,492` B (`~1,861.0` est. tok) | `git status --short == ""` (`PROTECTED`) |
| **Demo 3 (`DEEP` — PEFT Continual Learning)** | `tools/use-skills.ps1 -Skill domain-skill-builder` | `16` nguồn (machine: `16 READ_FULL`; semantic: `11 REVIEWED`, `5 PARTIALLY_REVIEWED` → `11 FULL_REVIEWED`, `5 PARTIAL_REVIEWED`; gồm 8 full PDFs + `SRC-12`/`SRC-12B`/code repos), `6` claims (`CLM-06`=`PROJECT_POLICY`), `153` pages | `10/10` checks (`algorithm`->`SRC-14`, `DOI của InfLoRA là gì?`->`SRC-06` Top-1, `FORMULA` BWT, `IMPLEMENTATION` RanPAC, out-of-scope->`INSUFFICIENT_KNOWLEDGE`), `UNVERIFIED: 0` | `domain-peft-cl-architecture` (`1,859` B), `domain-peft-cl-evaluation` (`1,652` B; `3,511` B tổng); KB `9,157` B (`~2,281.8` est. tok) | `git status --short == ""` (`PROTECTED`) |
| **Demo 4 (`QUICK -> STANDARD -> DEEP` — PEFT-CL)** | Incremental `upgrade-depth` + `apply-update` (`txs=2`) | `3 -> 6 -> 12` nguồn (cuối: machine `12 READ_FULL`; semantic `9 REVIEWED`, `3 PARTIALLY_REVIEWED` → `9 FULL_REVIEWED`, `3 PARTIAL_REVIEWED`; reuse `3/3` -> `6/6`), `1 -> 3 -> 4` claims, `131` pages | `4/4` (Q) -> `6/6` (S) -> `8/8` (D) 100% nhất quán 2 backend; `UNVERIFIED: 0` | `domain-peft-cl-quick` (`SKILL.md`: `1,071` B; tổng skill dir `1,140` B gồm `user_notes.md` `69` B bảo toàn qua **2** giao dịch `apply-update`) | `git status --short == ""` (`PROTECTED`) |

---

## 4. Kết quả 4 Synthetic Local-First Demonstrations (`5.0.0-db4`, `examples/domain-skill-builder-demos/run_local_first_demos.py`)

**Phân biệt dữ liệu đầu vào vs kết quả đo:** toàn bộ đầu vào là **`SIMULATED_SYNTHETIC_FIXTURES`** trong `examples/domain-skill-builder-demos/fixtures/`, còn số liệu bên dưới là **`measured_script_results`** chạy bằng Python (`all_ready=true`, `all_vgs_valid=true`, `all_git_clean=true`, token theo **`ESTIMATED_CHARS_DIV_4`**, `actual_llm_tokens = NOT_MEASURED`):

| Metric đo được | Demo 1: Digital Logic (`QUICK`, Mode B) | Demo 2: ESP32-S3-N16R8 (`STANDARD`, Mode E) | Demo 3: PEFT-CL (`DEEP`, `Q->S->D`) | Demo 4: Software Repo (`STANDARD` + Mode H) |
|---|---|---|---|---|
| **Depth & Readiness** | `QUICK_COMPLETE` (`ready=true`, `vgs=true`) | `STANDARD_COMPLETE` (`ready=true`, `vgs=true`) | `QUICK->STANDARD->DEEP_COMPLETE` (`ready=true`, `pymupdf=true`) | `STANDARD_COMPLETE` (`ready=true`, `idempotent=true`) |
| **1. Primary Coverage** | `2/2` (`SRC-SYL`, `SRC-LEC`) | `2/2` (`SRC-SDK`, `SRC-WIRE`) | `2/2` (`SRC-PDF`, `SRC-CODE`) | `1/1` (`SRC-CODE`) |
| **2. Required Primary Topics** | `2/2` (`clock skew`, `karnaugh map`; `missing=[]`) | `2/2` (`esp32-s3`, `octal psram`) | `2/2` (`subspace lora`, `forgetting bwt`; `missing=[]`) | `1/1` (`trainer batch`) |
| **3. Primary Citation Checks *(Mechanical Scope)*** | `lf03_probe_blocked=true` (`0` vi phạm cơ học; semantic entailment chưa chứng minh tự động) | `0` vi phạm cơ học | `0` vi phạm cơ học | `0` vi phạm cơ học |
| **4. Supplementary Relevance** | `off_topic_claims=0` | `cache/` = `EXTERNAL_DOWNLOADED_LOCAL` | `15` externals (`8` mirrors deduped) | `stale_mappings_detected=1` (`EXT-UP`) |
| **5. Knowledge-Gap Resolution** | `EXT-STD -> [GAP-DLD-01]` | `EXT-DS -> [GAP-HW-SAFE]` | `GAP-CL-BASE` resolved | `GAP-SW-01` resolved & reassessed |
| **6. Unsupported Claims** | **`0`** | **`0`** *(`unsafe_claim_probe_blocked=true`)* | **`0`** | **`0`** (`CLM-SW-01`, `CLM-SW-SUP` invalidated on change) |
| **7. Conflict & Safety** | `active_conflicts=3` (search `6`) | `safety_override_sources=["SRC-WIRE"]`, `safety_warnings=4` | `0` active conflicts | Diff tracked, `tx_status=COMMITTED` |
| **8. Retrieval by Role (FTS5/Fallback)** | Top-1 `PRIMARY_USER_MATERIAL`, `local_only_leaks=0` | `substantive=1`, `local_only_results=2`, `safety_warnings=4` | Top-1 `PRIMARY_USER_MATERIAL`, `dedup_ext=8`, `local_only_supp=0` | Top-1 `PRIMARY_USER_MATERIAL` |
| **9. Local-Attribution Checks *(Mechanical Scope)*** | **`0`** vi phạm cơ học *(`lf03_probe_blocked=true`)* | **`0`** vi phạm cơ học | **`0`** vi phạm cơ học | **`0`** vi phạm cơ học |
| **10. KB / Skill Tokens (`ESTIMATED_CHARS_DIV_4`)** | KB `25,046` ch (`6,261.5` est); skill `1,006` ch (`251.5` est) | KB `26,501` ch (`6,625.25` est); skill `1,021` ch (`255.25` est) | KB `143,955` ch (`35,988.75` est); skill `962` ch (`240.5` est) | KB `33,012` ch (`8,253.0` est); `user_notes.md` preserved (`idempotent=true`) |
| **Git Privacy (`git status --short`)** | `""` (`git_clean=true`) | `""` (`git_clean=true`, `.gitignore` excludes `cache/`) | `""` (`git_clean=true`, `user_notes.md` preserved) | `""` (`git_clean=true`, `user_notes.md` preserved) |

*(Ghi chú: Actual LLM billing tokens ở mọi demo là **`NOT_MEASURED`**; mọi kiểm tra mục 3 và 9 chỉ xác minh cơ học theo `source_role`/citation/provenance, không thay thế thẩm định semantic entailment.)*

---

## 5. Số đo đóng gói hiện tại (`5.0.0-db4`)

- `domain-skill-builder`: **`31` tệp, `740,064` B** (`SKILL.md`: `5,696` B, `references/`: `12` tệp / `74,410` B, `scripts/`: `10` tệp / `647,704` B, `templates/`: `8` tệp / `12,254` B).
- `tree_sha256`: `65ff96f7723df587822c95f9acbc56d0abc6ec4a3f00f675a796e94e6c353480`.
- `SKILL.md` tokens (`ESTIMATED_CHARS_DIV_4`): `description` `54` từ (`117` T1 est. tok), trimmed body `5,139` chars = `~1,284.75` est. tok (`<= 1,300`).
- `33/33` skill cũ (`279/279` tệp) và `7` bộ eval (`DOMAIN_BUILDER_DISCOVERY_EVALS.json`, `DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json`, `eval_91_prompts_unified.json`, `rc3_holdout_prompts.json`, `RC3_LANGUAGE_POLICY_EVALS.json`, `RC3_SUPPLEMENTARY_EVALS.json`, `V5_48_prompts.jsonl`) giữ nguyên byte-identical; `tools/use-skills-menu.ps1` giữ nguyên UTF-8 BOM (`ef bb bf`).
