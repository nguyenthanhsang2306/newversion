# Tổng hợp Phản biện Codex CLI (`DOMAIN_BUILDER_CODEX_REVIEW.md`)

**Reviewer độc lập:** Codex CLI (`codex-cli 0.179.0`), model `gpt-6.3-astra`, `reasoning_effort="xhigh"`, `--sandbox read-only` (chỉ đọc, không sửa file, không commit/push).
**Session:** `3/3` vòng tối đa đã sử dụng *(session ID đã ẩn theo chính sách bảo mật)*; không mở Round 4.

---

## Vòng 1 — Architecture & Design Review

- **Kết luận:** `CONDITIONAL APPROVAL` — đủ cơ sở triển khai skill #34.
- **Xác minh baseline:** `33` skills, `24` canonical presets, `14` aliases, `11` legacy presets; schema hỗ trợ không cần sửa.
- **Phát hiện thực nghiệm SQLite `3.43.1` FTS5:** `ESP32-S3` lỗi `no such column: S3`; `C++` lỗi cú pháp hoặc khớp `C` trần; `remove_diacritics 2` không gập `điện tử` ↔ `dien tu`. Đã thiết kế Pass 1 exact identifier + Unicode NFC + `body_ascii` gập `đ/Đ → d/D` + JSON fallback.
- **6 Must-Fix đã áp dụng vào thiết kế:** ranh giới với Mode B của `skill-architect`, `.domain-kb/state.json` + 3-way + drift check, security guard dùng chung, phân biệt mức bằng chứng, standalone contract, và khóa 64 prompt eval đọc đủ `prompt`/`query`/`input_prompt`.

---

## Vòng 2 — Implementation & Functional Review

- **Kết luận:** `NO-GO` trên snapshot tiền remediation (`2 P0`, `8 P1`, `7 P2`, `4 P3`, `3` lỗi release integrity: `CHECKSUMS` cũ, literal local file URI trong `skill-generation-and-eval.md:51`, broken link `../../.domain-kb/index.md` trong `skill-template.md:39`).
- Sau Round 2, Antigravity vá toàn bộ `R2-01..R2-17`, 4 mục P3, thêm bug `_tx_lock` (`acquired=True`) và `resolve_kb_dir` (kiểm tra write-root trước tồn tại).

---

## Vòng 3 — Final Regression & Release Readiness Review (snapshot `a26fb919...`)

- **Kết luận của Codex Round 3:** **`NO-GO`** cho release commit và remote push (`CONDITIONAL GO` chỉ cho local WIP checkpoint).
- **Xác minh độc lập của Codex Round 3 (trên `a26fb919...`):**
  - `33/33` skill cũ (`279/279` tệp) byte-identical vs `8da3636`; `33` manifest entries & `24` preset cũ không đổi; `5/5` eval lịch sử byte-identical; `4` lỗi P1 `context_opt.py` (`R1-01/02/03/05`) không đổi và pass targeted check.
  - `test_release_integrity.py` (`REQUIRE_INTERNAL_CHECKSUMS=1`): `8/8 PASS`; `CHECKSUMS.sha256`: `383/383` khớp; catalog `34/25/14/11`; installer tiers `2/6/6/10`; menu BOM `ef bb bf`; eval lock `64` unique, `0` overlap.
  - **Đã đóng hoàn toàn:** `R2-06`, `R2-07`, `R2-09`, `R2-10`, `R2-12`, `R2-13`, `R2-14`, `R2-16`, và cả `4` mục P3 cũ.
- **12 phát hiện còn mở / phát sinh tại Round 3 và bản vá hậu Round 3 của Antigravity:**

| ID | Mức | Phát hiện tại Codex Round 3 | Bản vá hậu Round 3 (Antigravity) | Test hồi quy |
|---|---|---|---|---|
| `R2-01` | P0 | Journal nhận đường dẫn tuyệt đối Windows (`C:\...`) khi rollback | Siết `_validate_rel_key` (chặn `:`, absolute, `.`/`..`, reserved names) + `_resolve_kb_rel_strict` + validate toàn bộ map/list journal | `test_r3_01` |
| `R2-02` | P0 | Standalone backup có `kb_after_files`/`after_skills` rỗng; rollback `swapping` không check live hash; file KB mới chỉ ghi lúc commit | Backup lưu đủ `kb_after_files`/`after_skills`; write-ahead journal ghi từng file trước khi swap; rollback `swapping` chỉ hoàn tác hash do tx tạo (`--force` opt-in cho rollback backup) | `test_r3_02`, `test_r3_04` |
| `R2-05` | P0 | `CONCURRENT_MODIFICATION` trước swap kích hoạt rollback ghi đè chỉnh sửa đồng thời | Chạy precheck `CONCURRENT_MODIFICATION` trong phase `staging` (0 write khi đụng độ → chuyển `rolled_back` mà không đụng file live) | `test_r3_03` |
| `R2-03` | P1 | Vẫn ghi `generation_id` metadata vào skill đã chuyển sang managed | So khớp không phân biệt hoa/thường `managed_low \| central_low` trong `diff`, backup, metadata write loop, `new_gen_state` và `_validate_journal` | `test_r3_07` |
| `R2-04` | P1 | Skill bị user xóa nguyên thư mục vẫn bị tự tạo lại | Không thêm vào `created_skills`; phân loại 3-way với `lh=None` (chỉ xuất `.conflict.diff` khi conflict); giữ baseline cũ | `test_r3_08` |
| `R3-NEW-IDX` | P1 | Rebuild index làm `has_changes=False → True` và khiến rollback lỗi `POST_COMMIT_MODIFIED` | Đưa `index.json`, `index.md` vào `_SKIP_KB_FILES` (backup vẫn sao lưu đủ để rollback khôi phục) | `test_r3_05` |
| `R3-NEW-LOCK` | P1 | Deadlock crash recovery khi `.tx.lock` sót lại sau crash | Thêm `_pid_is_alive` (Windows `OpenProcess` / POSIX `kill(0)`); `recover` tự thu hồi lock PID chết nhưng vẫn chặn PID sống | `test_r3_06` |
| `R2-17` | P1 | Lọt credential JSON và filename `token.txt` | Mở rộng `_SENSITIVE_NAME_RE` (`token.txt`, prefixed tokens; tránh false positive `token-budget-guard`), redaction JSON/unquoted/`Bearer`/`AIza`, skip sensitive files trong `build_knowledge_index.py` | `test_r3_09` |
| `R2-08` | P2 | Thiếu `.agents/skills` vẫn snapshot/validate `checked=0` | Fail-closed khi thiếu thư mục cho explicit `--skills` hoặc khi `state.json` đang theo dõi skill | `test_r3_10` |
| `R2-11` | P2 | Citation substring (`SRC-1` khớp `SRC-10`) và nhận source chưa verified | Token boundary regex + bắt buộc >= 1 source đã verified (`!= UNVERIFIED`, `not in (UNAVAILABLE, REJECTED)`) khi registry có nguồn verified | `test_r3_11` |
| `R2-15` | P2 | Conflict sau cùng scope/path ghi đè diff trước | Đưa `tx_id` vào tên file diff: `<scope>__<rel>__<sha8>__<tx_id>.conflict.diff` | `test_r3_12` |
| `R3-NEW-DOC` | P3 | `docs/DOMAIN_BUILDER_USAGE.md:79` thiếu `--adopt-new` | Đã bổ sung `--adopt-new` + ghi chú chỉ dùng lần claim đầu | Manual check |

*Lưu ý minh bạch:* **Codex Round 4 KHÔNG được chạy** do tuân thủ giới hạn tối đa 3 vòng phản biện. Mọi sửa đổi hậu Round 3 (`tree_sha256 = e248e377508271f257665bb5bc2b73df9cfa832fc469270157275f75cf76d2bc`) được xác minh bởi Antigravity thông qua bộ test hồi quy tự động và 3 demonstration ngoài repo, **chưa** có lần kiểm toán độc lập thứ 4 từ Codex.


---

# Phần II — Phản biện Độc lập cho Đợt Nâng cấp Research Intelligence (`CG-01..CG-04` + `QUICK`/`STANDARD`/`DEEP`, 2026-12-23)

**Vai trò Codex CLI (`gpt-6.3-astra`, `xhigh`, `--sandbox read-only`):** Chỉ đọc mã nguồn/diff/demo, phản biện độc lập theo `P0–P3`; không sửa file, không tạo patch, không commit/push. Đã sử dụng **đủ `3/3` vòng tối đa** cho đợt nâng cấp này *(không mở Round 4; toàn bộ session ID nội bộ được ẩn khỏi tài liệu công khai)*.

## 1. Tóm tắt Diễn biến 3 Vòng Phản biện (Đợt Nâng cấp)

1. **Round 1 (Kiến trúc, Mô hình Bằng chứng, 3 Chế độ Nghiên cứu, Domain Detection, Git Privacy & Retrieval):** Codex rà soát thiết kế `QUICK`/`STANDARD`/`DEEP`, 10 chiều bằng chứng, ranh giới 6 skill trung tâm và kiến trúc cô lập Git song song (PowerShell + standalone Python), chỉ ra các yêu cầu cứng về anti-rubber-stamping, weakest-link provenance, reparse-ancestor handling cho đường dẫn Windows 8.3 và pre-`LIMIT` reranking. Antigravity triển khai toàn bộ vào `skills/domain-skill-builder/` và `tools/use-skills.ps1`.
2. **Round 2 (Kiểm tra Thực thi, An toàn Giao dịch & Hồi quy):** Codex phát hiện **`26` findings (`1 P0`, `13 P1`, `10 P2`, `2 P3`: `R2-01..R2-26`)**:
   - **Triage của Antigravity:** **`24 ACCEPT`**, **`2 PARTIALLY ACCEPT`** (`R2-06` giữ hành vi side-effect-free của `-WhatIf` trong `tools/use-skills.ps1` bên cạnh `[NullString]::Value` và `Assert-Physical`; `R2-13` giữ nhãn `HASH_MATCHED_LOCAL`/`DECLARED_PROVENANCE_ONLY`/`DECLARED_PINNED_NO_LIVE_CHECK` trung thực cho phạm vi offline).
   - Xử lý toàn bộ mã nguồn/script, vá lỗi PowerShell 5.1 `[IO.File]::Replace($tmpExclude,$path,$null)` -> `[NullString]::Value` trong `tools/use-skills.ps1`, sửa `_check_ignore_targets` `bytes|str` trong `git_privacy.py`, bổ sung `11` regression gates (`test_r2_gate01..test_r2_gate11`), đạt `70/70` test và chạy lại `4` demo.
3. **Round 3 (Kiểm chứng Cuối cùng Trên Code, Demo Thật & Integrity):** Codex đọc trực tiếp toàn bộ workspace ở chế độ `read-only` (xác nhận `36/36` hash nguồn online khớp cache, `44/44` retrieval replay PASS trên D1–D4, `git status` sạch trên 4 demo, **0 P0 còn tồn tại**), kết luận **`CONDITIONAL GO`** cho sử dụng nội bộ có giám sát và **`NO-GO` cho public release tại thời điểm trước bản vá cuối**, kèm **`11 P1` (`R3-01..R3-11`)**, **`9 P2` (`R3-12..R3-18`, `R3-20`, `R3-21`)**, **`1 P3` (`R3-19`)**.

## 2. Bảng Triage & Xử lý Chi tiết Các Phát hiện Codex Round 3 (`R3-01..R3-21`)

> **Thông báo minh bạch bắt buộc:** Theo giới hạn tối đa 3 vòng phản biện Codex CLI (không mở vòng 4), **toàn bộ các bản vá hậu Round 3 dưới đây (`R3-01..R3-21`) do Antigravity thực hiện và được kiểm chứng bằng bộ automated regression tests (`77` tests) + `4` demonstration chạy lại trên máy cục bộ — CHƯA được Codex CLI xác nhận lại ở vòng thứ 4.**

| ID · Mức độ | Vấn đề Codex Round 3 chỉ ra | Quyết định Triage | Biện pháp xử lý thực tế & Bằng chứng kiểm thử | Trạng thái sau bản vá hậu Round 3 |
|---|---|---|---|---|
| **R3-01 · P1** | Nguồn `REJECTED` hoặc non-core làm tăng `independent_work_count` vượt cổng `DEEP` | **ACCEPT** | `_evidence.py` tính `independent_work_count` **chỉ** trên nguồn `substantive_eligible`; `research_planner.py` kiểm `core_eligible_works >= 2` trên tập `core_source_ids` | **FIXED** *(verified by `test_r3_gate01`, chưa re-verify qua Codex)* |
| **R3-02 · P1** | `PROJECT_POLICY` không evidence & `ASSUMPTION` bị `CONTRADICTED` vẫn tăng `supported_claim_count` | **ACCEPT** | `_evidence.py` tách `POLICY_RECORDED`, hạ `ASSUMPTION` thiếu/adverse xuống `UNGROUNDED_NONFACT`, thêm `supported_substantive_claim_count` để cổng `STANDARD`/`DEEP` kiểm tra | **FIXED** *(verified by `test_r3_gate01`, chưa re-verify qua Codex)* |
| **R3-03 · P1** | `DEEP_COMPLETE` vẫn chấp nhận core PDF chỉ đọc `1/34` trang (`READ_PARTIAL`) | **ACCEPT** | `research_planner.py` bắt buộc mọi core source có `total_pages > 0` đạt `effective_depth == FULL_REVIEWED` và đủ `supported_substantive_claim_count >= len(rqs)` | **FIXED** *(verified by `test_r3_gate02`, chưa re-verify qua Codex)* |
| **R3-04 · P1** | `upgrade_depth` hỏng/drift ghi đè checkpoint hoặc `record_progress` làm quên `invalidated_sources` | **ACCEPT** | `upgrade_depth` abort trước khi ghi khi có `load_errors`, chỉ giữ `reused_sources` trong `source_fingerprints`; `record_progress` chỉ gỡ invalidation sau khi verify hash + substantive eligibility | **FIXED** *(verified by `test_r3_gate03`, `test_r2_gate08`, chưa re-verify qua Codex)* |
| **R3-05 · P1** | Budget `accounted_pages == 0` lỏng lẻo và demo runner chưa gọi `reserve-budget` | **ACCEPT** | `research_planner.py` chặn `accounted_pages < reviewed_pages_sum`; toàn bộ 4 demo gọi `reserve-budget` trước `record-progress` (vẫn ghi nhận giới hạn cooperative accounting ngoài GPU/LLM live) | **FIXED** *(verified by `test_r3_gate04` & D1–D4, chưa re-verify qua Codex)* |
| **R3-06 · P1** | Bypass schema v2 qua `NOT_APPLICABLE`, `total_pages=0`, `READ_PARTIAL` thiếu `pages_read` | **ACCEPT** | `_evidence.py` cấm `NOT_APPLICABLE` trên v2 `READ_FULL`/`READ_PARTIAL`, cấm `total_pages <= 0`, bắt buộc `pages_read` khác rỗng cho cả `READ_PARTIAL` phân trang | **FIXED** *(verified by `test_r3_gate02`, chưa re-verify qua Codex)* |
| **R3-07 · P1** | Locator `"pp. 1, 9999"`, `"p. -5"`, `{"section": []}` vẫn pass | **ACCEPT** | `_evidence.py` mở rộng `_PAGE_RANGE_TEXT_RE` phân tích toàn bộ danh sách trang và cấm container rỗng trong dict locator | **FIXED** *(verified by `test_r3_gate02`, chưa re-verify qua Codex)* |
| **R3-08 · P1** | `"DOI of fakeXYZ PEFT"` trả nhầm DOI của paper PEFT khác | **ACCEPT** | `build_knowledge_index.py` khóa `_compute_answerability` yêu cầu kết quả `CITATION_QUERY`/`SOURCE_LOOKUP` khớp mọi entity token đặc thù + field DOI/URL trên cả 2 backend | **FIXED** *(verified by `test_r3_gate05`, chưa re-verify qua Codex)* |
| **R3-09 · P1** | Regex bỏ sót `SRC-12B`/`DOC_23` và `test_r2_gate11` dùng `source_type=OFFICIAL_REPO` không hợp lệ | **ACCEPT** | Thống nhất `_SOURCE_ID_FIND_RE` + kiểm `valid_ids` chính xác (`SRC-12B`, `SRC-PAPER`, `DOC_23`) và sửa `test_r2_gate11` dùng `MAINTAINER_REFERENCE` có kiểm registry `valid=True` | **FIXED** *(verified by `test_r3_gate05`, `test_r2_gate11`, Demo 3 `UNVERIFIED=0`)* |
| **R3-10 · P1** | Recovery bỏ sót file mới tạo trong skill có sẵn, phục hồi lockfile, CLI exit 0 khi `RECOVERY_INCOMPLETE` | **ACCEPT** | `detect_knowledge_changes.py` lưu `created_files`, loại `_LOCK_FILENAMES`, lọc `reports/`/`extracts/` khỏi proposed KB writes, trả exit code `1` khi `recovery_incomplete=True` | **FIXED** *(verified by `test_r3_gate06`, chưa re-verify qua Codex)* |
| **R3-11 · P1** | `skill_tree_sha256` trong manifest và `CHECKSUMS.sha256` lệch revision mới | **ACCEPT** | Đồng bộ đầy đủ ở Phase 14–15 và kiểm chứng bởi `test_release_integrity.py` (`8/8 PASS`) | **FIXED** *(in Step 5/Phase 15)* |
| **R3-12..R3-17 · P2** | SID/Git owner redaction; installer exclusion parity; ED `sections_read`/abstract/XLSX `sharedStrings`; CLI `--expected-generation` + stale locks; VGS nested KB; `fetch_chunk` `body_sha256_verified` | **ACCEPT (`5`) / PARTIALLY ACCEPT (`1`: R3-13 giữ warning+WhatIf model)** | Triển khai đầy đủ trong `_common.py`, `extract_document.py`, `research_planner.py`, `build_knowledge_index.py`, `validate_generated_skills.py` | **FIXED / DOCUMENTED** *(verified by `test_r3_gate04..07`)* |
| **R3-18..R3-21 · P2/P3** | Demo D3 `algorithm` intent string (`R3-19`), KB prose vs `claims.json` alignment (`R3-20`), D4 `QUICK -> STANDARD` dùng direct write (`R3-21`), mock boundary trong tests (`R3-18`) | **ACCEPT (D1–D4) / DOCUMENTED (R3-18)** | Sửa D1 (`pp.18, 29`, `DERIVED`), D2 (`lines 1-40`), D3 (`CONCEPT_QUERY`, `SRC-12B`, `PROJECT POLICY`, `study_scope.md`), D4 (2 giao dịch `apply-update` thật + `user_notes.md`); ghi rõ giới hạn mock môi trường | **FIXED & RE-RUN** *(D1–D4 PASS `0` `UNVERIFIED` chunks)* |

---

# Phần III — Phản biện Độc lập Cuối cùng cho `5.0.0-db4` (`2026-12-24`)

**Vai trò Codex CLI (`gpt-6.3-astra`, `reasoning_effort="xhigh"`, `--sandbox read-only`):** Chỉ đọc, phân tích, chạy probe trong RAM/read-only và báo cáo findings/recommendations; Antigravity sở hữu toàn bộ việc triển khai và sửa lỗi *(session ID nội bộ được ẩn khỏi tài liệu công khai theo chính sách bảo mật; phiên kiểm toán độc lập giữa Antigravity và Codex CLI, ChatGPT không tham gia vòng này)*.

## 1. Diễn biến 3 vòng kiểm toán độc lập

1. **Round 1 (`15m14s`, exit `0`, Kết luận: `NO-GO`):**
   - Xác nhận baseline (`33/33` legacy skills `279/279` byte khớp `HEAD`, `33/33` legacy manifest entries, `24/24` legacy presets, `7/7` evals, `test_release_integrity.py` `8/8 PASS`, `SKILL.md` đạt ngân sách `<= 1,300` est. tokens).
   - Phát hiện **`36` findings (`0 P0`, `19 P1`, `14 P2`, `3 P3`: `R1-01..R1-36`)** + **`2` Evidence P3** trên 9 trọng tâm ưu tiên.
   - Antigravity triển khai bản vá toàn bộ và bổ sung `TestCodexDb4Round1Remediation` (`8` test methods).
2. **Round 2 (`15m5s`, exit `0`, Kết luận: `NO-GO`):**
   - Đánh giá lại `R1-01..R1-36`: **`15 FIXED`**, **`21 PARTIAL`**, **`0 STILL OPEN`**, **`2/2` Evidence P3 FIXED**.
   - Phát hiện **`23` findings Round 2 (`0 P0`, `15 P1`, `6 P2`, `2 P3`: `R2-01..R2-23`)**, yêu cầu xử lý dứt điểm trước khi đóng gói ZIP đánh giá cuối cùng.
   - Antigravity hoàn tất toàn bộ bản vá `R2-01..R2-23`, siết `7` assertion trong `TestCodexDb4Round1Remediation` và bổ sung `21` unit test cô lập trong `TestCodexDb4Round2Remediation` (`238/238 PASS`: `237/238` sandbox + `1/1` bài NTFS hardlink trong môi trường được cấp quyền; `8/8` `test_release_integrity`; `4/4` synthetic demos).
3. **Round 3 (`6m56s`, exit `1`, Kết luận: `BLOCKED — WORKSPACE OUT OF CREDITS`):**
   - Đã nối lại đúng session `read-only` để Codex CLI kiểm toán độc lập toàn bộ bản vá `R2-01..R2-23`.
   - Quá trình dừng giữa chừng với lỗi: `"Your workspace is out of credits. Ask your workspace owner to refill in order to continue."` (`0` byte báo cáo).
   - **Công bố minh bạch bắt buộc:** Do Round 3 bị chặn bởi hết credit workspace, toàn bộ bản vá `R2-01..R2-23` dưới đây **CHỈ mới do Antigravity tự kiểm chứng** bằng automated regression suites (`238/238 PASS`) và `4/4` synthetic demos, **CHƯA** có xác nhận độc lập từ Codex Round 3. Theo quyết định của Người dùng, trạng thái phát hành chính thức là **`CONDITIONAL GO`**.

## 2. Tóm tắt Khắc phục Round 2 (`R2-01..R2-23` — Antigravity Self-Verified)

| Nhóm ưu tiên & Finding | Tóm tắt vấn đề Round 2 | Bản vá đã triển khai & Kiểm chứng (`TestCodexDb4Round2Remediation`) |
|---|---|---|
| **Local-first Authority (`R2-01` P1)** | `LOCAL_USER_PROVIDED` qua mặt bằng file thiếu trên đĩa hoặc JSON `null` cho cờ bool | `_evidence.py`, `validate_sources.py`: từ chối `downloaded_from_url`, `ONLINE_VERIFIED`, path thiếu/lệch hash khi có `project_root`, và `type(v) is not bool` (`test_r2_01`) |
| **Strict Retrieval & Safety (`R2-02..R2-04` P1)** | Inline code xóa nhầm citation (`R2-02`); strict `search_index`/`fetch_chunk` tin metadata stale hoặc `is_metadata_only` (`R2-03`); mất `[SAFETY WARNING]` thứ 2 hoặc lẫn prose (`R2-04`) | `_common.py` thêm `strip_inline_code_preserving_source_ids()` quét cặp backtick CommonMark; `build_knowledge_index.py` gọi `_verify_chunk_live_authority()` cho cả strict search và `fetch_chunk` (kể cả `is_metadata_only`), trích xuất mọi `[SAFETY WARNING]` cắt trước authority tag và khử trùng theo `(chunk_id, norm_text)` (`test_r2_02`..`test_r2_04`) |
| **Primary & External Coverage (`R2-05..R2-09` P1)** | Topic gate nhận claim không `completion_eligible` (`R2-05`); QUICK nhận `RETRACTED` (`R2-06`); `READ_PARTIAL` + `sections_read=[]` thoát kiểm (`R2-07`); `[PRIMARY MATERIAL]` lỗi backtick/unknown ID/multi-sentence (`R2-08`); `conflict_with` lách off-topic (`R2-09`) | `_evidence.py`, `research_planner.py`, `validate_generated_skills.py`: lọc `completion_eligible=True` + substantive; `_is_quick_hard_ineligible()` chặn `RETRACTED`/`UNVERIFIED`; chuẩn hóa dấu câu locator & chặn empty `sections_read`; bắt buộc `conflict_pri_ok` phải có real conflict + safety override/overlap; đồng bộ tokenizer, unknown ID check, split từng câu trong `[PRIMARY MATERIAL]` (`test_r2_05`..`test_r2_09`) |
| **Incremental & Stale Evidence (`R2-10`, `R2-11` P1; `R2-19` P2)** | `upgrade_depth` reset `invalidated_claims` / legacy flat evidence xóa stale / thiếu live-vs-checkpoint drift (`R2-10`); topic detection lệch giữa detector & planner (`R2-11`); removed cached source làm kẹt ledger (`R2-19`) | `research_planner.py`: `_claim_reverification_ok()` dùng chung giữa progress/upgrade, giữ stale union, chặn legacy `source_ids` trên file local, kiểm tra drift trực tiếp tại `validate_depth_completion()`; lưu folded `relevant_topics` trong `source_fingerprints`, giữ removed primaries còn supplementary phụ thuộc, prune orphan removed cache entries (`test_r2_10`, `test_r2_11`, `test_r2_19`) |
| **Data Preservation & Privacy (`R2-12..R2-15` P1; `R2-20` P2)** | Protected path case sensitivity & `lstrip("./")` phá dotfile (`R2-12`); diff-to-plan & journal race (`R2-13`); secret/path trong nested `claim_text` (`R2-14`); tracked generated skills (`R2-15`); thiếu reparse ancestor guard (`R2-20`) | `detect_knowledge_changes.py`: `_strip_dot_slash()`, `_is_protected_kb_rel()`, `_build_case_map()`, gắn snapshot hash trực tiếp từ diff vào `_plan()` và tái kiểm `cur == pre_hash` trước & ngay sau ghi `journal.json`, `_safe_backups_dir()`; `_common.py`/`validate_sources.py`: `scan_recursive_privacy()` & `redact_recursive()`; `git_privacy.py`/`use-skills.ps1`: kiểm tra tracked/staged builder skills ngoài `.agents/installed-skills.json`; `validate_generated_skills.py`/`inspect_workspace.py`: check reparse ancestor `.agents/skills` (`test_r2_12`..`test_r2_15`, `test_r2_20`) |
| **Unicode, Readiness & Efficiency (`R2-16..R2-18`, `R2-21` P2; `R2-22..R2-23` P3)** | `µ` vs `μ` parity (`R2-16`); `distinction_tag` falsy & unknown primary ID (`R2-17`); `READY` khi `0` substantive claim (`R2-18`); regression isolation (`R2-21`); `fetch_chunk` JSON parse dư & dead vars (`R2-22`); overclaim evidence & doc cũ (`R2-23`) | `_common.py`: `fold_vietnamese()` `NFKC -> đ/Đ -> NFD -> casefold()`; `_evidence.py`: check kiểu nghiêm ngặt cho `distinction_tag` present & reject unknown IDs, ép `INSUFFICIENT`/`NOT_READY` khi có claim nhưng `0` completion-eligible substantive claim, xóa biến chết; `build_knowledge_index.py`/`inspect_workspace.py`: `index_json_sha256` single-row SQLite fast path & SQL `LIKE` pre-filter, đồng bộ `toc_preview`/`text_preview`; sửa Demo 3 check nội dung `user_notes.md`, siết `7` ca Round 1, bổ sung `21` test cô lập (`test_r2_16`..`test_r2_21`), sửa toàn bộ docs/manifest đúng thực tế đo (`test_release_integrity`: `8/8 PASS`) |
