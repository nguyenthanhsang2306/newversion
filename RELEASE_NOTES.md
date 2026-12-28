# Release Notes — Personal AI Skills Library `V5.2.0` (Effectiveness & Verification)

**Ngày cập nhật:** `2026-12-28`
**Trạng thái:** **`V5.2.0` — Ứng viên phát hành trên nhánh cục bộ `upgrade/v5.2-effectiveness` (`34` skills = `27` custom + `7` Apache-2.0, `25` canonical presets, `14` aliases, `11` legacy; nền `V5.1.1-Hardened` `d9561faa`)**

## Tổng quan nâng cấp `V5.2.0` (Hiệu quả thực tế & Kiểm chứng)
1. **Giữ nguyên ổn định & tương thích ngược `V5.1.1-Hardened`:** `34` skills, `25` canonical presets, `14` aliases, `11` legacy presets, `7/7` Apache-2.0 byte-identical, `AGENTS.md` `1,524 B`, và tương thích CLI `-Upgrade` / `-Rollback` từ `V5.1.1-Hardened` ([docs/V52_MIGRATION_GUIDE.md](docs/V52_MIGRATION_GUIDE.md)).
2. **Năng lực mới đo được trong kiểm thử thực thi (Track 1: 230 ca, Track 2: 36 lượt pilot `flash`):**
   - **Định tuyến (`skill_router.py`):** Cải thiện chính xác primary routing offline từ `63.64% -> 96.97%` (`dev`), `38.46% -> 84.62%` (`confirmation_holdout_v2`), `0%` false activation (`100%` restraint).
   - **Kiểm chứng bằng chứng & Trích dẫn (`_evidence_claim_audit.py`, `verify_citations.py`):** Giảm unsupported claim offline từ `95.24%–100%` xuống `0.0%` (`dev`/`confirmation_holdout_v2`) / `11.11%` (`holdout_v1`), tách rạch ròi `STRUCTURAL_VERIFIED` và `SEMANTIC_ENTAILMENT_UNVERIFIED`.
   - **Học tập & Toán kỹ thuật (`verify_math.py`, `learner_profile.py`):** `100%` bài toán kỹ thuật trong bộ test có kiểm chứng 2 phương pháp; hồ sơ người học opt-in bảo vệ quyền riêng tư và nested Git.
   - **Kỹ thuật & Phần cứng có thực thi (`hardware_evidence.py`, `run_engineering_fixtures.py`):** Thang 7 mức bắt buộc, `3/3` C99 unit test PASS (MinGW GCC `6.3.0`) và `6/6` Verilog RTL simulation PASS (ModelSim `2020.1`). **Vật lý phần cứng giữ nguyên `HARDWARE_NOT_TESTED`.**
   - **Tối ưu ngữ cảnh (`_ctx_adaptive.py`, `context_opt.py`):** Cắt `98.82%` kích thước log compiler dài bằng tóm tắt `failure-first`, bảo toàn dòng lỗi và đơn vị.
3. **Giới hạn giữ trung thực:**
   - **Provider token thực tế:** `TOKEN_USAGE_UNAVAILABLE` (mọi số token là `ESTIMATED_CHARS_DIV_4` hoặc đo byte thực).
   - **Định tuyến live tự động:** `ROUTING_UNOBSERVABLE` (Track 2 pilot `flash` thực hiện theo từng excerpt dưới `PARTIAL_ISOLATION_HOST_PROMPT_PRESENT`).
   - **Phần cứng thật & Multi-model:** `HARDWARE_NOT_TESTED`; model live mới thử nghiệm đơn lẻ trên `flash`.

---

# Lịch sử Release Notes — Personal AI Skills Library `V5.1.1-Hardened` (Final Clean Consolidation)

**Ngày cập nhật:** `2026-12-28`
**Trạng thái:** **`V5.1.1-Hardened` — Phê duyệt thăng cấp lên `main` (`34` skills = `27` custom + `7` Apache-2.0, `25` canonical presets, `14` aliases, `11` legacy; mốc kiểm toán chức năng `cbd21bc3`, đã hoàn tất P1/P2 và được ChatGPT tái kiểm toán độc lập kết luận `GO` có điều kiện GitHub Actions `windows-latest` & `ubuntu-latest` PASS)**

## Đợt vá cuối P1/P2 & Phê duyệt tái kiểm toán độc lập ChatGPT (`2026-12-28`, mốc kiểm toán chức năng `cbd21bc3`)
1. **Hai bản vá cuối `P1` và `P2` (hậu `4740ba7f`, commit `cbd21bc31e84d3876689a167f63054ce9f51dce6`):**
   - **`P1` (`skills/domain-skill-builder/scripts/{_evidence_registry.py,_evidence_topics_and_locators.py}`, `tests/test_v511_safety_registry.py`):** Bắt buộc mọi danh sách liên kết không rỗng (`primary_source_ids`, `supplementary_source_ids`) trên nguồn cảnh báo an toàn đang hiệu lực phải trỏ tới ít nhất một nguồn đích khác hợp lệ đúng tiền tố vai trò (`PRIMARY_USER_MATERIAL` / `SUPPLEMENTARY_*`) hoặc chặn fail-closed (`SAFETY_STATE_UNVERIFIED`), vẫn giữ nguyên sibling hợp lệ khi trộn mã; thống nhất `is_safety_override_source()` tôn trọng đồng đều `safety_critical=true` ở cấp nguồn, `conflict_details.safety_critical=true` và `conflict_status="SAFETY_OVERRIDE_REQUIRED"`.
   - **`P2` (`tests/test_v511_ci_and_zip_portability.py`):** Cô lập biến môi trường `RELEASE_INTEGRITY_SCOPE` bằng `patch.dict(os.environ)` và `os.environ.pop("RELEASE_INTEGRITY_SCOPE", None)` trong test tự nhận diện phạm vi CI để tránh rò rỉ cấu hình `dev_workspace` từ workflow.
2. **Kết quả kiểm thử Windows (`cbd21bc3`, `REQUIRE_INTERNAL_CHECKSUMS=1`):**
   - **`303/303` unit tests PASS:** `302` test đạt trong phiên AppContainer sandbox + `1` test NTFS hardlink (`test_raw_out_cannot_overwrite_source_or_hardlink`) chạy lại riêng ngoài sandbox = **`303`** (`0` failures, `0` errors, `0` skips).
   - **`40/40` independent regression checks trên `dev` và `40/40` trên gói `standalone`**, cộng `4/4` synthetic Local-First demos (`run_local_first_demos.py`), `7/7` skill Apache-2.0 khớp byte-for-byte với `V5.1` (`d0753a8`), và toàn bộ release gates (`update_release_metadata --check`, `sync_office_common --check` `50/50 x 3`, `audit_skill_budget --check`, `verify_eval_locks`, `verify_eval_locks --check-schemas`, `verify_release --zip-only` & `--package-smoke`) `PASS`.
3. **Kết quả tái kiểm toán độc lập ChatGPT (`V511-ChatGPT-Final-Approval.zip`, SHA-256 `65433c554b394fd066124351e16a5826ffccd121481960afc46d3cbfb0ffe107`; standalone ZIP `cf829f8cce297333d610e3f7dd25a7b616cae82879eba4a7784c55347e947c79`):**
   - Xác minh `25/25` artifact checksums, `541/541` release checksums, `542/542` reconstructed release files, `40/40` dev, `40/40` standalone, `10/10` additional safety boundary checks, `4/4` synthetic demos, `7/7` Apache-2.0 byte-identical với `V5.1`, và toàn bộ metadata/eval checks `PASS`.
   - **Linux độc lập (Python 3.12):** **`303` tests, `0` failures, `0` errors, `21` skips** (các test PowerShell bị skip do môi trường kiểm toán Linux không cài PowerShell/`pwsh`).
   - **Kết luận tái kiểm toán:** **`GO`** cho việc promotion lên `main` sau khi GitHub Actions `windows-latest` và `ubuntu-latest` đều `PASS` *(bản ghi phát hành này được cập nhật trước khi chạy CI GitHub Actions chính thức; không tuyên bố trước CI đã `PASS`)*.
4. **Phạm vi kiểm soát kích thước `< 30 KB`:**
   - Ngưỡng `< 30 KB` (`30,000 B`) được kiểm soát bởi `tools/audit_skill_budget.py --check` chỉ áp dụng cho **các module Python mục tiêu đã được kiểm soát và các tệp test/demo tách nhỏ** (`skills/domain-skill-builder/scripts/*.py`, `skills/token-budget-guard/scripts/*.py`, `examples/domain-skill-builder-demos/*.py`, bộ test `domain-skill-builder` tách nhỏ và `5` tệp regression `tests/test_v511_*.py`), kèm danh sách ngoại lệ đơn tệp kế thừa `LEGACY_UNSPLIT_SCRIPTS` (`_common.py`, `extract_document.py`, `git_privacy.py`, `inspect_workspace.py`, `validate_generated_skills.py`), không ép đồng loạt lên mọi tệp khác trong repository.
5. **Giới hạn vẫn giữ `NOT TESTED`:**
   - Đánh giá/billing **live LLM** trên `34` skills (`LOCKED_OFFLINE_ONLY`, token ước lượng `ESTIMATED_CHARS_DIV_4`).
   - Kiểm thử trên **phần cứng thật** (STM32/ESP32/FPGA/embedded targets).
   - **Rendering tài liệu ngoài** (`soffice`/LibreOffice, `pdflatex`, `pdftoppm`, visual QA); hành vi `pwsh` thực tế trên Linux/macOS giữ trạng thái `NOT TESTED` nếu không có `pwsh` trong môi trường chạy.

## Điểm mới trong đợt vá hậu kiểm toán độc lập ChatGPT (`2026-12-28`, hậu `3ad7d6e`)
1. **Đóng đủ `6` nhóm finding `A–F` trên nền `3ad7d6e` (đạt `40/40 PASS` trên `recheck.py` gốc):**
   - **Group A (`P1` — `_evidence_identity.py`, `_evidence_registry.py`, `_bki_fetch.py`):** Chặn fail-closed trường hợp có mặt nhưng `null`/rỗng/trắng/sai kiểu/ID lỗi trong `source-registry.json` trước bước chuẩn hóa; bảo toàn tương thích schema cũ thiếu trường tùy chọn, mảng `[]` hợp lệ và trạng thái `NONE` hợp lệ; giữ thứ tự kiểm tra `SCOPE_VIOLATION` -> `CHUNK_SHA256_TAMPERED` -> `SAFETY_STATE_UNVERIFIED` -> `STALE_SOURCE_DRIFT` trên cả SQLite FTS5 và JSON fallback (không rebuild index).
   - **Group B (`P2` — `_bki_fetch.py`, `_bki_live_state.py`):** Tách rõ hash dữ liệu đã lập chỉ mục (`indexed_body_sha256`, `indexed_body_sha256_verified`, phạm vi kiểm tra `expected_sha256`) khỏi hash nội dung trả về (`body_sha256_computed == returned_body_sha256 == SHA256(returned_chunk.body UTF-8)`), an toàn cho ký tự Unicode/tiếng Việt/regex `\1`; khi metadata body được cập nhật trực tiếp lúc fetch, đặt `body_reconciled_at_fetch=true` và `body_sha256_verified=false` (không ngụy tạo `verified=true`).
   - **Group C (`P2` — `tools/verify_release.py`):** Chuẩn hóa dấu phân cách `\` -> `/` trong chuỗi báo lỗi `UNSAFE_ZIP_MEMBER`/`SYMLINK_ZIP_MEMBER` đồng nhất giữa Windows và Linux trong khi vẫn giữ nguyên cơ chế chặn traversal/ổ đĩa/UNC/NUL/symlink (Linux runtime vẫn `NOT TESTED` trên host Windows hiện tại).
   - **Group D (`P2` — `tools/update_release_metadata.py`, `tests/test_ci_and_scopes.py`):** Phân tích cấu trúc YAML + lệnh thực thi bằng `shlex` cho `.github/workflows/verify-library.yml`; từ chối `--help`/`-h`, `--apply`, pattern test rỗng (`never_*.py`), `-k`, `continue-on-error: true`, `|| true`, `false &&`, thiếu runner `windows-latest`/`ubuntu-latest` hoặc thiếu `pymupdf`/`pyyaml`/`python-version`.
   - **Group E (`P2` — `tools/verify_release.py`, `skills/domain-skill-builder/scripts/_rp_routing.py`):** Phân tích có cấu trúc danh sách mode phân tách bằng dấu phẩy và đối chiếu chéo JSON <-> compact (`NONE`, trùng khóa, sai kiểu, `previous_activate`); mở rộng nhận diện phủ định theo mệnh đề Anh–Việt cho yêu cầu tạo skill cục bộ không đẩy lên central manifest trong khi vẫn chặn dứt điểm các yêu cầu thêm/đăng ký/đẩy lên central manifest và chống lách qua phủ định không liên quan.
   - **Group F (`P3` — `tools/verify_eval_locks.py`, `tests/test_v511_closure_remediation.py`):** Bổ sung tập ID chính xác cho `eval_91_prompts_unified.json` (`92` ID) và `rc3_holdout_prompts.json` (`30` ID), hoàn tất kiểm kê ID cho cả `9/9` bộ eval; chuyển test di trú `V5.1` (`d0753a8`) sang cơ chế di động qua biến môi trường `V51_BACKUP_ZIP` kèm xác thực toàn vẹn SHA-256 trước khi chạy.
2. **Mở rộng bộ kiểm thử hồi quy (`5` tệp mới `< 30 KB` cho các module hồi quy mục tiêu):** Bổ sung `tests/test_v511_{safety_registry,live_metadata_integrity,ci_and_zip_portability,routing_semantics,eval_and_migration}.py` và đồng bộ `tests/README.md`, `CHANGELOG.md`, `docs/DOMAIN_BUILDER_RETRIEVAL_BENCHMARK.md`, `docs/INDEPENDENT_REVIEWS.md`.
3. **Giới hạn trung thực tại mốc RC `4740ba7f` (trước đợt vá cuối `cbd21bc3`):** Gói RC `4740ba7f` chưa tự gắn nhãn `GO` khi bàn giao tái kiểm toán; kiểm thử `pwsh` Linux/macOS, `soffice`/`pdflatex` rendering, phần cứng thật và live LLM `34` skills giữ trạng thái **`NOT TESTED`** *(kết quả kiểm thử Windows và Linux độc lập sau bản vá `cbd21bc3` được ghi ở mục trên)*.

## Điểm mới trong đợt vá đóng chốt `V5.1.1-Hardened` (`2026-12-27`, hậu `b3da490`)
1. **Đóng dứt điểm 11/11 phát hiện từ Codex Closure Audit (`P1-01..P1-02`, `P2-01..P2-06`, `P3-01..P3-03`) + 2 regression kỹ thuật:**
   - **`P1-01` & `P1-02` (`domain-skill-builder`):** Hỗ trợ liên kết an toàn qua `conflict_with`, `primary_source_ids` và `supplementary_source_ids`, cô lập hub `conflict_with` vô hại (`NONE`), khử trùng lặp cảnh báo theo `(source_ids, normalized_warning)` giữ nguyên thông điệp `LIVE STOP`/registry reason thay vì section title chung, đối soát `source-registry.json` live trước mọi truy vấn search/fetch trên cả SQLite FTS5 & JSON fallback mà không rebuild toàn bộ chỉ mục, chặn fail-closed khi registry thiếu/hỏng JSON/sai UTF-8/sai kiểu thô (`conflict_with` string, `conflict_status` list, `conflict_with=[{}]`), ưu tiên `SCOPE_VIOLATION` trên chunk giả mạo khi registry lỗi, chia lô `200` điều kiện `LIKE` SQLite (`> 1000` nguồn không lỗi cây biểu thức) và loại backslash khỏi f-string để tương thích Python 3.10+.
   - **`P2-01`, `P2-02` & `P3-02` (Release Integrity):** `tools/verify_eval_locks.py --check-schemas` fail-closed khi manifest thiếu/rỗng/malformed/reparse/tái đưa skill retired vào manifest, kiểm tra đủ kiểm kê thực tế 9 tập eval (kể cả `V5-33` thiếu/null/empty primary & `HLD-*`), và loại phần tử không phải string khỏi tập trước khi hash. `tools/update_release_metadata.py` phân tích YAML đầy đủ để từ chối workflow rỗng/malformed/`if: false`/`true:`/`echo`/`python -c` giả khi kiểm tra phạm vi `dev_workspace`.
   - **`P2-03` & `P2-04` (Installer `tools/use-skills.ps1`):** Di trú an toàn từ project `V5.1` (`d0753a8`) có `android-adb-device-ops` (`MIGRATION [RETIRED]`, `[RETIRED-PRESERVED]`, giữ `required_safety_deps` khi còn skill retired/unknown trong ledger, bảo toàn file & `-Rollback`, vẫn từ chối cài mới/alias Android và fail-closed mọi unknown skill khác); bảo toàn tuyệt đối `AGENTS.md` unmanaged hoặc managed đã sửa **ngay cả khi truyền `-Force`**.
   - **`P2-05`, `P2-06`, `P3-01`, `P3-03` & Tài liệu:** Siết semantic check của `tools/verify_release.py --package-smoke`, phục hồi chặn `push directly to the central manifest` trong `_rp_routing.py`, loại false positive trên `"Build ... using the existing skill"` / `"build my ... debugging skills"` / `"Do not generate ... skill"`, sửa fixture kiểm toán `6` synthetic workspaces theo schema `2.0.0`, bổ sung `tests/test_rc3_hardening.py` & `tests/test_v511_closure_remediation.py` (`14` test hồi quy) vào `tests/README.md`, đồng bộ tài liệu `PyYAML` và hành vi `-Force` giữa `README.md`, `QUICKSTART.md` và `docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md`.
2. **Kiểm toán độc lập Codex CLI (`gpt-6.3-astra`, `--effort xhigh`, `--sandbox read-only`):**
   - **Round 1 (`01a2b64f-927e-7052-a157-3b2911b2f721`, `NO-GO`):** Đóng `4/11` (`P2-04`, `P2-06`, `P3-01`, `P3-02`), nêu phản ví dụ cụ thể cho `7 PARTIAL` + 2 lỗi kỹ thuật; toàn bộ đã được Antigravity vá và bổ sung vào `tests/test_v511_closure_remediation.py`.
   - **Round 2 (`01a2b72a-d178-7271-bb95-df11fb6f6745`, `BLOCKED`):** Probe ban đầu xác nhận bản vá `P1-01/P1-02` (`SAFETY_OVERRIDE_REQUIRED (SRC-EXT-5V): LIVE STOP 5V`) hoạt động trên cả `sqlite-fts5` và `json-fallback`, sau đó phiên bị **`BLOCKED` do hết credit workspace** (`tokens used: 77,384`, exit `1`). Không mở vòng 3 theo quy định.
3. **Kiểm chứng & Giới hạn mở giữ nguyên trung thực:** Toàn bộ `292/292` unit tests (`856.917s`, `REQUIRE_INTERNAL_CHECKSUMS=1`), `8/8` release gates (`--zip-only`/`--package-smoke` trên `537` tệp), `4/4` Local-First demos, `6/6` synthetic workspaces và `6/6` tập routing (`delta=0`) đều `PASS` trước commit. Chưa chạy LLM evaluation/billing trực tiếp (`LOCKED_OFFLINE_ONLY`, token đo theo `ESTIMATED_CHARS_DIV_4` vì thiếu `tiktoken`), chưa chạy LibreOffice/`pdflatex`/phần cứng thật/Linux-macOS `pwsh` thực tế, và `LICENSE` vẫn giữ chủ sở hữu giữ chỗ `"The Personal AI Skills Library Contributors"` chờ xác nhận trước khi công khai.

## Điểm mới trong `V5.1.1-Hardened` Final (`2026-12-26`, baseline `b3da490`)
1. **Hợp nhất sạch 34 skills trên nền `V5.1-Hardened` (`d0753a8`):**
   - Gỡ bỏ hoàn toàn `android-adb-device-ops`, preset `android-ops`, aliases `android`/`adb`, và toàn bộ tham chiếu/test WAL/Frida khỏi bản chính.
   - Bảo toàn **7/7 skill Apache-2.0** byte-identical với `d0753a8` (gồm `pptx` slim `5,761 B` / `1,224.25` est. body tokens + `tools/office_common/` SSOT `50/50 x 3`), **3 tài liệu `references/` V5.1** (`vivado-axi-dma-pynq-kria.md`, `peft-lora-qlora-vram-budget.md`, `pid-deeprl-mujoco-to-embedded.md`), và **toàn bộ từ khóa `V5.1` của 7 skill** (`ICLR`, `Overleaf`, `ICML`, `CVPR`, `Springer`, `Vietnamese`, `Word`, `backtraces`, `INT8-INT4`, `CMSIS-NN`, `idle-line`, `FreeRTOS`, `HAL`, `CubeMX`).
2. **Tối ưu token & điều tuyến nạp theo nhu cầu:** Thu gọn `AGENTS.md` xuống **`1,524 B`** (`<= 1.5 KB`), giữ `policies/language-policy.md` (`725 B`) và đưa bảng điều tuyến chi tiết sang `policies/skill-routing.md` (cài độc lập tới `.agents/policies/skill-routing.md` kèm verify/upgrade/rollback, không ghi đè `AGENTS.md` người dùng).
3. **Phục hồi có chọn lọc từ `V4.1` (`7301af2`):** Khôi phục 3 bảng trace cụ thể (PyTorch `Linear`, STM32 `GPIOA->MODER`, SystemVerilog `posedge clk`) trong `first-principles-tutor/references/dry-run-protocol.md` và cây thư mục 4 stack + mẫu `AGENTS.md`/`PROJECT_STATE.md` trong `folder-scaffold-organizer/references/four-stack-blueprints.md`.
4. **Chọn lọc cải tiến từ `V5.1.1` candidate & vá lỗi tồn đọng:** Tiếp nhận `tools/verify_eval_locks.py`, khóa `V51_ROUTING_HOLDOUT_EVALS.json` + chuẩn hóa tên `V5_ROUTING_AND_ANDROID_EVALS.sha256`, `verify_release.py` (`--zip-only`/`--package-smoke`), tách test & demo `< 30 KB/tệp` (giữ `validate_generated_skills.py` ổn định của V5.1), CI Windows/Linux, sửa nhận diện phạm vi cho Git worktree (`.git` file) & dev copy thiếu `.git`, vá `R3-04` quét đệ quy `.github` trong `.agents/`, và `R3-05` tài liệu hóa `PyYAML`.
5. **Bảo toàn 8 bộ eval lịch sử + 1 holdout:** Giữ nguyên byte-for-byte toàn bộ dataset khóa SHA-256 và áp dụng miễn trừ schema có phạm vi chính xác chỉ cho `android-adb-device-ops` theo ID ca lịch sử.

---

## Release Notes — Personal AI Skills Library `V5.1-Hardened` (Lịch sử)

**Ngày cập nhật:** `2026-12-25`
**Trạng thái lịch sử:** **`V5.1-Hardened` (`d0753a8`)**

### Điểm mới trong `V5.1-Hardened` (`2026-12-25`)
1. **Routing & Progressive Disclosure (Phase 1):** Bổ sung bảng `Skill Routing & Negative Triggers`; tinh gọn `skills/pptx/SKILL.md` từ `28,636` B xuống `5,761` B trên đĩa (`1,224.25` est. body tokens `<= 1,300`) kèm 3 tài liệu `skills/pptx/references/*.md`.
2. **Office Single Source of Truth (Phase 2):** Đồng bộ `tools/office_common/` (`50` tệp) sang `skills/{docx,pptx,xlsx}/scripts/office/` qua `tools/sync_office_common.py --check/--apply` và kiểm tra parity trong `tests/test_release_integrity.py`.
3. **Module hóa an toàn `< 30 KB/tệp` cho các module mục tiêu (Phase 3):** Tách `build_knowledge_index.py`, `research_planner.py`, `_evidence.py`, `detect_knowledge_changes.py`, `context_opt.py` và bộ test `test_domain_builder_local_first_and_review_fixes.py` thành các module nhỏ gọn bảo toàn 100% API/CLI/standalone installability.
4. **Mở rộng `references/` (Phase 4):** Mở rộng `references/` cho `rtl-systemverilog-mentor` (Vivado AXI-Stream/DMA, PYNQ-Z2/Kria K26), `scientific-dl-experiment-rigor` (PEFT/LoRA/QLoRA T4 VRAM), `sim-to-real-edge-ai` (PID + PPO MuJoCo sang nhúng). *(Đã bổ sung và sau đó retired `android-adb-device-ops` trong bản Final 34 skills.)*
5. **Tài liệu, Eval & Tự động hóa bảo trì (Phase 5):** Chuyển `10` báo cáo lịch sử vào `docs/archive/`, bổ sung `tools/audit_skill_budget.py`, `tools/verify_release.py`, `tests/test_maintenance_tools.py`, `evals/V5_ROUTING_AND_ANDROID_EVALS.json` (`28` ca, khóa SHA-256) và `tests/test_routing_and_android_evals.py`.

---

## Release Notes — Personal AI Skills Library `V5.0-RC3-Hardened` (`5.0.0-db4` Follow-up)

**Ngày cập nhật:** `2026-12-24`
**Trạng thái:** **`V5.0-RC3-Hardened` + `domain-skill-builder` (`5.0.0-db4` Follow-up) — PHIÊN BẢN CHÍNH SỬ DỤNG CÁ NHÂN (`CONDITIONAL GO`)**
**Ghi chú:** Thăng cấp lên nhánh `main` thay thế bản `V5.0-RC3-Hardened` `33` skill (commit `8da3636`). Giữ nguyên `library_version: "V5.0-RC3-Hardened"` và bảo toàn nguyên vẹn `33/33` skill cũ; giữ duy nhất một bản sao lưu rollback ngoài repository (`Previous-Main.zip` cho commit `8da3636`); chưa gắn tag `V5.0 Stable`.

### Điểm mới trong đợt thăng cấp `5.0.0-db4` Follow-up (`2026-12-24`)
1. **Skill thứ 34 `domain-skill-builder` (`5.0.0-db4`, `31` tệp / `740,064` B, `tree_sha256: 65ff96f7723df587822c95f9acbc56d0abc6ec4a3f00f675a796e94e6c353480`) & Preset thứ 25 `domain-builder`:**
   - Hoàn thiện **Local-First Knowledge Policy**, ba chế độ nghiên cứu trực giao (`QUICK` / `STANDARD` mặc định / `DEEP`), trích xuất đa định dạng (`extract_document.py`), ma trận bằng chứng 10 chiều (`_evidence.py`), kiểm tra Git privacy fail-closed (`git_privacy.py`), chỉ mục tìm kiếm Schema `2.2.0` (SQLite FTS5 + gập `đ/Đ → d/D` + JSON fallback), và cập nhật tăng dần bảo toàn chỉnh sửa người dùng 3 chiều.
   - Đóng dứt điểm `LF-01..LF-05`, bản vá hậu Round 2 (`R2-01..R2-23`), và hậu kiểm độc lập **`DB4-01..DB4-04`** + **`R2-12`/`R2-15`** (đối soát live state/hash khi truy xuất cả `VERIFIED_ELIGIBLE` lẫn `HISTORICAL_ONLY`, tách chủ đề con khỏi câu hỏi và tên chủ đề bao hàm nhau như `reset` vs `asynchronous reset`, cô lập mô phỏng Windows & báo thiếu PowerShell).
2. **Bảo toàn tuyệt đối di sản & bộ đánh giá:**
   - `33/33` skill nền (`279` tệp) giữ nguyên byte-identical so với commit `8da3636`; giữ nguyên `7/7` bộ eval khóa SHA-256 (`Locked92`, `Holdout30`, `V5_48`, `Supplementary24`, `Language36`, `Discovery64`, `ResearchModes40`), chính sách tiếng Anh nội bộ / tiếng Việt mặc định, `use-skills.ps1 -Upgrade`, và đầy đủ bản quyền/attribution Apache-2.0 (`THIRD_PARTY_NOTICES.md`).
3. **Kết quả kiểm thử & Giới hạn trung thực (`CONDITIONAL GO` / `HOLD` public):**
   - `243/243` tests PASS trên Windows (`242/243` sandbox + `1/1` authorized NTFS hardlink; `137` domain-builder tests), `8/8` `test_release_integrity.py` (`REQUIRE_INTERNAL_CHECKSUMS=1`), `24/24` independent review tests (`3/3` suites), và `4/4` runnable synthetic Local-First demos (`SIMULATED_SYNTHETIC_FIXTURES`).
   - **Giới hạn mở bắt buộc giữ nguyên:** Codex CLI Round 3 cho `5.0.0-db4` bị **`BLOCKED` do hết credit workspace** (**không** tuyên bố Round 3 pass); chưa chạy LLM evaluation/billing benchmark trực tiếp (`LOCKED_OFFLINE_ONLY`, token theo `ESTIMATED_CHARS_DIV_4`); bản chính sẵn sàng cho sử dụng cá nhân (`CONDITIONAL GO`) và **`HOLD`** cho phát hành công khai/production rộng rãi.

---

### Điểm mới trong nền `V5.0-RC3-Hardened` (`8da3636`) so với pre-promotion (`3649679f...`)
1. **Chính sách ngôn ngữ dùng chung (`English internal + Vietnamese default responses`):**
   - `policies/language-policy.md` (`725` B) là nguồn duy nhất; kích hoạt tự động qua `AGENTS.md` (gốc thư viện & project đích cho Codex CLI/Antigravity) và `.agents/rules/language-policy.md` (Antigravity).
   - Không lặp khối hướng dẫn trong `33` skill (`0` byte tăng thêm trên `SKILL.md`); giữ nguyên `7/7` skill Apache-2.0.
   - Không bao giờ ghi đè `AGENTS.md` do người dùng tự quản lý; hỗ trợ `-SkipLanguagePolicy` và `-Rollback` sạch.
2. **Phân biệt phiên bản & nâng cấp an toàn (`-Upgrade`):**
   - `manifests/skills-manifest.json` và `presets/presets-index.json` đặt `V5.0-RC3-Hardened` (giữ nguyên nhãn lịch sử trong `test_records[]`).
   - Trình cài đặt hiển thị rõ `UP-TO-DATE`, `OUTDATED`, `MODIFIED`, `UNMANAGED`, `CONFLICT`, `MISSING`, `VERIFIED` và bổ sung `-Upgrade` (có `-Preview`, backup, kiểm tra SHA-256, `-Rollback`) cùng mục **`13`** trong menu tiếng Việt.
3. **Bộ đánh giá ngôn ngữ độc lập & đính chính rubric:**
   - Thêm `evals/RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca `LANG-01..LANG-36`, `17` nhóm, khóa SHA-256, `0` trùng lặp).
   - Đính chính điểm rubric 14 tiêu chí: `8.01 / 10` → **`8.04 / 10`** (`8.038`) trong `docs/archive/RC3_FINAL_RELEASE_DECISION.md`.
   - Ghi nhận kiểm chứng độc lập của ChatGPT trên ZIP `3649679f...` (`346/346` checksum, `91` Linux PASS / `9` PS skipped, `92/92` CLI cases, `48/48` P1 residual cases, LaTeX smoke test OK) tách biệt rõ với bộ test hậu promotion.

### Nền tảng Hardening đã bao gồm
- `context_opt.py`: tách `--format` khỏi redaction policy (`strict` mặc định cả JSON & compact), `--raw-source` opt-in (`allow_abbrev=False`), `--path-mode relative` lexical, ghi `--raw-out` nguyên tử, xử lý P1 residual `R1-01`/`R1-02`/`R1-03`/`R1-05`/`R1-14`.
- `tests/test_release_integrity.py`: parser Markdown bỏ qua inline/fenced/indented code, Windows dot-path guard, 3 scope cô lập (`standalone_release`/`dev_workspace`/`audit_installed_project`), `CHECKSUMS.sha256` nội bộ.
- `scientific-dl-experiment-rigor` & 5 skill phần cứng: gỡ giả định cứng adapter-only/`ln(C)`/`loss -> 0`, thêm 6 mức bằng chứng phần cứng, guard riêng tư `computer-vision-workflow`.

*Chi tiết: `docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md`, `docs/archive/CHATGPT_FINDINGS_RESOLUTION.md`, `docs/archive/RC3_HARDENING_REPORT.md`, `docs/archive/RC3_SKILL_QUALITY_MATRIX.md`, `docs/archive/RC3_FINAL_RELEASE_DECISION.md`, `docs/INDEPENDENT_REVIEWS.md`, `docs/archive/CODEX_FINAL_REVIEW.md`.*
