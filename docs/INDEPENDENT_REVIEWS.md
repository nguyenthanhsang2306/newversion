# Đánh giá Độc lập (`INDEPENDENT_REVIEWS.md`)

Tài liệu này tóm tắt trung thực các vòng kiểm chứng độc lập của **Antigravity** và **Codex CLI** đối với thư viện V5.0. Không giả lập, không ngoại suy các vòng bị chặn bởi quota.

---

## 1. Ma trận phán quyết độc lập 5 mức (`V5.0-RC3` — sau Final Security Patch `R3-03`)

| Mức độ | Antigravity (sau Final Patch `R3-03`) | Codex CLI (`gpt-6-sol`, `Round 5` — trước Final Patch `R3-03`) |
|---|---|---|
| **`READY FOR CONTROLLED USE`** | **`PASS`** *(chế độ `STRICT` mặc định đóng toàn bộ phản ví dụ Round 4 & Round 5; `84/84 PASS`)* | **`No`** *(trước Final Patch `R3-03`; chưa chạy vòng Codex thứ 6 theo yêu cầu Người dùng)* |
| **`READY FOR DEFAULT USE`** | **`CONDITIONAL PASS`** *(còn giới hạn phi-mã-nguồn & chưa re-audit Codex bản vá cuối)* | **`No`** |
| **`READY FOR GITHUB PRIVATE RELEASE`** | **`PASS`** *(`0` rò rỉ trên `342` tệp, privacy regex tổng quát, clone sạch `core.autocrlf=true`)* | **`No`** |
| **`READY FOR GITHUB PUBLIC RELEASE`** | **`HOLD`** *(cần điền chủ bản quyền `LICENSE` và kiểm thử ngoài Windows PS 5.1)* | **`No`** |
| **`READY FOR FULL REPLACEMENT`** | **`CONDITIONAL PASS`** *(đủ điều kiện kỹ thuật về bảo mật/installer/di động để Người dùng duyệt thay V4.1)* | **`No`** |

Chi tiết đầy đủ `F-01..F-20`, `R3-01..R3-08`, Round 4, Round 5 và **Section 9 (RC3 Final Security Patch `R3-03`)**: **[CODEX_FINAL_REVIEW.md](CODEX_FINAL_REVIEW.md)**.

---

## 2. Các vòng đánh giá đã hoàn thành vs bị chặn

| Vòng | Agent | Trạng thái | Tóm tắt nội dung |
|---|---|---|---|
| **M5-TO Review** | Antigravity + Codex CLI | Hoàn thành | Codex phát hiện `UI-09` (rơi dòng thứ 3 `exit code 1`), `UI-10a` (ledger lưu plaintext `snapshot_lines`), `UI-10b` (benchmark scorer cố định `1.0`), `UI-01` (`accept_changes.py` profile `/tmp`), `UI-11` (metadata manifest). |
| **RC2 Round 3B** | Codex CLI | **`PASS` *(phạm vi RC2)*** | Xác minh đóng `UI-09`, `UI-10a`, `UI-10b`, `UI-11`; xác nhận `5/5` NC và fairness gate `INCOMPARABLE_QUALITY_MISMATCH`. |
| **RC3 Round 1 RCA** | Codex CLI (`read-only`) | Hoàn thành (`exit 0`) | Phát hiện 2 lỗi P0 (`--raw-out` thiếu `samefile`, `repo-delta` thiếu `repo_root`/self-skip), tài liệu cũ `difflib.unified_diff`, phân loại 11 ca cả V4.1/V5 cùng sai. |
| **RC3 Round 2A Impl** | Codex CLI | Hoàn thành (`exit 0`) | Nâng cấp `context_opt.py` (`--format compact`, `recommend_mode()`, 2 bản vá P0, giữ tương thích ngược JSON mặc định) + 14 unit test. |
| **RC3 Final Offline Audit** | Antigravity | Hoàn thành | Xác minh `88/88` unit test (gồm NTFS hardlink ngoài AppContainer), 12 hạng mục bảo mật/chất lượng, đính chính `C07` (M4 chọn `humanizer`), phát hiện `P2` metadata lag `V5.0-RC2` (đã khắc phục trong bản release standalone này). |
| **RC3 Round 3 Cross-Review** *(lịch sử trước nạp credit)* | Codex CLI (`read-only`) | **`BLOCKED — QUOTA_EXHAUSTED`** | Workspace hết credit (`Your workspace is out of credits`). **Bảo toàn nguyên trạng lịch sử.** |
| **Post-Packaging Review — Round 1** | Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`) | Hoàn thành (`68` lệnh, `exit 0`) | Audit độc lập `15` hạng mục + `6` trọng điểm trên gói standalone; phát hiện **`20` mục** (`0` P0, `7` P1 `F-01..F-07`, `11` P2 `F-08..F-18`, `2` P3 `F-19..F-20`). |
| **Post-Packaging Review — Round 2** | Antigravity | Hoàn thành (`72/72` PASS + clean Git clone) | Phân loại `15 ACCEPT`, `4 PARTIALLY ACCEPT`, `1 DEFER`; sửa trong `V5.0-RC3/`, khôi phục BOM menu, thêm `test_rc3_round2_fixes.py`, `.gitattributes`/`.gitignore`, `LICENSE.txt` Mindrally, schema & `evidence_origin`. |
| **Post-Packaging Review — Round 3** | Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`) | Hoàn thành (`48` lệnh, `exit 0`) | Xác nhận `F-05`/`F-08`/`F-14`/`F-16`/`F-19` và đồng ý partial/defer `F-10`/`F-12`/`F-15`/`F-17`/`F-18`; phát hiện `R3-01..R3-08` + privacy regex note; phán quyết **`CONDITIONAL PASS` cho Controlled Use only** (chi tiết [CODEX_FINAL_REVIEW.md](CODEX_FINAL_REVIEW.md)). |
| **Post-Remediation Review — Round 4** | Codex CLI (`gpt-6-sol`, `high`, `read-only`) | Hoàn thành (`exit 0`) | Sau khi Antigravity vá `R3-01..R3-04`, `R3-06..R3-08` & privacy regex (`81/81 PASS`): xác nhận `R3-02`, `R3-07`, `R3-08`, privacy regex `VERIFIED_CLOSED`; `R3-01`/`R3-04`/`R3-06` `PARTIAL` (sandbox thiếu `mkdtemp`); tái mở `R3-03` (`P1`) trên 5 ca chuỗi nháy chưa đóng. |
| **Post-R3-03 Fix Review — Round 5** | Codex CLI (`gpt-6-sol`, `high`, `read-only`) | Hoàn thành (`exit 0`) | Xác nhận cả **5/5** ca Round 4 của `R3-03` `VERIFIED_CLOSED`, `339/339` checksum, `338/338` ZIP parity, `7/7` `test_release_integrity.py`, `0` P0/P2/P3 mới; giữ `R3-03` `REOPENED` (`P1`) trên 2 phản ví dụ đối kháng (`ERROR: SECOND_SECRET`, `key='SECOND_SECRET'`) và `No` trên cả 5 mức. Antigravity phản biện ranh giới từ vựng tại [CODEX_FINAL_REVIEW.md](CODEX_FINAL_REVIEW.md). |
| **RC3 Final Security Patch (`R3-03`)** | Antigravity *(theo quyết định Người dùng sau khi tham khảo ChatGPT)* | Hoàn thành (`84/84 PASS`, không chạy Codex vòng 6) | Bổ sung 2 chế độ `--redaction-mode strict` *(mặc định, `[REDACTED_AMBIGUOUS_CONTENT]`)* và `diagnostic` *(opt-in)* đóng toàn bộ phản ví dụ Round 4 & Round 5 mà vẫn giữ loại lỗi/mã thoát (`0` P0/P1 cục bộ). |
| **ChatGPT Independent Review (`RC3-Independent-Review-VI.md`)** | ChatGPT Web *(trên ZIP `e3758319...`, Linux Python 3.12)* | Hoàn thành (`74` PASS / `9` blocked PS / `1` FAIL Markdown) | Phát hiện `CG-01` (JSON strict lộ `EXAMPLE_MARKER`), `CG-02` (đường dẫn username), `CG-03` (`` `[void](...)` ``), `CG-04` (quét workspace dev), `CG-05` (CL cứng), `CG-06` (`docx` `0` primary), `CG-07..CG-11`. Xác nhận `R3-03` `compress-log` qua `24/24`. |
| **Hardening Review — Round 1** | Codex CLI (`gpt-6.3-astra`, `xhigh`, `-s read-only`) | Hoàn thành (`exit 0`, **`REQUEST CHANGES`**) | Kiểm chứng `round1_diff.patch` (`88,257 B`, `20` tệp): **`0 P0 / 6 P1 / 24 P2 / 5 P3 = 35` findings** (`R1-01..R1-06` P1 về symbol metadata, token prefix, Python string prefix, `allow_abbrev`, path metadata, `audit_installed_project`). |
| **Hardening Review — Round 2 (Final)** | Codex CLI (`gpt-6.3-astra`, `xhigh`, `-s read-only`, resume exact session) | Hoàn thành (`exit 0`, **dừng đúng 2 vòng**) | Kiểm chứng `round2_diff.patch` (`131,642 B`, `57/57` hunks khớp): **`15 CLOSED`** (`R1-04`, `R1-06`, `R1-25..27`, `R1-30..34`...), **`16 PARTIALLY_CLOSED`** (gồm residual `R1-01/02/03/05`), **`1 STILL_OPEN`** (`R1-23` thiếu `CHECKSUMS.sha256` ở staging — đóng khi đóng gói), **`3 DEFERRED/DOCUMENTED`** (`R1-11/29/35`). Verdict: `Controlled YES / Default NO / GH Private CONDITIONAL / GH Public HOLD / Full Replacement NO`. |
| **Post-Round-2 Residual Patch** | Antigravity *(KHÔNG chạy Codex vòng 3)* | Hoàn thành cục bộ *(chưa re-audit Codex)* | Vá trực tiếp `R1-01`, `R1-02/05`, `R1-03`, `R1-14` trong `context_opt.py` kèm regression test `test_post_round2_p1_and_line_alignment_residuals` và đóng `R1-23` bằng `CHECKSUMS.sha256` nội bộ. |
| **ChatGPT Verification (`RC3-Hardened-Independent-Review-VI.md`)** | ChatGPT Web *(trên ZIP pre-promotion `3649679f...`, Linux Python 3.12.16)* | Hoàn thành *(bằng chứng lịch sử trên đúng ZIP `3649679f...`)* | `346/346` checksum nội bộ, `33/33` skill, `91` unit test PASS / `9` bỏ qua phụ thuộc PS / `0` lỗi, `92/92` ca CLI bổ sung PASS, `48/48` tổ hợp 4 lỗi P1 residual (`R1-01`: `0/16`, `R1-02`: `0/16`, `R1-03`: `0/12`, `R1-05`: `0/4`), Markdown đóng, LaTeX smoke test biên dịch PDF thành công. Phát hiện `use-skills.ps1` `SKIP` skill cũ thiếu `-Upgrade` và sai số rubric `8.01` → `8.04/10` (đã khắc phục khi promotion). |
| **Promotion Language Policy & Upgrade Smoke** | Antigravity + Codex CLI (`read-only`, `3` prompt) | Hoàn thành *(tĩnh + live đại diện)* | Đã kiểm chứng `3/3` prompt smoke trực tiếp trên **Codex CLI** trong project tạm cài bằng `use-skills.ps1` (`AGENTS.md` + `.agents/skills/`): (1) giải thích `catastrophic forgetting` tiếng Việt 3 câu; (2) IEEE abstract tiếng Anh + ghi chú tiếng Việt 1 câu; (3) yêu cầu `"Reply strictly in English"` trả lời hoàn toàn tiếng Anh. Antigravity: `STATICALLY_VERIFIED_SPEC` (theo đặc tả `AGENTS.md` + `.agents/rules/*.md`), headless live `LIVE_HEADLESS_UNVERIFIED`. |

---

## 3. Quyết định & Điểm dừng

Sau khi Người dùng phê duyệt promotion, `V5.0-RC3-Hardened` (kèm chính sách ngôn ngữ chung **English internal / Vietnamese default responses** và cơ chế `-Upgrade` an toàn) đã được kiểm thử lại và đưa lên làm phiên bản chính của repository (sao lưu độc lập `V4.1` đầy đủ). Chi tiết đánh giá 14 tiêu chí (đã đính chính **`8.04 / 10`**) và các báo cáo lịch sử: **[RC3_FINAL_RELEASE_DECISION.md](RC3_FINAL_RELEASE_DECISION.md)** · **[CHATGPT_FINDINGS_RESOLUTION.md](CHATGPT_FINDINGS_RESOLUTION.md)** · **[RC3_HARDENING_REPORT.md](RC3_HARDENING_REPORT.md)** · **[LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md)**.
