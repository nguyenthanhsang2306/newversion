# Phương pháp Benchmark & Phân loại Bằng chứng `V5.2.0` (`V52_BENCHMARK_METHODOLOGY.md`)

Tài liệu này mô tả khung đánh giá hiệu quả trước/sau (`V5.1.1-Hardened` vs `V5.2.0`) tách bạch **3 tầng dữ liệu** và **2 luồng đo** nhằm tránh tự chấm điểm và không đánh đồng kết quả offline với hiệu quả live LLM hoặc phần cứng thật.

## 1. Kiến trúc 3 tầng chống rò rỉ (Three-Layer Separation)

| Tầng | Nội dung | Quy tắc |
|---|---|---|
| **Layer 1 (`Agent-Visible`)** | Chỉ gồm `id`, `language`, `prompt` và `fixture_input` đã lọc (`sanitize_case_for_executor`) | Cấm truyền `expected_primary`, `expected_*`, `negative_skills`, `restraint_expected` vào bộ thực thi |
| **Layer 2 (`Fixture Inputs`)** | Ngữ cảnh thô (`source_text`, `claim_text`, `bib_text`, `.domain-kb/`, C99/RTL fixtures) | Tách cache độc lập giữa `V5.1.1`, `V5.2` và `D1..D4` |
| **Layer 3 (`Grader-Only`)** | Oracle, scoring rubric (`evals/v52/V52_SCORING_RUBRIC.json`), nhãn chuẩn, khóa `.sha256` | Không nạp vào executor; khóa SHA-256 trước khi chấm |

## 2. Hai luồng đánh giá độc lập

1. **Track 1 — Offline Deterministic Tool Harness (`tools/run_v52_benchmark.py`):**
   - So sánh `7` nhóm trên `230` ca (`140` `dev`, `60` `exposed_holdout_v1`, `30` `confirmation_holdout_v2`):
     - `plain_agent` (A), `v511_baseline` (B, subprocess thực thi trên cây `V5.1.1` đã giải nén), `v52_candidate` (C), và 4 ablation `D1_no_v52_router`, `D2_no_query_expansion`, `D3_no_claim_audit`, `D4_no_adaptive_context`.
   - Tính Paired Cluster Bootstrap `95% CI` (`2,000` resamples, `seed=20261228`) giữa `V5.2` và `V5.1.1` riêng cho từng tầng.
   - Thực thi thật `3` fixture C99 trên MinGW GCC `6.3.0` (`UNIT_TEST_VERIFIED`) và `6` fixture Verilog trên ModelSim `2020.1` (`SIMULATION_VERIFIED`).
2. **Track 2 — Live Model Pilot (12 ca `confirmation_holdout_v2` x 3 nhóm = 36 lượt độc lập):**
   - Chạy bằng subagent một lượt độc lập trên `flash` với thứ tự đối xứng (`A/B/C`, `B/C/A`, `C/A/B`) và chấm hoàn toàn bằng bộ kiểm tra Python xác định ngoài (`grade_live_pilot.py`).
   - Ghi nhận rõ ràng mọi giới hạn phương pháp luận: `PARTIAL_ISOLATION_HOST_PROMPT_PRESENT`, `TOKEN_USAGE_UNAVAILABLE`, `ROUTING_UNOBSERVABLE`, `HARDWARE_NOT_TESTED`.

## 3. Khóa toàn vẹn (`evals/v52/*.sha256`)

- `9` bộ eval lịch sử + `6` lock + `8` historical dataset giữ nguyên byte-for-byte.
- `5` tệp đánh giá V5.2 (`V52_EFFECTIVENESS_DEV_EVALS.json`, `V52_EFFECTIVENESS_HOLDOUT_EVALS.json`, `V52_CONFIRMATION_HOLDOUT_V2.json`, `V52_SCORING_RUBRIC.json`, `V52_EVAL_ERRATA_AND_MANIFEST.json`) được kiểm tra đồng bộ qua `python -B tools/verify_eval_locks.py --require-v52`.
