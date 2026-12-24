# Kiến trúc 3 Chế độ Nghiên cứu (`QUICK` / `STANDARD` / `DEEP`)

Bổ sung trục **Research Depth (`QUICK`, `STANDARD`, `DEEP`)** trực giao và độc lập với 10 Operating Modes (`A–J`) trong [SKILL.md](../skills/domain-skill-builder/SKILL.md) và đặc tả chi tiết [references/research-depth.md](../skills/domain-skill-builder/references/research-depth.md).

## 1. Bảng So sánh Ba Chế độ

| Thuộc tính | `QUICK` | `STANDARD` *(Mặc định)* | `DEEP` |
|---|---|---|---|
| **Mục tiêu** | Khởi tạo nhanh, tiết kiệm token cho học nhanh hoặc project nhỏ | Cân bằng chiều sâu, ví dụ thực tế và khả năng cập nhật cho học/làm lâu dài | Nghiên cứu chuyên sâu, phân tích toán/code/ablation phục vụ paper, đồ án, hệ thống phức tạp |
| **Nguồn tham chiếu định hướng** | Khoảng `2–5` nguồn chính thống (ưu tiên local + official docs) | Khoảng `5–12` nguồn | `10–30+` nguồn nếu phạm vi đòi hỏi; ưu tiên chất lượng hơn số lượng |
| **Mức đọc tối thiểu** | Đọc section thiết yếu; nếu mới metadata thì ghi rõ giới hạn | Đọc sâu các chapter/section/API liên quan; đối chiếu chéo claim chính | Đọc toàn văn các core paginated sources (`FULL_REVIEWED`), phụ lục và source code chính thức khi phù hợp |
| **Cổng hoàn thành (`research_planner.py`)** | `QUICK_COMPLETE`: `core_topics`, `>=1` nguồn hợp lệ, không pending/gap/budget-blocked | `STANDARD_COMPLETE`: `>=1` nguồn substantive verified, `>=1` substantive supported claim | `DEEP_COMPLETE`: `research_questions`, `core_source_ids` đầy đủ `FULL_REVIEWED` (với tài liệu phân trang), `>=2` independent eligible core works (khi có `>=2` core source), `supported_substantive_claims >= len(rqs)`, kiểm tra mâu thuẫn & code divergence |
| **Chi phí ngữ cảnh & ngân sách mặc định** | Thấp (`max_sources=5`, `max_pages=40`, `max_context_tokens=12,000`) | Trung bình (`max_sources=12`, `max_pages=150`, `max_context_tokens=35,000`) | Cao (`max_sources=35`, `max_pages=800`, `max_context_tokens=90,000`) |
| **Bỏ qua an toàn?** | **Không** — vẫn giữ nguyên Git privacy, authenticity/provenance, citation check, hardware safety | **Không** | **Không**; nếu không truy cập được toàn văn hợp pháp -> gắn `DEEP_PARTIAL_FULL_TEXT_UNAVAILABLE`, cấm bịa nội dung |

## 2. Cơ chế Chọn Chế độ Tự động & Ranh giới Skill Trung tâm

Triển khai trong [research_planner.py](../skills/domain-skill-builder/scripts/research_planner.py) (`select_depth_and_route()`):

1. **Tôn trọng chỉ định tường minh:** tham số `--explicit-depth` hoặc token trong câu lệnh (`in QUICK mode`, `chế độ DEEP`) được ưu tiên trước.
2. **Finding 05 — Định tuyến Việt/Anh, phủ định & bảo vệ tên chủ đề (`research_planner.py` `select_depth_and_route()`):**
   - Kiểm tra cụm có dấu trước khi gập (`"dùng skill"` = dùng skill sẵn có -> `False` vs `"dựng skill"` / `"dùng skill riêng cho môn"` -> `True`).
   - Che tên chủ đề chứa `Deep`/`Quick` (`Deep Learning`, `deep sleep`, `Quick Sort`) trước khi khớp từ khóa độ sâu.
   - Hỗ trợ chuyển mode (`từ QUICK sang DEEP` -> lấy `DEEP`), chỉ định tường minh (`Tạo skill DEEP cho...`, `chế độ DEEP`, `depth=QUICK`), và phủ định (`không dùng chế độ DEEP`, `without DEEP mode`).
3. **Finding 04 — Đối soát Cache & Nâng cấp Local-First (`research_planner.py`):**
   - Bắt buộc `cache_reuse_ledger` ghi rõ `source_id`, `content_hash` khớp registry & đĩa, và `pages` nằm trong `pages_read` / `[1, total_pages]`; từ chối `cached_pages_delta` trơn không có nguồn kiểm chứng.
   - Khóa `local_foundation`: nguồn `PRIMARY_USER_MATERIAL` ở trạng thái unread/`PARTIAL_REVIEWED` không thể được bù đắp bằng số lượng nguồn ngoài; `upgrade-depth` giữ nguyên authority và vô hiệu hóa `stale_external_mappings` khi tài liệu local thay đổi.
4. **Mặc định an toàn:** khi ý định xây skill/KB rõ ràng nhưng không chỉ định độ sâu → chọn **`STANDARD`**.

Bộ prompt đánh giá gồm 40 ca duy nhất đã khóa SHA-256 tại [domains/evals](../evals/DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json) (`0` trùng lặp với `64` locked prompt và `5` bộ eval lịch sử).

## 3. Quản lý Ngân sách & Nâng cấp Tăng dần (`QUICK → STANDARD → DEEP`)

- **Phân loại giới hạn đo được:** tách rõ `enforced_limits` (`max_sources`, `max_documents`, `max_pages` kiểm tra trước khi trích xuất qua `reserve-budget`), `cooperative_deadline` (`max_runtime_seconds`), `estimated_limits` (`max_context_tokens` theo `chars/4`), và `agent_managed_limits` (`max_tool_calls`, `max_external_queries`).
- **Đối soát, `--required-primary-topics` & bảo toàn checkpoint (`LF-04`, `5.0.0-db4`):**
  - `init-plan --required-primary-topics "<csv>"` (và `upgrade-depth --add-required-primary-topics "<csv>"`) yêu cầu mỗi chủ đề gốc bắt buộc phải có bằng chứng `PRIMARY_USER_MATERIAL` hợp lệ (`QUICK` yêu cầu nguồn gốc hợp lệ; `STANDARD`/`DEEP` yêu cầu cả nguồn gốc hợp lệ lẫn claim gốc hợp lệ, cùng điều kiện toàn văn phân trang ở `DEEP`), báo cáo qua `missing_required_primary_topics` và `required_primary_topic_coverage`.
  - Hỗ trợ quy trình công khai không có tài liệu gốc (`no_primary_materials_disclosed=true`), trong khi vẫn chặn việc dùng nguồn ngoài/claim lạc đề để qua cổng hoàn thành (`LF-05`).
  - Bảo toàn `scope_digest` của checkpoint cũ (`5.0.0-db2`/`5.0.0-db3`) mà không tự bịa ánh xạ chủ đề.
  - `validate_depth_completion()` đối soát `accounted_pages = pages_extracted + verified_cached_pages >= reviewed_pages_sum` (từ `cache_reuse_ledger`), từ chối `Finding 01` thiếu `total_pages` trên PDF lõi và `Finding 03` claim trùng/thiếu `research_question_ids`, giữ nguyên `invalidated_sources`/`stale_external_mappings` cho đến khi được xác minh lại, bảo toàn `user_override_limits` khi nâng depth, hỗ trợ `--expected-generation` (CAS) và `ABORT` nguyên tử khi registry/claims hỏng (`UPGRADE_BLOCKED`).

## 4. Kết quả Thực nghiệm So sánh Trên Cùng Một Chủ đề (`Demo 4: PEFT Continual Learning`)

Thực hiện trên repo Git sạch, đi từ `QUICK` → `upgrade-depth STANDARD` (giao dịch `apply-update`) → `upgrade-depth DEEP` (giao dịch `apply-update`), có `reserve-budget` trước từng bước và chèn chỉnh sửa thủ công `user_notes.md`:

| Chỉ số đo được | `QUICK` | `STANDARD (Upgraded)` | `DEEP (Upgraded)` |
|---|---:|---:|---:|
| **Depth Completion Status** | `QUICK_COMPLETE` | `STANDARD_COMPLETE` | `DEEP_COMPLETE` |
| **Số nguồn trong Registry** | `3` | `6` | `12` |
| **Nguồn tái sử dụng gia tăng** | `0` | `3/3` (`SRC-01..03`) | `6/6` (`SRC-01..06`) |
| **Claims đã xác thực (`claims.json`)** | `1` | `3` | `4` |
| **Substantive KB (bytes)** | `333` B | `1,044` B | `2,122` B |
| **`index.md` (bytes)** | `802` B | `951` B | `1,170` B |
| **Metadata + Claims (bytes)** | `4,576` B | `10,223` B | `18,905` B |
| **Est. KB Context Tokens (`chars/4`)** | `83.2` | `261.0` | `529.5` |
| **Thời gian chạy stage script (s)** | `13.22` s | `22.97` s | `20.75` s |
| **Retrieval Answerable (2 backends)** | `4/4` | `6/6` | `8/8` |
| **Bảo toàn `user_notes.md` qua `apply-update`** | *(khởi tạo sau Q)* | `PRESERVED` (`tx 1`) | `PRESERVED` (`tx 2`) |
