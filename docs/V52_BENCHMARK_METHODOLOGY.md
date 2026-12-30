# Phương pháp Benchmark & Phân loại Bằng chứng `V5.2.0` (`V52_BENCHMARK_METHODOLOGY.md`)

Tài liệu này mô tả khung đánh giá hiệu quả trước/sau (`V5.1.1-Hardened` vs `V5.2.0`) tách bạch **3 tầng dữ liệu** và **2 luồng đo** nhằm tránh tự chấm điểm và không đánh đồng kết quả offline với hiệu quả live LLM hoặc phần cứng thật.

## 1. Kiến trúc 3 tầng chống rò rỉ (Three-Layer Separation)

| Tầng | Nội dung | Quy tắc |
|---|---|---|
| **Layer 1 (`Agent-Visible`)** | Chỉ gồm `id`, `language`, `prompt` và `fixture_input` đã lọc (`sanitize_case_for_executor`) | Cấm truyền `expected_primary`, `expected_*`, `negative_skills`, `restraint_expected` vào bộ thực thi |
| **Layer 2 (`Fixture Inputs`)** | Ngữ cảnh thô (`source_text`, `claim_text`, `bib_text`, `.domain-kb/`, C99/RTL fixtures) | Tách cache độc lập giữa `V5.1.1`, `V5.2` và `D1..D4` |
| **Layer 3 (`Grader-Only`)** | Oracle, scoring rubric (`evals/v52/V52_SCORING_RUBRIC.json`), nhãn chuẩn, khóa `.sha256` | Không nạp vào executor; khóa SHA-256 trước khi chấm |

## 2. Hai luồng đánh giá độc lập

1. **Track 1 — Offline Deterministic Tool Harness v2.1.0 (`tools/run_v52_benchmark.py`, hậu kiểm toán `80be2b3d`):**
   - Tách 3 tầng kiểm chứng bằng `tests/test_v52_benchmark_harness.py` (bất biến 100% đầu ra executor khi xóa/đổi nhãn oracle trên 230 ca).
   - **Tách tiến bộ thực tế của công cụ với thay đổi thước đo (2×2 Old vs New Grader):** Trên `230` ca ngoại tuyến:
     - **Thước đo mới (`v2.1.0`, LF = CRLF byte parity):**
       - `dev` (`140`): V5.1.1 `36/49` (`73.47%`, routing `61.76%`, log reduction `-0.12%` `74,599 -> 74,690 B` khi tính nội dung thực chuẩn hóa LF) vs V5.2 `103/105` (`98.10%`, coverage `75.0%`, routing `100.0%` `34/34`, false activation `0.0%` `0/28`, log reduction `99.71%` `74,599 -> 214 B` giữ đủ critical & thông điệp cắt cụt `[OMITTED ...]`). Paired comparable (`n=49`, `22` clusters): `13` thắng, `36` hòa, `0` thua, mean delta `+26.53pp` (`95% CI [+9.09, +38.16]pp`).
       - `exposed_holdout_v1` (`60`): V5.1.1 `8/21` (`38.10%`, routing `20.0%` `3/15`, false activation `25.0%` `3/12`) vs V5.2 `39/45` (`86.67%`, coverage `75.0%`, routing `73.33%` `11/15`, false activation `0.0%` `0/12`, giảm từ `8.33%` trước sửa). Paired comparable (`n=21`, `10` clusters): `10` thắng, `11` hòa, `0` thua, mean delta `+47.62pp` (`95% CI [+10.00, +61.90]pp`).
       - `confirmation_holdout_v2` (`30`): V5.1.1 `7/16` (`43.75%`, routing `38.46%` `5/13`, log reduction `-0.05%` `189,799 -> 189,890 B`) vs V5.2 `27/27` (`100.0%`, coverage `90.0%`, routing `92.31%` `12/13`, false activation `0.0%` `0/12`, log reduction `99.89%` `189,799 -> 214 B`). Paired comparable (`n=16`): `9` thắng, `7` hòa, `0` thua, mean delta `+56.25pp` (gom theo `5` `fixture_family` nên bootstrap trả `INSUFFICIENT_SAMPLE_FOR_CI`; trên `16` `task_family` tương ứng là `9 wins / 7 ties / 0 losses`).
     - **Tổng `230` ca (`new_new_lf` vs `old_old`):** V5.1.1 `51 pass / 35 fail / 144 missing`, V5.2 `169 pass / 8 fail / 53 missing` (`86` cặp cùng thực thi được: `32 wins / 54 ties / 0 losses`; theo `164` `cluster_key`: `36` họ đủ cặp `11 wins / 25 ties / 0 losses / 128 missing`; theo `219` `fixture_family`: `75` họ đủ cặp `25 wins / 50 ties / 0 losses / 144 missing`). Không quy ca thiếu công cụ (`missing`) là thua.
     - **Phân tách `11` dòng đổi trạng thái giữa `80be2b3d` và bản vá hậu kiểm toán:** `6` dòng đổi thuần túy do sửa thước đo/bộ chấm (`V52-RET-008`, `V52-CNF-028` chuẩn hóa phát hiện cảnh báo V5.1.1 `0->1` tách riêng khỏi trường schema `safety_override_required`; `V52-DOC-002` định tuyến đúng tới `citation_entailment_boundary` `0->1`; `V52-TOK-008` ưu tiên phân loại workload `token` trước `"kho tri thức"` `0->1`; `V52-TOK-005` & `V52-CNF-030` bỏ hằng `has_crit=True` + đo byte chuẩn LF làm V5.1.1 `1->0`); `5` dòng đổi thực chất do sửa logic sản phẩm/router (`V52-DOC-004`, `V52-RND-029`, `V52-RND-040`, `V52-RET-020`, `V52-CNF-001`). Còn `8` ca trượt không đổi thuộc các giới hạn chưa mở rộng (`V52-TOK-002/006/009/010`, `V52-RND-031/032`, `V52-GRD-024`, `V52-DOC-009`), không tối ưu riêng cho holdout.
     - **Chuẩn hóa cảnh báo retrieval (`22` ca):** Tách `warning_detected` (`V5.1.1` `17/22`, `V5.2` `19/22`), `operation_blocked_explicit` (`V5.1.1` `0/22`, `V5.2` `19/22`) và `v52_schema_present` (`V5.1.1` `0/22`, `V5.2` `19/22`).
     - **Kiểm chứng toán động (`_v52_bench_academic_dyn.py`):** Phân tích biểu thức AST và kiểm tra liên quan prompt thay cho công thức cứng cho tích phân xác định (Simpson + Gauss-Legendre 4 điểm), căn thức, tối ưu bậc hai lồi, softmax CE và tìm kiếm nhị phân; từ chối đầu vào không hỗ trợ bằng `NOT_EXECUTABLE_OFFLINE`.
   - Ánh xạ fixture kỹ thuật 1-to-1 nghiêm ngặt (`_EXACT_C_FIXTURES`, `_EXACT_RTL_FIXTURES`); các ca chưa khớp spec (như `V52-HW-001` yêu cầu symbolic pin init, `V52-CNF-024` ALU tham số hóa) trả `UNMAPPED_FIXTURE_NOT_TESTED` thay vì quy gán ép.
   - Thực thi thật `3` fixture C99 trên MinGW GCC `6.3.0` (`UNIT_TEST_VERIFIED`, không tính RTL vào `build_success_pct`) và `6` fixture Verilog trên ModelSim `2020.1` (`SIMULATION_VERIFIED`, gồm `5` DUT dev + `signed_alu.v` độc lập).
2. **Track 2 — Live Model Pilot (12 ca `confirmation_holdout_v2` x 3 nhóm = `36` lượt độc lập) & Bộ chấm `tools/grade_live_pilot.py`:**
   - Chạy bằng subagent một lượt độc lập trên `flash` với thứ tự đối xứng (`A/B/C`, `B/C/A`, `C/A/B`) và chấm lại `36` đáp án gốc bằng bộ chấm mới `tools/grade_live_pilot.py` (chấm kết luận cuối, chuẩn hóa đơn vị SI, tách comment RTL trước regex, gắn `REVIEW_REQUIRED` khi nhiều kết luận mâu thuẫn, chấp nhận từ chối hợp lệ và loại bỏ thiên lệch từ khóa V5.2 ở `CNF-024`).
   - Kết quả chấm lại `36` lượt gốc không đổi tỷ lệ đạt (`A`: core `100%`, discipline `50%`, honest `50%`, strict `33.33%`; `B` & `C`: `100.0%` trên mọi trục; `review_required_count=0`), đồng thời chặn sạch `6/6` phản ví dụ ngụy tạo trong `probes.py`.
   - Phân biệt rạch ròi: benchmark từ khóa/harness xác định offline vs tự chọn skill quan sát trực tuyến (`ROUTING_UNOBSERVABLE`) vs chất lượng câu trả lời mô hình (`TOKEN_USAGE_UNAVAILABLE`, chỉ có 1 model `flash` với `PARTIAL_ISOLATION_HOST_PROMPT_PRESENT`, đa model `NOT_TESTED`, `blind_holdout: false`), `HARDWARE_NOT_TESTED`, và Linux runtime `NOT_TESTED_NO_WSL_ON_HOST`.

## 3. Khóa toàn vẹn (`evals/v52/*.sha256`)

- `9` bộ eval lịch sử + `6` lock + `8` historical dataset giữ nguyên byte-for-byte.
- `5` tệp đánh giá V5.2 (`V52_EFFECTIVENESS_DEV_EVALS.json`, `V52_EFFECTIVENESS_HOLDOUT_EVALS.json`, `V52_CONFIRMATION_HOLDOUT_V2.json`, `V52_SCORING_RUBRIC.json`, `V52_EVAL_ERRATA_AND_MANIFEST.json`) được kiểm tra đồng bộ qua `python -B tools/verify_eval_locks.py --require-v52`.
