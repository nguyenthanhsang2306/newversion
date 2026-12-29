# Hướng dẫn Di trú & Tương thích `V5.1.1-Hardened` -> `V5.2.0` (`V52_MIGRATION_GUIDE.md`)

Tài liệu này hướng dẫn nâng cấp an toàn từ **`V5.1.1-Hardened`** lên **`V5.2.0` (Effectiveness & Verification)** cho các project đang cài skill cục bộ dưới `<Project>\.agents\`.

## 1. Những gì KHÔNG thay đổi (Bảo toàn tương thích 100%)

- **Danh mục đóng băng:** `34` skills (`27` `MIT-Custom` + `7` `Apache-2.0` giữ nguyên byte-for-byte), `25` canonical presets, `14` aliases, `11` legacy presets.
- **Không khôi phục thành phần đã retired:** `android-adb-device-ops`, `-Preset android-ops`, `android`, `adb`, `frida` tiếp tục bị từ chối khi cài mới và được giữ nguyên an toàn (`[RETIRED-PRESERVED]`) nếu tồn tại từ `V5.1` cũ.
- **Bảo toàn tệp người dùng:**
  - `AGENTS.md` do người dùng chỉnh sửa **không bao giờ bị ghi đè** (ngay cả khi truyền `-Force`).
  - Skill bị chỉnh sửa cục bộ (`[MODIFIED]`) được bảo toàn khi không truyền `-Force`.
  - Mọi thư mục skill tự viết (`[UNMANAGED]`) không bị xóa hoặc sửa bởi `-Upgrade` / `-Remove`.
- **Chính sách cài đặt:** Chỉ cài theo từng project (`-Target`); `-Global` tiếp tục bị từ chối cứng.

## 2. Quy trình nâng cấp (`V5.1.1-Hardened` -> `V5.2.0`)

```powershell
# Bước 1: Kiểm tra trạng thái hiện tại trong project (chỉ đọc)
.\use-skills.ps1 -Verify -Target "<DuongDanProject>"

# Bước 2: Xem trước thay đổi nâng cấp (0 byte bị ghi)
.\use-skills.ps1 -Upgrade -Target "<DuongDanProject>" -Preview

# Bước 3: Nâng cấp thực tế (tự tạo snapshot backup trong .agents-tx/)
.\use-skills.ps1 -Upgrade -Target "<DuongDanProject>"

# Bước 4: Xác nhận hậu kiểm
.\use-skills.ps1 -Verify -Target "<DuongDanProject>"

# Bước 5 (BẮT BUỘC nếu project đã có .domain-kb/ từ V5.1.1):
# Rebuild local KB để tạo snapshot checksums `indexed_kb_artifacts` (Markdown + claims.json)
python -B ".agents\skills\domain-skill-builder\scripts\build_knowledge_index.py" --project-root "<DuongDanProject>" build
```

> **Cảnh báo An toàn Di trú KB (`R3-P0-02`):** Các chỉ mục `.domain-kb/` tạo bởi `V5.1.1-Hardened` thiếu snapshot `indexed_kb_artifacts` nên `V5.2.0` sẽ chặn fail-closed (`INDEX_REBUILD_REQUIRED`) ở mọi thao tác search/fetch/cache cho đến khi chạy lại `build_knowledge_index.py build`.

## 3. Rollback về `V5.1.1-Hardened`

Mỗi lần `-Upgrade` thành công đều in mã giao dịch `<txId>` và lưu bản sao trước đó trong `<DuongDanProject>\.agents-tx\`.

```powershell
# Cách 1: Rollback theo Transaction ID do lệnh -Upgrade in ra
.\use-skills.ps1 -Rollback "<txId>" -Target "<DuongDanProject>"

# Cách 2: Khôi phục từ thư mục backup do `-Backup` tạo ra
.\use-skills.ps1 -Restore "<DuongDanBackupDoLenhBackupInRa>" -Target "<DuongDanProject>"
```

> **Lưu ý khi quay về V5.1.1 hoàn toàn:** Nếu muốn đồng bộ lại bản nguồn `V5.1.1-Hardened`, chạy `-Rollback "<txId>"` để khôi phục nguyên trạng `<Project>\.agents\` và `installed-skills.json` như trước lúc nâng cấp.
