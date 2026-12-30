# Đánh giá Độc lập (`INDEPENDENT_REVIEWS.md`)

Tài liệu này là trang chỉ mục tổng hợp kết quả kiểm chứng và phản biện độc lập cho **`V5.2.0` — Effectiveness & Verification** (xem thêm `docs/V52_BENCHMARK_METHODOLOGY.md`), cùng lịch sử kiểm toán **`V5.1.1-Hardened`**, **`V5.1-Hardened`** và **`V5.0-RC3` / `domain-skill-builder` (`docs/archive/`)**. Không giả lập kết quả hoặc suy diễn các vòng bị chặn bởi quota.

---

## 0. Đánh giá & Kiểm chứng `V5.2.0` (Round 1–3 Codex CLI `gpt-6.3-astra`)

- **Codex CLI Round 1 (`73526041`, `NO-GO`: `1 P0, 14 P1, 9 P2`) & Round 2 (`25585190`, `NO-GO`: `2 P0, 27 P1, 6 P2, 1 P3 = 36` findings):** Rà soát thiết kế benchmark, routing, claim audit, toán kỹ thuật, toolchain/RTL safety, cache invalidation và redaction; các bản vá được khóa regression trong `tests/test_v52_r1_remediation.py` (`R1-G01..G15`) và `tests/test_v52_r2_remediation.py` (`R2-G01..G16`), ngoại trừ một số mục bị Codex R3 mở lại ở dưới.
- **Codex CLI Round 3 (`FINAL AUDIT` trên commit `4c114437ab85bf282ff9af88a55705f47a2d9541`):** Phán quyết **`NO-GO`** (`3 P0, 13 P1, 7 P2, 1 P3 = 24` findings — mở lại `R2-P0-01` cùng các lỗ hổng về di trú chỉ mục KB V5.1.1 thiếu `indexed_kb_artifacts`, snapshot nguyên tử khi build KB, cache subset thiếu candidate, `operation_allowed` ở 0-hit, claim entity swap, cổng lệnh vật lý `python -m` / `arduino-cli --upload`, negation theo dấu phẩy, ancestor `.git`/UNC ở `learner_profile`, rò rỉ nhãn ở benchmark v1, quy gán sai fixture/metric/ablation và văn bản khẳng định vượt bằng chứng).
- **Trạng thái hậu Round 3 (tối đa 3 vòng Codex, không mở Round 4):** Toàn bộ `24/24` findings của Round 3 đã được Antigravity vá tại commit ứng viên mới (`80be2b3d`), khóa thêm trong `tests/test_v52_r3_remediation.py` và `tests/test_v52_benchmark_harness.py` (label invariance 230 ca), làm lại harness benchmark v2.0.0 và bộ chấm pilot, và gửi ChatGPT kiểm toán độc lập gói `V520-ChatGPT-Independent-Review.zip`.

### 0.1. Đóng chốt hậu kiểm toán độc lập ChatGPT trên `80be2b3d` (`V520-80be2b3d-Independent-Reaudit.zip` -> nhánh `fix/v5.2.0-audit-closure`)

- **Phát hiện từ tái kiểm toán độc lập trên `80be2b3d` (`NO-GO`):** Chỉ ra lỗ hổng ở `P1-03` (tráo thực thể/điện áp chân/`respectively`/`<=` vs `>`/phủ định Việt–Anh và trộn khớp văn bản với semantic entailment), `P1-04` (`--target flash-board`, `--upload=true`, `-tupload`, chuỗi lệnh/wrapper chưa chặn đủ), `P1-05` & router (nhiều câu tiếng Việt CLA/RCA, gợi ý từng bước, slide sang KB + tutor, phủ định sau dấu phẩy và chữ `PDF`), `P1-13` (rớt dòng timing/WNS/linker/brownout/cảnh báo Việt ở đầu/giữa log, thiếu khai báo bỏ sót), `P2-02` (`verify_linear_system_2x2` thiếu chuẩn hóa thang `x*I` tại `1e-200` / `1e200`), `P2-01` (bộ chấm pilot gốc thiên về từ khóa/chỉ phân tích bề mặt không kiểm đáp số cuối & comment RTL), cùng các sai lệch đo đạc `P1-09/11/12/13` ở benchmark (`V52-RET-008`/`CNF-028`, `DOC-002`, `TOK-008`, `RND-029`, công thức cứng trong `execute_academic_case`, hằng `has_crit=True`, sai lệch byte LF vs CRLF).
- **Khắc phục & Đóng gói kiểm chứng (`tests/test_v52_closure_audit.py` + `tools/grade_live_pilot.py` + `tools/_v52_bench_academic{,_dyn}.py`):**
  - Vá toàn bộ các lỗ hổng an toàn (`P1-03`, `P1-04`, `P1-05` gồm tách `dùng` vs `đừng`, `P1-13`, giữ đủ `P0` trên `m1/m2` tách file `relevant_topics=["sensor"]`, `P2-02` `frexp`/`ldexp` 2×2).
  - Đưa bộ chấm kết luận `tools/grade_live_pilot.py` vào mã nguồn chính thức, loại bỏ `6/6` phản ví dụ ngụy tạo, bổ sung kiểm AST toán động và parity LF/CRLF `100%` cho benchmark v2.1.0, tách bạch `6` dòng đổi do bộ chấm với `5` dòng đổi do sửa công cụ trên `230` ca (`169 pass / 8 fail / 53 missing`, `0 losses`).
  - **Giới hạn trung thực giữ nguyên:** Chưa mở vòng Codex mới (đã dùng đủ 3 vòng), `HARDWARE_NOT_TESTED`, `TOKEN_USAGE_UNAVAILABLE`, `ROUTING_UNOBSERVABLE`, `LINUX_NOT_TESTED_NO_WSL_ON_HOST`, chưa chạy live holdout mù đa model; chờ ChatGPT kiểm toán lại gói closure trước khi ra quyết định thăng cấp.

### 0.2. Khắc phục `C1–C5` hậu kiểm toán độc lập trên `d2c26506` (`V520-d2c26506-Independent-Audit.zip` -> nhánh `fix/v5.2.0-final-c1-c5`)

- **Phát hiện kiểm toán độc lập trên `d2c26506` (`19/53` fail trên `gate.py`):** Chỉ ra `5` nguyên nhân gốc: **`C1`** mất tiền điều kiện/ngoại lệ/đảo trạng thái có nguồn–mất nguồn trong claim audit & trộn khớp cấu trúc với semantic entailment; **`C2`** `is_plain_python_offline` mặc định mọi lệnh Python thường là an toàn & một số cờ cấu hình build tùy biến lọt `SAFE_OFFLINE_ONLY`; **`C3`** mất phần thập phân/phân số/ký hiệu khoa học có dấu khi parse cận tích phân, kiểm AST cứng `0.25`, `math.isclose` mặc định ở `[10^10, 10^10+1]`, và nhãn `VERIFIED` khi bất đồng; **`C4`** gộp hệ gần suy biến hữu hạn vào `SINGULAR` (`EXACT_ANALYTIC`) thay vì phân tách bằng hữu tỉ & `NUMERICAL_LIMIT`; **`C5`** bộ chấm pilot thiếu trục xác nhận thực thi tách biệt, có nguy cơ chấm qua tên phương pháp suông hoặc testbench `$display` giả.
- **Khắc phục & Kiểm chứng (`tests/test_v52_final_c1_c5_remediation.py`, `16/16 PASS`):**
  - Vá toàn bộ `C1–C5` trên nhánh riêng từ `d2c26506`, nâng `gate.py` từ `34/53` lên **`53/53 PASS`** (`0` violations trên `audit_skill_budget.py`, giữ nguyên `evals/`, `7/7` Apache-2.0 và `tools/office_common/`).
  - Đối chiếu `230` ca cùng bộ chấm (`d2c26506` vs sau sửa, LF == CRLF): `169 pass / 8 fail / 53 missing` (`0` thay đổi; giữ nguyên `8` ca fail cũ), C99 GCC `3/3` & RTL ModelSim `6/6` `PASS`; **chấm lại `36` đáp án pilot cũ** (không sinh mới): `A 33.33%`, `B 100.0%`, `C 100.0%`, `execution_confirmed=0/36`, `changed=0/36`.
  - **Trạng thái & Giới hạn giữ nguyên:** Chưa mở thêm vòng Codex, giữ `V5.1.1-Hardened` (`d9561faa`) là Stable, chưa công bố `V5.2.0` Stable khi chờ ChatGPT tái kiểm toán; giữ nguyên `HARDWARE_NOT_TESTED`, `TOKEN_USAGE_UNAVAILABLE`, `ROUTING_UNOBSERVABLE`, `LINUX_NOT_TESTED_NO_WSL_ON_HOST` và `blind_holdout: false`.

---

## 1. Hợp nhất `V5.1.1-Hardened` Final (34 Skills) & Kiểm toán So sánh Lịch sử

- **Kiểm toán lịch sử `V4.1 -> RC3 -> DB4 -> V5.1 -> V5.1.1`:** Phát hiện việc chép bảng routing vào `AGENTS.md` ở `V5.1`/`V5.1.1` làm phình `always-on` (`4,001 B -> 7,233 B`), sửa 7 `SKILL.md` description ở `V5.1.1` làm rơi từ khóa (`ICLR`, `Overleaf`, `backtraces`, `CMSIS-NN`, `idle-line`), và lỗi `TRI._default_scope()` trên dev copy thiếu `.git`. Tham khảo phản biện so sánh độc lập qua Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`, Round 1/1, session `01a2b2b6-2e13-7212-8d4a-9575cb3ea8c7`).
- **Hợp nhất sạch theo Phương án 1 (`release/v5.1.1-hardened-final` từ `d0753a8`, baseline `b3da490`):** Gỡ bỏ `android-adb-device-ops` (`34` skills / `25` presets / `14` aliases / `11` legacy), giữ nguyên `7/7` Apache-2.0 byte-identical, giữ 3 `references/` mới & 7 description `V5.1`, khôi phục bảng trace & blueprint `V4.1` vào `references/`, thu gọn `AGENTS.md` (`1,524 B` + `.agents/policies/skill-routing.md` nạp theo nhu cầu), giữ test split `<30 KB` + `verify_eval_locks.py` + `verify_release.py`, và vá scope detection / `R3-04` / `R3-05`.
- **Đợt sửa lỗi hậu kiểm toán độc lập ChatGPT trên `3ad7d6e` (`2026-12-28`, nhánh `fix/v5.1.1-final-independent-audit`):**
  - **Kiểm toán độc lập của ChatGPT trên `3ad7d6e` (`V511-3ad7d6e-Independent-Audit.zip`):** Chạy bộ thăm dò `recheck.py` (`40` observations) ghi nhận `12/40 PASS` (`1` failure trên Linux full suite `292` tests do dấu `\` trong `UNSAFE_ZIP_MEMBER`) và mở `6` nhóm finding `A–F` (A `P1` fail-open trên trường thô `source-registry.json`, B `P2` lệch `body_sha256_computed` khi live overlay metadata body, C `P2` dấu `\`/`/` trên Linux ZIP test, D `P2` nhận nhầm workflow YAML yếu ngữ nghĩa, E `P2` kiểm tra substring `E` trong `NONE` ở compact CLI & phủ định Anh–Việt ở `_rp_routing.py`, F `P3` thiếu `id_set` ở `2` eval cũ & đường dẫn cứng `V51_BACKUP_ZIP`).
  - **Khắc phục & tái kiểm chứng trên Windows:** Đã vá đủ `A–F`, nâng `recheck.py` nguyên bản từ `12/40` lên **`40/40 PASS`** và bổ sung `5` tệp regression mới `< 30 KB/tệp`; **chưa** tuyên bố `READY FOR MAIN` khi chưa nhận kết luận tái kiểm toán từ ChatGPT, và ghi nhận trung thực Linux runtime **`NOT TESTED`** trên host Windows hiện tại.
- **Đợt sửa lỗi đóng chốt hậu `b3da490` (`2026-12-27`, `11/11` findings `P1-01..P3-03`):**
  - **Codex Closure Audit ban đầu trên `b3da490`:** phát hiện `2 P1` (`P1-01` thiếu cảnh báo khi chỉ có `conflict_with`, `P1-02` cache/index safety lỗi thời khi chỉ sửa `source-registry.json`), `6 P2` (`P2-01..P2-06`), `3 P3` (`P3-01..P3-03`).
  - **Codex CLI Round 1 Re-Audit (`gpt-6.3-astra`, `--effort xhigh`, `--sandbox read-only`, session `01a2b64f-927e-7052-a157-3b2911b2f721`, `NO-GO`):** `4 CLOSED` (`P2-04`, `P2-06`, `P3-01`, `P3-02`), `7 PARTIAL` (`P1-01`, `P1-02`, `P2-01`, `P2-02`, `P2-03`, `P2-05`, `P3-03`), `0 P0`, kèm 2 regression kỹ thuật (`SQLite OR > 1000` và `Python 3.10 f-string backslash`). Toàn bộ 7/7 `PARTIAL` và 2 regression kỹ thuật đã được vá và bổ sung kiểm thử đối kháng trong `tests/test_v511_closure_remediation.py` (`14` test).
  - **Codex CLI Round 2 Conditional Re-Audit (`gpt-6.3-astra`, `--effort xhigh`, `--sandbox read-only`, session `01a2b72a-d178-7271-bb95-df11fb6f6745`, `BLOCKED`):** Probe đầu tiên trên `P1-01/P1-02` xác nhận cảnh báo `SAFETY_OVERRIDE_REQUIRED (SRC-EXT-5V): LIVE STOP 5V` hiển thị chính xác trên cả `sqlite-fts5` và `json-fallback` (`safety_state_verified=True`), sau đó phiên bị dừng do **`ERROR: Your workspace is out of credits`** (`tokens used: 77,384`, exit `1`). Không mở thêm Round 3.

---

## 2. Lịch sử kiểm toán `V5.1-Hardened` (`Codex CLI`, `gpt-6.3-astra`, `xhigh`, `read-only`)

| Vòng | Trọng tâm | Phán quyết Codex | Tổng kết thực tế |
|---|---|---|---|
| **V5.1 Round 1** | Architecture, routing, compatibility & modularization | `NO-GO` | `0 P0`, `3 P1` (`R1-01..R1-03`), `5 P2` (`R1-04..R1-08`), `3 P3` (`R1-09..R1-11`). Đã sửa toàn bộ P1 và bổ sung `tests/test_maintenance_tools.py` + `tests/test_routing_and_android_evals.py`. |
| **V5.1 Round 2** | Security, privacy, WAL/tx safety, regression & R1 patches | `NO-GO` | Round 1 disposition: `7 CLOSED`, `4 PARTIALLY_CLOSED`, `0 STILL_OPEN`. Findings mới Round 2: `0 P0`, `4 P1` (`R2-01..R2-04`), `5 P2` (`R2-05..R2-09`), `2 P3` (`R2-10..R2-11`); 210/210 hàm modularized & 60/60 split tests khớp AST baseline. |
| **V5.1 Round 3 (FINAL)** | Final review & release readiness (tối đa 3 vòng) | `NO-GO` | Pre-R2 disposition: `4 CLOSED`, `11 PARTIALLY_CLOSED`, `0 STILL_OPEN`. Findings mới Round 3: `0 P0`, `4 P1` (`R3-01..R3-04` về rollback retry/concurrent edits/`rollback_force`/OS lock race), `7 P2` (`R3-05..R3-11`), `2 P3` (`R3-12..R3-13`). |

> [!NOTE]
> Toàn bộ `R3-01..R3-13` (gồm OS-kernel `kb_mutex`, thống nhất recovery & postcondition rollback + `_sqlite_logical_sig`, kiểm tra `rollback_force` & `recovery_origin`, hook private `R3-09`, và siết clean-tree/preflight/smoke ledger) đã được Antigravity triển khai trong `V5.1` (`d0753a8`) và giữ nguyên trong bản hợp nhất `V5.1.1-Hardened` Final 34 skills.

---

## 3. Lưu trữ báo cáo & quyết định lịch sử (`docs/archive/`)

Toàn bộ `10` báo cáo review/audit/decision từ các chu kỳ V5.0-RC3 và `domain-skill-builder` đã được lưu trữ nguyên vẹn trong `docs/archive/`:

- **Chu kỳ `V5.0-RC3` & Hardening:**
  - [archive/CODEX_FINAL_REVIEW.md](archive/CODEX_FINAL_REVIEW.md) — chi tiết `F-01..F-20`, `R3-01..R3-08`, Round 4/5, và bản vá cuối `R3-03`.
  - [archive/CHATGPT_FINDINGS_RESOLUTION.md](archive/CHATGPT_FINDINGS_RESOLUTION.md) — đối chiếu `11/11` mục `CG-01..CG-11`.
  - [archive/RC3_HARDENING_REPORT.md](archive/RC3_HARDENING_REPORT.md) — báo cáo gia cố bảo mật `V5.0-RC3-Hardened`.
  - [archive/RC3_SKILL_QUALITY_MATRIX.md](archive/RC3_SKILL_QUALITY_MATRIX.md) — ma trận chất lượng `33` skill nền V5.0.
  - [archive/RC3_FINAL_RELEASE_DECISION.md](archive/RC3_FINAL_RELEASE_DECISION.md) — quyết định phát hành RC3 (điểm rubric `8.04 / 10`).
- **Chu kỳ `domain-skill-builder` (`5.0.0-db1..db4`):**
  - [archive/DOMAIN_BUILDER_RESEARCH_AUDIT.md](archive/DOMAIN_BUILDER_RESEARCH_AUDIT.md) — phân tích khoảng trống trước khi xây dựng Skill #34.
  - [archive/DOMAIN_BUILDER_CHATGPT_FINDINGS.md](archive/DOMAIN_BUILDER_CHATGPT_FINDINGS.md) — xử lý `CG-01..CG-04` và chế độ `QUICK`/`STANDARD`/`DEEP`.
  - [archive/DOMAIN_BUILDER_TEST_REPORT.md](archive/DOMAIN_BUILDER_TEST_REPORT.md) — báo cáo kiểm thử `16` synthetic workspaces, `Research Intelligence` và `Local-First`.
  - [archive/DOMAIN_BUILDER_CODEX_REVIEW.md](archive/DOMAIN_BUILDER_CODEX_REVIEW.md) — tổng hợp kiểm toán Codex CLI cho `domain-skill-builder` (gồm trạng thái `BLOCKED` ở Round 3 `5.0.0-db4` do hết credit workspace).
  - [archive/DOMAIN_BUILDER_FINAL_DECISION.md](archive/DOMAIN_BUILDER_FINAL_DECISION.md) — phán quyết thăng cấp `5.0.0-db4` (`CONDITIONAL GO`).

Xem thêm tài liệu kiến trúc và benchmark hiện hành: [ARCHITECTURE.md](ARCHITECTURE.md) · [BENCHMARKS_AND_DISCOVERY.md](BENCHMARKS_AND_DISCOVERY.md) · [LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md).
