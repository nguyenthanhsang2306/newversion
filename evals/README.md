# Evaluation Prompt Sets (`evals/`)

Thư mục này chứa bộ prompt đánh giá chuẩn hóa để tái lập hoặc mở rộng kiểm thử natural discovery của thư viện (tất cả đều là prompt tổng hợp/học thuật, không chứa dữ liệu cá nhân hay bí mật thật):

- `eval_91_prompts_unified.json` — bộ **92** prompt chuẩn hóa (đặt tên tệp giữ nguyên để tương thích lịch sử) gồm các nhóm baseline, V5 mở rộng, 8 cặp dễ nhầm (`CP-01..08`), negative controls và policy restraint. *(KHÔNG thay đổi SHA-256.)*
- `rc3_holdout_prompts.json` — bộ **30** prompt holdout độc lập (24 positive + 6 negative, khóa SHA-256 trước khi chỉnh sửa RC3). *(KHÔNG thay đổi SHA-256.)*
- `V5_48_prompts.jsonl` — tập nguồn mở rộng 48+ câu hỏi chuyên biệt V5. *(KHÔNG thay đổi SHA-256.)*
- `RC3_SUPPLEMENTARY_EVALS.json` — bộ **24** prompt bổ sung độc lập (khóa tại `RC3_SUPPLEMENTARY_EVALS.sha256`), gồm: `docx_primary` (`4` ca chuyên biệt; tổng cộng `5` ca có `docx` làm primary tính cả ca liên ngành `SUP-05`), `academic_office_visualization` (`3` ca), `citation_verification` (`2` ca), `continual_learning` (`3` ca), `hardware_and_edge_ai` (`4` ca), `cross_domain_research` (`2` ca), `negative_controls` (`3` ca thuần âm), và `privacy_and_restraint` (`3` ca, gồm `1` ca restraint `is_negative=true` -> tổng `4` ca mang cờ âm). **KHÔNG bao giờ gộp vào `Locked92` hoặc `Holdout30`.**
- `RC3_LANGUAGE_POLICY_EVALS.json` — bộ **36** prompt kiểm thử chính sách ngôn ngữ độc lập (`LANG-01..LANG-36`, khóa tại `RC3_LANGUAGE_POLICY_EVALS.sha256`), bao phủ đủ 17 nhóm (tiếng Việt tự nhiên/viết tắt/không dấu, tiếng Anh, trộn Anh-Việt, code, thuật ngữ, academic writing, research, CL, ESP32, STM32, FPGA, explicit EN/VI override, English paper + Vietnamese note, negative activation), `0` trùng lặp với 4 bộ eval trên.

Kết quả đo đạc đầy đủ và giới hạn (bao gồm **15 prompt `V5-39..V5-53` đang `BLOCKED: QUOTA_EXHAUSTED`** và giải thích vì sao `Locked92` chưa đạt KPI 95%): xem [../docs/BENCHMARKS_AND_DISCOVERY.md](../docs/BENCHMARKS_AND_DISCOVERY.md).

*Lưu ý quyền riêng tư:* Trong prompt mô phỏng kiểm thử bảo mật `V5-38`, chuỗi `C:\Users\...\.codex\skills` là đường dẫn giữ chỗ minh họa (`...`), không phải tên người dùng thật.
