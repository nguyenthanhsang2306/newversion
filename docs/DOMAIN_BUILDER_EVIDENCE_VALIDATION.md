# Mô hình Bằng chứng, Kiểm chứng Nguồn & Truy vết Claim (`DOMAIN_BUILDER_EVIDENCE_VALIDATION.md`)

Chi tiết kiến trúc kiểm định bằng chứng trong [../skills/domain-skill-builder/scripts/_evidence.py](../skills/domain-skill-builder/scripts/_evidence.py) và quy định đặc tả [../skills/domain-skill-builder/references/evidence-model.md](../skills/domain-skill-builder/references/evidence-model.md).

## 1. Thang Tiến trình Xử lý Nguồn (10 Giai đoạn Không Đồng nhất)

Hệ thống phân tách chặt chẽ trạng thái trích xuất máy (`machine_extraction_status`), trạng thái đọc ngữ nghĩa (`semantic_review_status`) và nấc tiếp cận (`reading_stage`):

1. `SOURCE_DISCOVERED` · 2. `SOURCE_REACHABLE` · 3. `METADATA_VERIFIED` · 4. `ABSTRACT_READ` · 5. `RELEVANT_SECTIONS_READ` · 6. `FULL_TEXT_READ` · 7. `SUPPLEMENTARY_READ` · 8. `IMPLEMENTATION_INSPECTED` · 9. `CLAIMS_CROSS_VERIFIED` · 10. `EXPERIMENT_REPRODUCED`.

Quy tắc yếu nhất quyết định (**Weakest-Link Principle** trong `derive_effective_depth()`):
- PDF chưa đọc text layer (`NOT_READ`) hoặc thiếu `pages_read` khi `total_pages > 0` → không thể nhận `FULL_REVIEWED`/`PARTIAL_REVIEWED`.
- Tài liệu `machine_extraction_status=UNREVIEWED` hoặc `LEGACY_UNSPECIFIED` trong schema `2.0.0` → tối đa `EXTRACTED_UNREVIEWED`, **không** đủ điều kiện chống lưng cho substantive claim.
- Đọc toàn bộ HTTP 200, tải PDF, hay đếm số trang đều **không** đồng nghĩa `READ_FULL` + `REVIEWED`.

## 2. Mười Chiều Kiểm định Độc lập

Không sử dụng một cờ `valid=True` duy nhất để che lấp thiếu hụt. `evaluate_dimensions_and_readiness()` đánh giá riêng 10 chiều:

| Chiều đánh giá | Giá trị đầu ra chính | Ý nghĩa kiểm soát |
|---|---|---|
| `structural_validity` | `PASS` / `FAIL` | Schema JSON, YAML skill, citation syntax, path/privacy safety |
| `source_accessibility` | `PASS` / `PARTIAL` / `UNAVAILABLE` / `UNKNOWN` | Khả năng tiếp cận toàn văn các nguồn đã ghi |
| `source_authenticity` | `HASH_MATCHED_LOCAL` / `DECLARED_PROVENANCE_ONLY` / `DECLARED_LOCAL_UNHASHED` / `FAIL` / `UNKNOWN` | Trung thực phạm vi offline: phân biệt hash cục bộ thực tế với metadata trực tuyến chưa đối chiếu live server |
| `extraction_depth` | `FULL` / `PARTIAL` / `ABSTRACT_ONLY` / `METADATA_ONLY` / `EXTRACTED_UNREVIEWED` / `OCR_REQUIRED` | Phản ánh mức trích xuất/đọc thấp nhất đang dùng cho substantive sources |
| `evidence_sufficiency` | `PASS` / `PARTIAL` / `INSUFFICIENT` | Có đủ nguồn substantive eligible hay không |
| `claim_grounding` | `MECHANICALLY_VERIFIED` / `PARTIAL_WITH_UNGROUNDED` / `INSUFFICIENT` / `NOT_ASSESSED` | Tỷ lệ claim có locator + hash + source tier hợp lệ |
| `conflict_status` | `NO_CONFLICT_DECLARED` / `CONFLICT_PRESENT` / `NOT_ASSESSED` | Hiện diện mâu thuẫn giữa các nguồn độc lập |
| `freshness` | `DECLARED_PINNED_NO_LIVE_CHECK` / `UNPINNED_VERSIONS` / `MIXED_WITH_OUTDATED` / `OUTDATED` / `UNKNOWN` | Không tuyên bố xác minh freshness trực tuyến khi chạy offline |
| `knowledge_quality` | `PASS_MECHANICAL` / `PARTIAL` / `INSUFFICIENT` / `FAIL` / `NOT_ASSESSED` | Tách rõ kiểm tra cơ học (schema/hash/locator) với semantic entailment |
| `readiness` | `READY` / `READY_WITH_LIMITATIONS` / `NOT_READY` / `NOT_ASSESSED` | Tổng hợp phi bù trừ: mọi lỗ hổng `FAIL`/`INSUFFICIENT`/ungrounded ép xuống `NOT_READY` |

## 3. Ma trận Đủ điều kiện Nguồn (`Evidence Eligibility Matrix`)

| Mức / Trạng thái nguồn | Tier | Được phép dùng cho | Bị cấm sử dụng cho |
|---|---|---|---|
| `METADATA_ONLY` | `METADATA_ONLY` | `BIBLIOGRAPHIC` (tên, tác giả, năm, DOI/URL) | `METHOD_DETAIL`, `FORMULA`, `HYPERPARAMETER`, `BENCHMARK_RESULT`, `ABLATION`, `IMPLEMENTATION_DETAIL`, `HARDWARE_REQUIREMENT` |
| `ABSTRACT_READ` / `ABSTRACT_ONLY` | `ELIGIBLE_ABSTRACT` | `BIBLIOGRAPHIC`, `OVERVIEW` | Công thức chi tiết, hyperparameters, ablation, chi tiết triển khai |
| `READ_PARTIAL` + reviewed | `ELIGIBLE_PARTIAL` | Chỉ phạm vi section/trang thực sự xuất hiện trong `pages_read` / `sections_read` (chặn dùng cho core paginated source ở `DEEP_COMPLETE`) | Khẳng định vượt ngoài section/trang đã đọc |
| `READ_FULL` + reviewed/cross-verified | `ELIGIBLE_FULL` | Đầy đủ các nhóm tri thức phù hợp với `source_type` | Chấp nhận các câu sai với nội dung gốc hoặc tự ý suy diễn |
| `OUTDATED` (có `historical_use_only=true` + `limitations`) | `HISTORICAL_ONLY` | `HISTORICAL_BACKGROUND` | Khẳng định cho phiên bản hiện hành |
| `CONFLICTING` (kèm `conflict_with` + `limitations`) | `DISPUTED_ONLY` | `DISPUTED_CONFLICT` (cần phân tích trong `.domain-kb/conflicts.md`, không gán nhãn `VERIFIED_FACT`) | Mặc định coi kết luận đang tranh chấp là `VERIFIED_FACT` |
| `REJECTED` / `UNAVAILABLE` / `UNVERIFIED` | `INELIGIBLE` | Không được dùng | Bị chặn hoàn toàn khỏi verified citation gate và `independent_work_count` |

## 4. Truy vết Claim & Ranh giới Cơ học vs Ngữ nghĩa

Mỗi nhận định quan trọng trong `.domain-kb/claims.json` mang:
- `claim_type` đóng (`VERIFIED_FACT`, `DOCUMENTED_REQUIREMENT`, `INFERENCE`, `ASSUMPTION`, `HYPOTHESIS`, `DISPUTED_CONFLICT`, `UNVERIFIED`, `PROJECT_POLICY`),
- `support_level` (`DIRECTLY_SUPPORTED`, `PARTIALLY_SUPPORTED`, `DERIVED`, `INFERRED`, `CONTRADICTED`, `UNSUPPORTED`, `UNVERIFIED`),
- `evidence[]` gắn chặt `(source_id, source_content_hash, location, support_level)`.

Các biện pháp chống lách kiểm chứng và mở rộng Local-First (`5.0.0-db3` -> `5.0.0-db4`, khóa bởi `TestCodexRound2RegressionGates`, `TestCodexRound3RemediationGates`, `TestReviewFindings01To05`, `TestLocalFirstPolicy15Scenarios`, `TestDb3ReviewFixesLF01ToLF05`, `TestCodexDb4Round1Remediation`, `TestCodexDb4Round2Remediation` và `TestDb4IndependentReviewFixes`):
1. **Chống tự nâng cấp bản sao, nguồn cache/AI & kiểm tra `user_designated_primary` (`LF-01`):** `group_independent_works()` chỉ đếm nguồn đạt `substantive_eligible`; tài liệu ngoài tải về thư mục cache (`EXTERNAL_DOWNLOADED_LOCAL`) hoặc do AI tạo (`AI_GENERATED_ARTIFACT`) bị chặn tự thăng hạng; `USER_DESIGNATED_PRIMARY_EXTERNAL` chỉ hợp lệ khi có `user_designated_primary=true` trên nguồn không phải AI.
2. **Finding 01 — PDF thiếu `total_pages`:** `is_paginated_source()` nhận diện tài liệu phân trang (PDF / `pages_read` / `pymupdf`) ngay cả khi thiếu `total_pages`, khóa trần `PARTIAL_REVIEWED` (nếu có `pages_read`) hoặc `METADATA_ONLY`, và chặn `DEEP_COMPLETE` (không chặn file non-paginated `.md`/`.py`/`.html`).
3. **Finding 02 — Bộ định vị trang tiếng Việt/Anh & chống lọt p-value:** `_parse_page_locators_from_text()` hỗ trợ `trang`, `tr.`, `p.`, `pp.`, `page:`, dict `"trang"`, khoảng nối tiếng Việt (`đến`, `tới`, `và`), đồng thời phân biệt với p-value thống kê (`p = 0.05`) và từ chối trang ngoài `[1, total_pages]` hoặc chưa đọc.
4. **Finding 03 — Khử trùng lặp claim & phủ RQ:** `distinct_supported_substantive_claim_count` gộp claim bản sao vào `duplicate_claim_ids`; `DEEP` yêu cầu mỗi RQ phải được phủ bằng claim phân biệt (`completion_eligible`) thông qua `research_question_ids`/`rq_claim_map` tường minh (không tự bịa link cho checkpoint cũ).
5. **An toàn phần cứng & kiểm định `[PRIMARY MATERIAL]` từng phát biểu (`LF-03`):** Nguồn mang `conflict_status="SAFETY_OVERRIDE_REQUIRED"` bị chặn làm `VERIFIED_FACT`/`DOCUMENTED_REQUIREMENT`; `validate_generated_skills.py` kiểm định từng câu/mục thực chứng gắn `[PRIMARY MATERIAL]` trên cả `SKILL.md` lẫn `references/*.md` (tách riêng hướng dẫn định dạng, bảng danh sách tag, inline code/fence và template placeholder) và từ chối nếu phát biểu trích nguồn ngoài hoặc thiếu ID `PRIMARY_USER_MATERIAL` hợp lệ.
6. **Phân giải `knowledge_gap_ids` & loại bỏ nguồn ngoài lạc đề khỏi cổng hoàn thành (`LF-05`):** `_evidence.py` đối chiếu `knowledge_gap_ids` với `research-state.json` đang hoạt động và kiểm tra khớp chủ đề (`resolved_gap_links`, `invalid_gap_links`: `UNRESOLVED_GAP_ID`, `OFF_SCOPE_GAP_LINK`, `GAP_TOPIC_MISMATCH`), ghi nhận `OFF_TOPIC_EXTERNAL_DRIFT` và tách `distinct_completion_eligible_substantive_claim_count` để nguồn/claim lạc đề không bao giờ tự làm đạt `QUICK`/`STANDARD`/`DEEP` (trong khi 1 nguồn lạc đề dư thừa không làm fail dự án đã có đủ bằng chứng hợp lệ).
7. **Đối soát tư cách bằng chứng chuẩn hóa & độ phủ chủ đề lồng nhau (`DB4-01..DB4-04`):** `build_knowledge_index.py` kiểm tra điều kiện đủ tư cách trực tiếp từ `source-registry.json` cho từng nguồn trích dẫn trực tiếp trên cả `search` và `fetch` (chặn `RETRACTED`/`UNREVIEWED`/`REJECTED`/`OUTDATED` không hợp lệ khỏi `VERIFIED_ELIGIBLE`, đồng thời giữ quyền xem nguồn lịch sử hợp lệ dưới nhãn `HISTORICAL_ONLY`); `research_planner.py` chỉ khớp danh sách `required_primary_topics` bằng định danh chuẩn hóa hoặc `topic_aliases` tường minh và suy diễn `claim_text` theo một chiều duy nhất.
8. **Trung thực giới hạn tự động hóa:** Mọi bản validate Python báo rõ `mechanical_checks_scope` và `semantic_entailment_note` — **không** tự giả định regex/JSON validator có thể thay thế đánh giá ngữ nghĩa khoa học của người nghiên cứu.
