# Quyết định Phát hành `domain-skill-builder` (`DOMAIN_BUILDER_FINAL_DECISION.md`)

**Trạng thái cuối cùng (`5.0.0-db4`, Local-First Provenance & Final Verification Hardening `LF-01..LF-05` + `R1-01..R1-36` + `R2-01..R2-23` + hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15`):** **`CONDITIONAL GO`** *(đã thăng cấp lên nhánh `main` làm bản chính sử dụng cá nhân; **`HOLD`** cho phát hành công khai/production rộng rãi cho tới khi tái kiểm toán Codex CLI Round 3 sau khi nạp lại credit. Đã hoàn tất `137` domain-builder tests, **`243/243 PASS`** trên Windows gồm `242/243` sandbox + `1/1` bài NTFS hardlink ngoài AppContainer, **`24/24 PASS`** trên `3/3` bộ test độc lập (`test_db3_local_first_review.py` `8/8`, `test_db4_local_first_review.py` `6/6`, `test_db4_followup.py` `10/10`), `8/8` `test_release_integrity`, và `4/4` synthetic runnable demos trong `examples/domain-skill-builder-demos/` với `all_ready=true`, `all_vgs_valid=true`, `all_git_clean=true`. Codex CLI `gpt-6.3-astra` `xhigh` `read-only` đã kiểm toán Round 1 (`NO-GO`) & Round 2 (`NO-GO`); toàn bộ bản vá `R2-01..R2-23` và hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` đã được Antigravity tự kiểm chứng nhưng **Codex Round 3 bị chặn sau `6m56s` do hết credit workspace** (không tự mở lại phiên bị chặn); **chưa** chạy LLM live trên `64+40` prompts).*
**Quy mô gói `domain-skill-builder`:** `34` skills giữ nguyên (`33` skill cũ bảo toàn tuyệt đối), `domain-skill-builder`: **`31` tệp, `740,064` B** (`tree_sha256: 65ff96f7723df587822c95f9acbc56d0abc6ec4a3f00f675a796e94e6c353480`), `25` canonical presets, `14` aliases, `11` legacy presets; giữ nguyên toàn bộ `7` bộ eval khóa SHA-256.

---

## 1. Bảng Đánh giá Riêng Từng Năng lực (`NO Single-Score Masking`)

| Năng lực / Môi trường | Phán quyết | Phạm vi đáng tin cậy & Giới hạn thực tế |
|---|---|---|
| **READY FOR LOCAL USE** | **CONDITIONAL GO** | An toàn cho cài cục bộ vào project (`use-skills.ps1` / `npx --copy`), bảo vệ `.git/info/exclude`, retrieval 2 backend, và sinh skill dưới giám sát single-writer |
| **READY FOR COURSE LEARNING** | **CONDITIONAL GO** | Hỗ trợ `QUICK`/`STANDARD`/`DEEP` môn học (Demo 1 `QUICK_COMPLETE` `READY`: K-map, Boolean, FSM, timing worked example); cần giảng viên/sinh viên đối chiếu quy ước dấu cụ thể |
| **READY FOR SOFTWARE PROJECTS** | **CONDITIONAL GO** | Tốt cho onboarding codebase, API contracts, phân tách intent (`D4` `txs=2` bảo toàn `user_notes.md`); chưa thay thế human review cho concurrency nhiều writer |
| **READY FOR HARDWARE PROJECTS** | **CONDITIONAL GO** | Tốt cho tra cứu Datasheet/TRM/errata và phân tách assumption vs datasheet requirement (Demo 2 `STANDARD_COMPLETE`); **NO-GO** làm chứng nhận biên dịch firmware hay phần cứng vật lý |
| **READY FOR SCIENTIFIC RESEARCH** | **CONDITIONAL GO *(Assistant Only)*** | Hỗ trợ tổ chức literature, ma trận formulation/code audit và trích dẫn có locator (Demo 3 `DEEP_COMPLETE`); **NO-GO** nếu dùng thay người nghiên cứu thẩm định semantic entailment hoặc xác nhận SOTA tự động |
| **READY FOR GITHUB PUBLIC RELEASE** | **HOLD *(Broad Public / Production)*** | Bản chính sử dụng cá nhân đã được thăng cấp lên nhánh `main` (`CONDITIONAL GO`) kèm `CHECKSUMS.sha256` & đối soát `65ff96f7...`; phát hành public/production rộng rãi vẫn **`HOLD`** do bản vá hậu Round 2 & hậu kiểm chưa qua tái kiểm toán Codex Round 3 (`BLOCKED`). |

---

## 2. Rủi ro & giới hạn còn mở

1. **Codex CLI Round 3 bị chặn do hết credit workspace (giới hạn quan trọng nhất):** Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`) đã chạy Round 1 (`NO-GO`) & Round 2 (`NO-GO`: `15 FIXED`, `21 PARTIAL`, `23` findings `R2-01..R2-23`). Antigravity đã hoàn tất toàn bộ bản vá `R2-01..R2-23` và hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` (`243/243 PASS`, `24/24` independent review tests, `8/8` `test_release_integrity`, `4/4` synthetic demos), nhưng **Codex Round 3 thất bại sau `6m56s` (`Your workspace is out of credits`)** nên các bản vá sau Round 2 **chưa** có tái kiểm toán độc lập (không bao giờ tuyên bố Round 3 pass).
2. **Phát hành public/production rộng rãi giữ trạng thái `HOLD`:** nhánh `main` phục vụ sử dụng cá nhân (`CONDITIONAL GO`); `npx --yes skills add` trong sandbox offline bị chặn `403` từ `registry.npmjs.org`.
3. **Chưa chạy live LLM evaluation & đo billing token thật:** `64 + 40` evals là `LOCKED_OFFLINE_ONLY`, và token dùng **`ESTIMATED_CHARS_DIV_4`** (`actual_llm_tokens = NOT_MEASURED`).
4. **Phạm vi kiểm tra cơ học vs ngữ nghĩa:** các script kiểm tra schema, hash, locator VI/EN, token boundary, `source_role` và weakest-link rules; semantic entailment vẫn thuộc trách nhiệm agent chủ và người dùng.
5. **Thiếu toolchain biên dịch/OCR bên ngoài & mô hình cooperative single-writer:** host không có `pdflatex`, `soffice`, `idf.py`, `arm-none-eabi-gcc`, hoặc hardware board để test end-to-end phần cứng thật; sổ cái ngân sách hoạt động theo mô hình single-writer hợp tác.

---

## 3. Khuyến nghị Phát hành (`CONDITIONAL GO`)

| Hành động / Phạm vi | Khuyến nghị | Điều kiện bắt buộc |
|---|---|---|
| **Sử dụng cá nhân (`main`) & Cục bộ có giám sát** | **🟡 CONDITIONAL GO** | Đạt `8/8 test_release_integrity`, `243/243` suite tests, `24/24` bộ test độc lập, `4/4` demos; người dùng đọc rõ giới hạn Round 3 `BLOCKED` và dùng dưới giám sát single-writer |
| **Phát hành Public / Production rộng rãi** | **🔴 HOLD *(Chưa đạt GO)*** | Nạp credit và hoàn tất **Codex Round 3** xác nhận đóng `R2-01..R2-23` & `DB4-01..DB4-04`, và chạy live LLM eval khi được cấp phép |
