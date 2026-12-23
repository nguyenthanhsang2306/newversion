# Presets Index (`presets/`)

Thư mục này cung cấp bản xuất độc lập danh mục **`24` Canonical Presets**, **`14` Controlled Aliases** và **`11` Legacy V4.1 Presets** trích xuất trực tiếp từ [../manifests/skills-manifest.json](../manifests/skills-manifest.json).

- [presets-index.json](presets-index.json) — dữ liệu JSON chuẩn cho công cụ hoặc tích hợp tự động.
- Bảng mô tả đầy đủ bằng tiếng Việt: [../docs/PRESETS_CATALOG.md](../docs/PRESETS_CATALOG.md).
- Quy tắc mặc định: `-Preset <tên>` chỉ cài đặt hai tầng `primary` + `required_safety_deps` (`token-budget-guard`); truyền thêm `-IncludeSupporting` hoặc `-IncludeOptional` khi thực sự cần. Riêng `-Preset office` luôn phân giải sang `pdf, docx, pptx, xlsx`.
