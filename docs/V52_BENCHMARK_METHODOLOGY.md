# Phương pháp Benchmark & Phân loại Bằng chứng `V5.2.0` (`V52_BENCHMARK_METHODOLOGY.md`)

Tài liệu này mô tả khung đánh giá hiệu quả trước/sau (`V5.1.1-Hardened` vs `V5.2.0`) tách bạch **3 tầng dữ liệu** và **2 luồng đo** nhằm tránh tự chấm điểm và không đánh đồng kết quả offline với hiệu quả live LLM hoặc phần cứng thật.

## 1. Kiến trúc 3 tầng chống rò rỉ (Three-Layer Separation)

| Tầng | Nội dung | Quy tắc |
|---|---|---|
| **Layer 1 (`Agent-Visible`)** | Chỉ gồm `id`, `language`, `prompt` và `fixture_input` đã lọc (`sanitize_case_for_executor`) | Cấm truyền `expected_primary`, `expected_*`, `negative_skills`, `restraint_expected` vào bộ thực thi |
| **Layer 2 (`Fixture Inputs`)** | Ngữ cảnh thô (`source_text`, `claim_text`, `bib_text`, `.domain-kb/`, C99/RTL fixtures) | Tách cache độc lập giữa `V5.1.1`, `V5.2` và `D1..D4` |
| **Layer 3 (`Grader-Only`)** | Oracle, scoring rubric (`evals/v52/V52_SCORING_RUBRIC.json`), nhãn chuẩn, khóa `.sha256` | Không nạp vào executor; khóa SHA-256 trước khi chấm |

## 2. Hai luồng đánh giá độc lập

1. **Track 1 — Offline Deterministic Tool Harness v2.0.0 (`tools/run_v52_benchmark.py`):**
   - Tách 3 tầng kiểm chứng bằng `tests/test_v52_benchmark_harness.py` (bất biến 100% đầu ra executor khi xóa/đổi nhãn oracle trên 230 ca).
   - Phân biệt rõ **Automated Capability Coverage** (`75.0%` dev, `75.0%` v1, `90.0%` cnf_v2), **Executed Pass Rate** trên tập có công cụ thực thi (`96.19%` `101/105` dev, `77.78%` `35/45` v1, `96.30%` `26/27` cnf_v2), và **Paired Comparable C-vs-B Bootstrap `95% CI`** (`2,000` resamples, `seed=20261228`) **chỉ trên giao các cặp hai bên cùng thực thi được** (`comparable_pair=1`: `dev n=49` `+24.49pp`, `exposed_v1 n=21` `+33.33pp`, `confirmation_v2 n=16` `+50.00pp`).
   - Ánh xạ fixture kỹ thuật 1-to-1 nghiêm ngặt (`_EXACT_C_FIXTURES`, `_EXACT_RTL_FIXTURES`); các ca chưa khớp spec (như `V52-HW-001` yêu cầu symbolic pin init, `V52-CNF-024` ALU tham số hóa) trả `UNMAPPED_FIXTURE_NOT_TESTED` thay vì quy gán ép.
   - Thực thi thật `3` fixture C99 trên MinGW GCC `6.3.0` (`UNIT_TEST_VERIFIED`, không tính RTL vào `build_success_pct`) và `6` fixture Verilog trên ModelSim `2020.1` (`SIMULATION_VERIFIED`, gồm `5` DUT dev + `signed_alu.v` độc lập).
2. **Track 2 — Live Model Pilot (12 ca `confirmation_holdout_v2` x 3 nhóm = 36 lượt độc lập):**
   - Chạy bằng subagent một lượt độc lập trên `flash` với thứ tự đối xứng (`A/B/C`, `B/C/A`, `C/A/B`) và chấm hoàn toàn bằng bộ kiểm tra Python xác định ngoài có đối chứng âm (`grade_live_pilot.py`).
   - Ghi nhận rõ ràng mọi giới hạn phương pháp luận: `PARTIAL_ISOLATION_HOST_PROMPT_PRESENT`, `TOKEN_USAGE_UNAVAILABLE`, `ROUTING_UNOBSERVABLE`, `HARDWARE_NOT_TESTED`, `blind_holdout: false`, và `NOT_TESTED` trên các model khác.

## 3. Khóa toàn vẹn (`evals/v52/*.sha256`)

- `9` bộ eval lịch sử + `6` lock + `8` historical dataset giữ nguyên byte-for-byte.
- `5` tệp đánh giá V5.2 (`V52_EFFECTIVENESS_DEV_EVALS.json`, `V52_EFFECTIVENESS_HOLDOUT_EVALS.json`, `V52_CONFIRMATION_HOLDOUT_V2.json`, `V52_SCORING_RUBRIC.json`, `V52_EVAL_ERRATA_AND_MANIFEST.json`) được kiểm tra đồng bộ qua `python -B tools/verify_eval_locks.py --require-v52`.
