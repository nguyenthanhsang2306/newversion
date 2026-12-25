# Đánh giá Độc lập (`INDEPENDENT_REVIEWS.md`)

Tài liệu này là trang chỉ mục ngắn gọn tổng hợp kết quả kiểm chứng và phản biện độc lập cho phiên bản **`V5.1-Hardened`**, đồng thời dẫn chiếu tới các báo cáo lịch sử V5.0 đã được lưu trữ tại `docs/archive/`. Không giả lập kết quả hoặc suy diễn các vòng bị chặn bởi quota.

---

## 1. Kiểm toán độc lập `V5.1-Hardened` (`Codex CLI`, `gpt-6.3-astra`, `xhigh`, `read-only`)

| Vòng | Trọng tâm | Phán quyết Codex | Tổng kết thực tế |
|---|---|---|---|
| **V5.1 Round 1** | Architecture, routing, compatibility & modularization | `NO-GO` | `0 P0`, `3 P1` (`R1-01..R1-03`), `5 P2` (`R1-04..R1-08`), `3 P3` (`R1-09..R1-11`). Đã sửa toàn bộ P1 và bổ sung `tests/test_maintenance_tools.py` + `tests/test_routing_and_android_evals.py`. |
| **V5.1 Round 2** | Security, privacy, WAL/tx safety, regression & R1 patches | `NO-GO` | Round 1 disposition: `7 CLOSED`, `4 PARTIALLY_CLOSED`, `0 STILL_OPEN`. Findings mới Round 2: `0 P0`, `4 P1` (`R2-01..R2-04`), `5 P2` (`R2-05..R2-09`), `2 P3` (`R2-10..R2-11`); 210/210 hàm modularized & 60/60 split tests khớp AST baseline. |
| **V5.1 Round 3 (FINAL)** | Final review & release readiness (tối đa 3 vòng) | `NO-GO` | Pre-R2 disposition: `4 CLOSED`, `11 PARTIALLY_CLOSED`, `0 STILL_OPEN`. Findings mới Round 3: `0 P0`, `4 P1` (`R3-01..R3-04` về rollback retry/concurrent edits/`rollback_force`/OS lock race), `7 P2` (`R3-05..R3-11`), `2 P3` (`R3-12..R3-13`). |

> [!NOTE]
> **Xử lý hậu Round 3 & Trạng thái phát hành:** Toàn bộ `R3-01..R3-13` (gồm OS-kernel `kb_mutex`, thống nhất recovery & postcondition rollback + `_sqlite_logical_sig`, kiểm tra `rollback_force` & `recovery_origin`, hook private `R3-09`, và siết clean-tree/preflight/smoke ledger) đã được Antigravity triển khai và kiểm chứng bằng `tests/test_v51_hardening_regressions.py` (`8` tests) cùng bộ hồi quy `265` tests. Do quy trình giới hạn tối đa **3 vòng Codex CLI**, các bản vá hậu Round 3 **chưa qua Codex CLI Round 4**, đồng thời LLM live discovery `35` skills và phần cứng Android/AVD/FPGA/GPU/embedded vẫn là `NOT TESTED` — bản `V5.1-Hardened` dừng ở trạng thái **`CONDITIONAL GO` (sử dụng/kiểm thử cục bộ cá nhân)** và **`HOLD` (thăng cấp/push chính thức)** tại Final User Checkpoint.

---

## 2. Lưu trữ báo cáo & quyết định lịch sử (`docs/archive/`)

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
