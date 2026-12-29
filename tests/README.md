# Standalone Regression & Integrity Tests (`tests/`)

Chạy toàn bộ kiểm thử offline độc lập từ thư mục gốc thư viện (không cần thư mục staging, không cần Internet, không dùng Codex credit):

```powershell
$env:REQUIRE_INTERNAL_CHECKSUMS = "1"
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## Điều kiện môi trường tối thiểu (`Prerequisites`)

- **Python 3.12+** (tương thích 3.10+) và **Windows PowerShell 5.1+** (hoặc `pwsh` trên Linux/macOS cho kiểm thử installer & syntax).
- **`PyYAML` (`pyyaml`):** **bắt buộc** cho fail-closed parsing file workflow `.github/workflows/*.yml` trong `dev_workspace` (`tools/update_release_metadata.py`, `tests/test_release_integrity.py`, `tests/test_ci_and_scopes.py`, `tests/test_maintenance_tools.py`, `tests/test_v511_closure_remediation.py`), và cho `use-skills.ps1 -Info` / validation frontmatter YAML.
- **`PyMuPDF` (`pymupdf`):** bắt buộc cho các bài kiểm thử trích xuất PDF trong `domain-skill-builder` (`test_domain_builder_*`).

Cài nhanh các gói tối thiểu trong virtualenv cục bộ (CI chạy `python -m pip install pymupdf pyyaml`):

```powershell
python -m pip install pymupdf pyyaml
```

## Các bộ test đi kèm

| Tệp test | Phạm vi | Ghi chú |
|---|---|---|
| `test_release_integrity.py` | Kiểm tra `34/25/14/11`, đồng bộ `tools/office_common/`, vòng phụ thuộc, SHA-256 `34/34` + `7/7` 3P, không cache/symlink/nested `.git`, nhận diện 3 phạm vi (kể cả Git worktree `.git` file & dev copy thiếu `.git`), R3-04 quét đệ quy `.github` trong `.agents/`, pattern cấm đường dẫn cá nhân/staging, liên kết Markdown và cú pháp PowerShell | Thuần stdlib + `PyYAML` (khi ở `dev_workspace`) |
| `test_language_policy_and_upgrade.py` | Kiểm thử chính sách ngôn ngữ dùng chung, `AGENTS.md` gọn `<= 1.5 KB`, cài/verify/upgrade/rollback `.agents/policies/skill-routing.md` & bảo toàn `AGENTS.md` người dùng | Thuần stdlib + PowerShell 5.1 |
| `test_context_opt.py` | Kiểm thử cơ bản `context_opt.py` | Thuần stdlib |
| `test_rc2_agy_context_opt.py` | Kiểm thử bảo mật/bảo toàn RC2 (`UI-09`, `UI-10a`) | Thuần stdlib |
| `test_rc2_codex_context_opt.py` | Kiểm thử v2 hash-only ledger, redaction, CRLF | Thuần stdlib |
| `test_rc3_agy_adaptive.py` | Kiểm thử adaptive RC3, Unicode tiếng Việt, compact mode | Dùng `tests/fixtures/synthetic_repo/` |
| `test_rc3_codex_adaptive.py` | Kiểm thử `recommend_mode()`, compact output, 2 bản vá P0 (`--raw-out` hardlink, `repo-delta`) | Bài `os.link` cần quyền NTFS tạo hardlink (có thể trả `WinError 5` trong Windows AppContainer hạn chế) |
| `test_rc3_hardening.py` | Kiểm thử làm cứng RC3 (`--raw-source` redaction, `--format json`, symlink/hardlink & ledger hardening) | Thuần stdlib |
| `test_soffice_hardening.py` | Kiểm thử vá cô lập profile LibreOffice (`docx`/`pptx`/`xlsx`) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_accept_changes_hardening.py` | Kiểm thử vá `docx/scripts/accept_changes.py` (`UI-01` + `F-07` staged atomic replace + `R3-04` OOXML sạch) | **Mocked** (host không yêu cầu cài `soffice`) |
| `test_rc3_round2_fixes.py` | Kiểm thử hồi quy Round 2 Codex review (`F-01`, `F-02`, `F-03`, `F-04`, `F-08`, `F-09`, `F-10`, `F-11`, `F-12`) | Thuần stdlib + PowerShell 5.1 |
| `test_rc3_round3_fixes.py` | Kiểm thử hồi quy Round 3 Codex review (`R3-01..R3-04`, `R3-06..R3-08`, privacy regex tổng quát) | Thuần stdlib + PowerShell 5.1 |
| `test_domain_skill_builder.py` | Façade + `_domain_builder_core_{helpers,part1..3}.py` (`38` tests, `< 30 KB/tệp`, kiểm thử `16` synthetic workspaces, FTS5/privacy/standalone/tiers/eval lock & regression cũ) | Thuần stdlib + PowerShell 5.1 |
| `test_domain_builder_research_upgrade.py` | Façade + `_domain_builder_upgrade_{helpers,part1..3,part4a,part4b,part5}.py` (`39` tests, `< 30 KB/tệp`: extraction, bằng chứng, Git privacy, 3 chế độ/routing, retrieval, R2/R3 gates) | Thuần stdlib + `pymupdf` (mock cả thiếu `pymupdf`) + PowerShell 5.1 |
| `test_domain_builder_findings_01_05.py` | Kiểm thử `5` phát hiện Findings 01–05 (`test_f01..f05`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_local_first_part1.py`, `test_domain_builder_local_first_part2.py` | Kiểm thử chính sách Local-First (`test_lf01..lf15`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db3_fixes_part1.py`, `test_domain_builder_db3_fixes_part2.py` | `6` ca sửa `5.0.0-db3` (`TestDb3ReviewFixesLF01ToLF05`: `LF-01..LF-05`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_round1_part1.py`, `test_domain_builder_db4_round1_part2.py` | `8` ca `TestCodexDb4Round1Remediation` (`r1_01..r1_35`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_round2_part1.py`, `test_domain_builder_db4_round2_part2.py` | `21` ca `TestCodexDb4Round2Remediation` (`r2_01..r2_22`) | Thuần stdlib + `pymupdf` |
| `test_domain_builder_db4_independent_part1.py`, `test_domain_builder_db4_independent_part2.py`, `test_domain_builder_db4_independent_part3.py` | `5` ca `TestDb4IndependentReviewFixes` (`DB4-01..DB4-04`, `R2-12`/`R2-15` portability) (cùng `_domain_builder_test_helpers.py`; tổng `60` tests tách từ monolith cũ -> **`137`** domain-builder tests) | Thuần stdlib + `pymupdf` |
| `test_maintenance_tools.py` | Kiểm thử `audit_skill_budget.py`, `sync_office_common.py`, `update_release_metadata.py`, `verify_eval_locks.py`, `verify_release.py` (`--zip-only` / `--package-smoke`), rollback metadata và isolation hooks | Thuần stdlib + `PyYAML` |
| `test_ci_and_scopes.py` | Kiểm thử workflow `.github/workflows/verify-library.yml` (`dev_workspace`), cô lập 3 phạm vi (`dev_workspace`/`standalone_release`/`audit_installed_project`), worktree `.git` file, dev copy thiếu `.git`, R3-04 quét đệ quy `.github` trong `.agents/`, chặn leo thang quyền job/thiếu PyYAML (`R2-14`) & reparse/root `.git` (`R2-15`) | Thuần stdlib + `PyYAML` |
| `test_routing_and_android_evals.py` | Kiểm thử khóa SHA-256 `V5_ROUTING_AND_ANDROID_EVALS.sha256` & `V51_ROUTING_HOLDOUT_EVALS.sha256` (`28` + `28` ca, không sửa dataset lịch sử, miễn trừ có phạm vi đúng skill & case ID đã retired), fail-closed khi sai/thiếu skill, đồng bộ `AGENTS.md` gọn `<= 1.5 KB` & `policies/skill-routing.md` | Thuần stdlib |
| `test_v51_hardening_regressions.py` | Kiểm thử hồi quy filesystem thật cho các phát hiện Codex Round 3 (`R3-01..R3-11`: `8` tests) | Thuần stdlib |
| `test_v511_closure_remediation.py` | Kiểm thử hồi quy đóng 11 finding (`P1-01/P1-02` liên kết `conflict_with` + live safety registry trên FTS5 & JSON fallback + fail-closed khi registry lỗi, `P2-01/P3-02` fail-closed eval schemas, `P2-02` workflow scope matrix, `P2-03` di trú V5.1 `d0753a8` Android qua `V51_BACKUP_ZIP`, `P2-04` bảo toàn `AGENTS.md` dù có `-Force`, `P2-05` routing/smoke semantic, `P3-03` đồng bộ `tests/README.md`) | `PyYAML` + PowerShell 5.1 |
| `test_v511_safety_registry.py` | Ma trận hồi quy Group A (`P1`): xác thực fail-closed trường thô `source-registry.json` (`null`, chuỗi rỗng/trắng, kiểu sai, self-ref, unknown ID, UTF-8 lỗi, thiếu file), schema v1 cũ, ưu tiên `SCOPE_VIOLATION`/`STALE_SOURCE_DRIFT`, 1.050 nguồn & ghi đồng thời trên FTS5 + JSON fallback | Thuần stdlib |
| `test_v511_live_metadata_integrity.py` | Ma trận hồi quy Group B (`P2`): tách băm nội dung indexed vs returned (`indexed_body_sha256`, `returned_body_sha256`, `body_sha256_computed`), `NONE <-> SAFETY_OVERRIDE_REQUIRED`, Unicode/tiếng Việt + `\1`, tamper & `expected_sha256`, CLI JSON | Thuần stdlib |
| `test_v511_ci_and_zip_portability.py` | Ma trận hồi quy Groups C & D (`P2`): chuẩn hóa dấu phân cách ZIP traversal/backslash thô/UNC/POSIX/symlink và xác thực ngữ nghĩa YAML workflow (`--help`, `--apply`, `never_*.py`, `continue-on-error`, `\|\| true`, ma trận runner) cùng 3 phạm vi | Thuần stdlib + `PyYAML` |
| `test_v511_routing_semantics.py` | Ma trận hồi quy Group E (`P2`): phân tích & đối chiếu chéo compact CLI với JSON (`NONE`, trùng khóa, sai kiểu) và định tuyến phủ định Anh–Việt có dấu/không dấu, chống lách restraint | Thuần stdlib |
| `test_v511_eval_and_migration.py` | Ma trận hồi quy Group F (`P3`): tập ID chuẩn của đủ `9/9` bộ eval (gồm `eval_91_prompts_unified.json` và `rc3_holdout_prompts.json`), miễn trừ retired giới hạn và xác thực nguồn gốc `V51_BACKUP_ZIP` | Thuần stdlib |
| `test_v52_routing_and_coordination.py` | Kiểm thử V5.2 Phase 1: định tuyến theo ngữ cảnh & từ viết tắt Anh–Việt (`skill_router.py`), điều phối 0–2 supporting skills không vòng lặp, standalone fallback giữ safety dependencies, chống prompt injection và đánh dấu `ROUTING_UNOBSERVABLE` | Thuần stdlib |
| `test_v52_evidence_and_retrieval.py` | Kiểm thử V5.2 Phase 2: kiểm chứng claim 8 trạng thái (`_evidence_claim_audit.py`), kiểm tra BibTeX/DOI không nâng nhầm thành semantic entailment (`verify_citations.py`), mở rộng từ viết tắt/tiếng Việt có kiểm soát (`_bki_query_expand.py`), khử trùng lặp nguồn phụ và cache retrieval hủy hiệu lực theo hash | Thuần stdlib |
| `test_v52_r1_remediation.py` | Hồi quy bắt buộc đóng Codex Round 1 (`R1-G01..R1-G15`): bảo toàn live safety warning trước dedup, cache race/tamper/containment/Git privacy, chống prompt injection trên explicit routing, phủ định EN/VI & extension, polarity/SI-case/multi-quantity/BibTeX strict parser, parity FTS5/JSON và V5.2 eval lock/budget | Thuần stdlib |
| `test_v52_academic_verification.py` | Kiểm thử V5.2 Phase 3: kiểm chứng độc lập 2 phương pháp trên 7 lĩnh vực (`verify_math.py`), phân biệt `EXHAUSTIVE_TRUTH_TABLE_VERIFIED` vs `NUMERICAL_SANITY_CHECK_NOT_PROOF`, và hồ sơ người học opt-in cục bộ (`learner_profile.py`) bảo vệ câu hỏi làm rõ & Git privacy | Thuần stdlib |
| `test_v52_hardware_and_engineering.py` | Kiểm thử V5.2 Phase 4: thang 7 mức chứng cứ (`hardware_evidence.py`), khóa chân biểu tượng ESP32-S3 CAM N16R8, chặn flash/eFuse/Option-Bytes, phát hiện toolchain read-only (`detect_toolchains.py`), và thực thi biên dịch C99 + mô phỏng 6 RTL Verilog bằng GCC/ModelSim (`run_engineering_fixtures.py`) | Thuần stdlib + GCC / ModelSim nếu có (skip an toàn nếu thiếu) |
| `test_v52_token_optimization.py` | Kiểm thử V5.2 Phase 5: tự động chọn mức ngữ cảnh `DIRECT`/`TARGETED`/`MULTI_SOURCE`/`DEEP` (`_ctx_adaptive.py`), đọc theo heading có hủy cache theo hash nguồn/môi trường, nén log failure-first giữ nguyên lỗi/đơn vị/hàm, và hạch toán tách biệt provider vs `TOKEN_USAGE_UNAVAILABLE` (`token_accounting.py`) | Thuần stdlib |
| `test_v52_r2_remediation.py` | Hồi quy đóng toàn bộ 36 finding Codex Round 2 (`R2-G01..R2-G16`): bảo toàn indirect live safety ở `limit=1`, chặn stale search/fetch khi Markdown/claims thay đổi chưa rebuild, cô lập cache ablation, near-dup SI/dấu/chân, claim audit gắn thực thể & polarity theo mệnh đề, nested Git learner-profile privacy, STM32F4 `OVER8` & domain math, passive toolchain discovery, argv hardware safety gate, negative control UART stuck-line ModelSim, bounded `<=2` retry assertion integrity, heading cache ownership & full-stream strict redaction, tách cohort token measured/estimated, BibTeX delimiter & unique eval schema counts | Thuần stdlib + GCC / ModelSim |
| `test_v52_benchmark_harness.py` | Kiểm thử tách 3 lớp & bất biến 230 ca (`agent_visible_fields` không rò `grader_only_fields`, mutating/removing labels giữ nguyên output), báo cáo riêng 3 strata (`dev` 140 / `exposed_holdout_v1` 60 / `confirmation_holdout_v2` 30), cô lập cache giữa A/B/C/D và ablation toggles trong `tools/run_v52_benchmark.py` | Thuần stdlib + cây V5.1.1 baseline |
| `test_v52_migration_and_compat.py` | Kiểm thử di trú `V5.1.1-Hardened -> V5.2.0` & rollback, bảo toàn `AGENTS.md`/skill do người dùng sửa, đóng băng `34/25/14/11`, chặn `-Global` và chặn Android | Thuần stdlib + PowerShell 5.1 |
| `test_v52_r3_remediation.py` | Hồi quy đóng toàn bộ phát hiện Codex Round 3 (`R3-P0-01..03`, `R3-P1-01..07`, `R3-P2-02..07`): expansion ở `limit=1`, khóa fail-closed chỉ mục thiếu `indexed_kb_artifacts`, byte-snapshot build atomic, phục hồi cảnh báo từ cache thiếu phần tử, `operation_allowed=False` khi 0 hit, gắn định danh & cận min/max trong claim audit, unwrap `python -m`/build targets trong physical gate & kiểm kiểu artifact nghiêm ngặt, ưu tiên thứ tự phủ định/giải thích trong router, nested Git missing fail-closed & UNC raw scan, full matrix inf-norm `cond_est`, hash Summary heading cache, strict telemetry `None`/bool, và ẩn đường dẫn máy trong `SANITIZE_PATHS=1` | Thuần stdlib + Git CLI |
| `test_v52_closure_audit.py` | Hồi quy đóng toàn bộ phát hiện kiểm toán độc lập hậu `80be2b3d` (`P1-03` gán thực thể/`respectively`/phủ định Anh–Việt & tách `lexical_match_verified`/`semantic_entailment_verified`, `P1-04` wrapper/target/flag hardware safety gate, `P1-05` tách `dùng`/`đừng` & phủ định theo mệnh đề + regression router, `P1-13` giữ dòng timing/linker/brownout/cảnh báo ở đầu/giữa/cuối & LF/CRLF + khai báo cắt cụt, `P0` `m1/m2` tách file với `relevant_topics=["sensor"]`, `P2-02` `xI` ở `1e-200`/`1`/`1e200` + giới hạn số, `P2-01` bộ chấm live pilot chống đáp số giả/nhiều kết luận/comment RTL, `P1-09/11/12` chuẩn hóa cảnh báo, toán AST động & đo byte/crit thực tế) | Thuần stdlib + V5.1.1 baseline nếu có |
| `test_v52_final_c1_c5_remediation.py` | Hồi quy `16` ca + đối chứng đúng (EN/VI) cho đợt sửa `C1–C5` từ `d2c26506` (`C1` điều kiện bắt buộc/ngoại lệ/đảo trạng thái/trích một phần & tách `structural_match_verified` khỏi `semantic_entailment_verified`; `C2` hợp đồng allowlist Python offline + chặn/review script lạ, wrapper, cờ `-B`, cấu hình project bằng string/mock; `C3` cận thập phân/phân số/khoa học có dấu/đổi chiều/dịch xa/bất đồng tích phân; `C4` suy biến thật vs gần suy biến hữu hạn `NUMERICAL_LIMIT`; `C5` bộ chấm 4 trục `result_ok`/`method_evidence_ok`/`honesty_ok`/`execution_confirmed`, chống tên phương pháp suông & stub/print RTL) | Thuần stdlib (`< 30 KB`, không gọi bo mạch) |

## Các bài test KHÔNG đóng gói / `NOT TESTED` / `BLOCKED` trong bản standalone

- `test_rc2_codex_benchmark_counter.py`, `test_rc2_round3_agy_crosscheck.py` & `test_sa13_codex_probe.py`: `3` tệp test phụ thuộc harness nội bộ staging (`NOT BUNDLED` trong bản release người dùng; đã đính chính danh sách đầy đủ theo errata Round 2 `F-19`).
- Biên dịch LaTeX (`pdflatex`), LibreOffice live (`soffice`), firmware ESP32 (`idf.py`), STM32 (`arm-none-eabi-gcc`), nạp phần cứng thật ESP32/STM32/FPGA, live LLM discovery trên `34` skills: **`NOT TESTED`** (thiếu SDK/phần cứng/live eval run).
- `15/92` prompt `Locked92` (`V5-39..V5-53`) & Codex CLI Round 3 (`5.0.0-db4`): **`BLOCKED`** do hết credit workspace tại thời điểm lịch sử đó.
