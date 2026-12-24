# Runnable Local-First Demonstrations (`domain-skill-builder`)

Gói demo độc lập, tái lập được hoàn toàn bằng **dữ liệu giả lập tổng hợp (synthetic fixtures)** — không chứa tài liệu gốc riêng tư hay nội dung có bản quyền.

## Chạy nhanh (an toàn, chỉ ghi trong thư mục tạm)

```powershell
python -B .\examples\domain-skill-builder-demos\run_local_first_demos.py --format compact
python -B .\examples\domain-skill-builder-demos\run_local_first_demos.py --format json
```

## Phân biệt rõ Đầu vào Giả lập vs Kết quả Đo từ Script

- **Simulated Synthetic Inputs (`fixtures/`):**
  - `demo1_digital_logic/` (`QUICK`, Mode B): giáo trình giả lập về `clock skew` (`T_skew = t_launch - t_capture`) và `karnaugh map`.
  - `demo2_esp32s3_camera/` (`STANDARD`, Mode E): ghi chú phần cứng `esp32-s3` (`N16R8`, `octal psram`) cố ý chứa lỗi an toàn (`5V` GPIO & `GPIO35`), kèm trích xuất cache tại `cache/esp32s3_safety_extract.md` (`EXTERNAL_DOWNLOADED_LOCAL` + `SAFETY_OVERRIDE_REQUIRED`).
  - `demo3_peft_cl/` (`QUICK -> STANDARD -> DEEP`, Mode C): ghi chú & mã Python giả lập về `subspace lora` và `forgetting bwt` (tạo thêm PDF giả lập đa trang bằng `pymupdf` trong thư mục tạm nếu có, hoặc fallback Markdown), kèm 15 nguồn ngoài giả lập (gồm 9 gương trùng `canonical_work_id`).
  - `demo4_software_repo/` (`STANDARD` + Mode H): mã nguồn giả lập `src/trainer.py` (`batch_size=16`) và bản cập nhật `v2_update/trainer.py` (`batch_size=24`).
- **Measured Script Results (`run_local_first_demos.py`):**
  - Chạy trực tiếp các script thật trong [../../skills/domain-skill-builder/scripts/](../../skills/domain-skill-builder/scripts/): `git_privacy.py`, `inspect_workspace.py`, `extract_document.py`, `research_planner.py`, `validate_sources.py`, `build_knowledge_index.py` (cả `sqlite-fts5` và `json-fallback`), `detect_knowledge_changes.py`, `validate_generated_skills.py`.
  - Mọi số đo token KB/skill đều dùng ước lượng **`ESTIMATED_CHARS_DIV_4`** (`actual_llm_tokens = NOT_MEASURED`).
