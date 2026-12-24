# Kiến trúc Personal AI Skills Library (`V5.0-RC3`)

## 1. Mô hình tách 3 tệp trạng thái

| Tệp | Vai trò | Vị trí |
|---|---|---|
| `skills-manifest.json` | Danh mục `34` skill, `25` canonical presets, `14` aliases, `11` legacy presets, `verification_evidence` và SHA-256 cây | `manifests/skills-manifest.json` |
| `upstream-lock.json` | Khóa commit SHA, URL và license của `25` repository bên ngoài đã audit | `manifests/upstream-lock.json` |
| `installed-skills.json` | Sổ theo dõi quyền sở hữu & hash các skill do thư viện cài trong từng project | `<Project>/.agents/installed-skills.json` |

## 2. Cấu trúc phân tầng 4 mức (Tiered Loading)

- **`primary`:** Skill lõi giải quyết trực tiếp loại dự án (mặc định được cài).
- **`required_safety_deps`:** Phụ thuộc an toàn bắt buộc (`token-budget-guard`, mặc định được cài).
- **`supporting`:** Skill bổ trợ liên ngành (chỉ cài khi truyền `-IncludeSupporting`).
- **`optional`:** Skill mở rộng ít dùng hơn (chỉ cài khi truyền `-IncludeOptional`).

Nhờ tách tầng, mỗi project thường chỉ nạp **`2–4` skill** thay vì nạp toàn bộ `33` skill vào ngữ cảnh Tier-1.

## 3. Luồng thực thi an toàn của `use-skills.ps1`

```text
use-skills.ps1 (root launcher)
   ├── không tham số / -Menu ──> tools/use-skills-menu.ps1 (menu tiếng Việt; từ chối -Menu kèm cờ CLI khác như -Global/-Preview; cô lập output engine qua Out-Host; chỉ nhận đường dẫn tuyệt đối đầy đủ; hủy ghi ngay nếu -Preview lỗi; bắt buộc -Preview & y/N kể cả Backup)
   └── có tham số CLI ─────────> tools/use-skills.ps1 (engine)
                                    ├── Kiểm tra tên, traversal, ReparsePoint, case collision
                                    ├── Xác minh SHA-256 manifest đã pin (64-hex, cấm PENDING_M3/fallback), release_version/implementation_version nghiêm ngặt, & tương thích agent
                                    ├── Stage ngoài .agents/skills/ trong .agents-tx/<txId>/stage/
                                    ├── Kiểm chứng hash stage -> backup cũ -> move nguyên tử theo từng entry -> committed
                                    └── Ghi /.agents/ & /.agents-tx/ vào .git/info/exclude (tác vụ phụ idempotent hậu commit, ngoài phạm vi -Rollback)
```

*(Lưu ý nguyên tử: giao dịch dùng mutex và journal theo từng entry `Move-Entry`, không phải snapshot filesystem đồng thời cho toàn bộ cây `.agents/`.)*

## 4. Kiến trúc `token-budget-guard` (Adaptive RC3)

- `SKILL.md` (`3,204 B` sau Round 2, giữ nguyên sau Round 3 fix; `2,975 B` lúc benchmark live → `3,073 B` sau `SA-14` → `3,204 B` sau làm rõ `F-02`/`F-12`): bảng định tuyến 5 chế độ (`DIRECT`, `COMPACT`, `COMPRESSED`, `INCREMENTAL`, `RAW`) và cú pháp CLI ngay trong tệp để tránh đọc `references/` hay gọi `--help` thừa.
- `scripts/context_opt.py`: thuần Python stdlib (`read-guard`, `symbols`, `compress-log`, `repo-delta`, `handoff-pack`, `recommend`).
- `references/`: `token-optimization-protocols.md` và `powershell51-context-playbook.md` (chỉ đọc khi cần tra cứu sâu).

## 5. Điểm khác biệt với V4.1

- Mở rộng `23 → 33 → 34` skills (`+10` chuyên môn hóa V5, `+1` `domain-skill-builder` kèm `.domain-kb/` độc lập; xem [DOMAIN_BUILDER_ARCHITECTURE.md](DOMAIN_BUILDER_ARCHITECTURE.md)).
- Nâng cấp `11` preset V4.1 thành `25` canonical presets + `14` controlled aliases + giữ nguyên tương thích ngược `11` legacy presets (riêng `-Preset office` luôn phân giải đủ `pdf, docx, pptx, xlsx`).
- Cả Codex CLI và Antigravity dùng chung đường dẫn discovery `<Project>\.agents\skills\<skill-name>\SKILL.md`.
