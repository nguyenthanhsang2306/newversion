# Ví Dụ Sử Dụng An Toàn (`examples/`)

Các script mẫu dùng đường dẫn tương đối (`$PSScriptRoot`) và **mặc định chạy ở chế độ `-Preview`** (`0` file bị thay đổi). Truyền `-Apply` chỉ khi bạn muốn cài thực tế vào thư mục dự án đã chỉ định.

- `example_research_cl.ps1` — Nghiên cứu Continual Learning / viết paper / phản biện.
- `example_embedded_esp32_stm32.ps1` — ESP32-S3 CAM và STM32 (kèm tùy chọn `-IncludeSupporting` cho `sim-to-real-edge-ai`).
- `example_fpga_rtl.ps1` — FPGA RTL và bộ tăng tốc AI trên FPGA.
- `example_study_report_paper.ps1` — Học tập, ôn thi, viết báo cáo đồ án và slide.
- [Bộ Demo Chạy Thật Local-First (`domain-skill-builder-demos/`)](./domain-skill-builder-demos/README.md) — `4` kịch bản tổng hợp tái lập hoàn toàn offline trong thư mục tạm (`python -B .\examples\domain-skill-builder-demos\run_local_first_demos.py --format compact`).

Ví dụ chạy xem trước:

```powershell
.\examples\example_research_cl.ps1 -Target "D:\DuAn\MyCLProject"
.\examples\example_embedded_esp32_stm32.ps1 -Target "D:\DuAn\MyESP32" -Platform esp32 -IncludeSupporting
```
