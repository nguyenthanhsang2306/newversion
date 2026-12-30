# Hướng dẫn nhanh trong 5 phút (`QUICKSTART.md`)

Tài liệu này giúp bạn dùng **Personal AI Skills Library `V5.2.0`** *(34 skills, 25 canonical presets; xem thêm [docs/V52_MIGRATION_GUIDE.md](docs/V52_MIGRATION_GUIDE.md) khi nâng cấp từ `V5.1.1-Hardened`)* mà không cần nhớ nhiều lệnh. Mọi ví dụ đều đã đối chiếu với tham số thực tế của `use-skills.ps1`.

---

## 1. Thư viện này là gì?

Đây là bộ **34 kỹ năng (Agent Skills)** và **25 preset** dùng cho **Codex CLI** và **Antigravity**, được cài **cục bộ vào từng project** (`<Project>\.agents\skills\`). Thư viện dùng **tiếng Anh kỹ thuật cho hướng dẫn nội bộ** và **mặc định trả lời bằng tiếng Việt**: `.agents\rules\language-policy.md` nhận chính sách ngôn ngữ cho Antigravity, `.agents\policies\skill-routing.md` lưu bảng điều tuyến `policies/skill-routing.md` để nạp **theo nhu cầu** (không làm phình ngữ cảnh luôn nạp), còn `AGENTS.md` (cả Codex CLI & Antigravity) giữ kích thước gọn nhẹ (`~1.5 KB`) khi project chưa có `AGENTS.md` riêng. Nếu project đã có `AGENTS.md` do bạn tự quản lý, installer **không bao giờ ghi đè** (vẫn cài `.agents\rules\language-policy.md` và `.agents\policies\skill-routing.md`).

## 2. Cách tải về

- Clone trực tiếp nhánh `main` từ GitHub (`https://github.com/nguyenthanhsang2306/newversion.git`) hoặc tải về một thư mục cố định trên máy (hoặc cài riêng `domain-skill-builder` qua `npx skills add nguyenthanhsang2306/newversion --skill domain-skill-builder --agent antigravity codex --copy`).
- Tự kiểm tra toàn vẹn bằng `CHECKSUMS.sha256` đi kèm **bên trong** thư mục gốc (`$env:REQUIRE_INTERNAL_CHECKSUMS='1'; python -B -m unittest tests/test_release_integrity.py`).
- Không cần quyền Administrator, không cần cài global.

> **Nâng cấp project cũ (`OUTDATED`):** Chạy `.\use-skills.ps1 -Verify -Target "D:\DuAn"` để kiểm tra trạng thái (`UP-TO-DATE`/`OUTDATED`/`MODIFIED`/`UNMANAGED`/`CONFLICT`/`MISSING`/`VERIFIED`), sau đó chạy `.\use-skills.ps1 -Upgrade -Target "D:\DuAn" -Preview` trước khi nâng cấp thật (hoặc chọn mục **`13`** trong menu).

> **Lưu ý khi dùng `context_opt.py` (`token-budget-guard`):** Chế độ mặc định đã áp dụng redaction `strict` cho **cả** `--format json` và `--format compact`, và `--path-mode relative` để ẩn username/thư mục cha. Nếu thực sự cần đọc mã nguồn nguyên văn cục bộ từ `read-guard` hoặc `symbols`, bắt buộc gõ đầy đủ `--raw-source` (đã tắt viết tắt tùy chọn; không ghép được với `--redaction-mode`). Xem chi tiết tại `SECURITY.md`.

## 3. Cách mở PowerShell

1. Mở thư mục vừa giải nén trong File Explorer.
2. Nhấn chuột phải vào khoảng trống → **Open in Terminal** (hoặc gõ `powershell` trên thanh địa chỉ và nhấn `Enter`).
3. Nếu Windows chặn chạy script cục bộ, chỉ mở cho **riêng phiên hiện tại** (không đổi cấu hình hệ thống):
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```
4. **Cách dễ nhất (không cần nhớ lệnh):** chạy không tham số để mở **menu tương tác tiếng Việt**:
   ```powershell
   .\use-skills.ps1
   ```

## 4. Cách xem danh sách skill

```powershell
.\use-skills.ps1 -List
.\use-skills.ps1 -Search "esp32"
```

Hoặc chọn mục **`1`** / **`2`** trong menu tương tác.

## 5. Cách chọn skill

```powershell
# Xem chi tiết (metadata + YAML frontmatter nếu máy có Python & PyYAML)
.\use-skills.ps1 -Info "scientific-dl-experiment-rigor"

# Xem trước cài lẻ 1 hoặc nhiều skill (0 file bị ghi)
.\use-skills.ps1 -Skill "math-engineering-verification,scientific-visualization" -Target "D:\DuAn\SignalLab" -Preview

# Cài thật sau khi kiểm tra kết quả Preview
.\use-skills.ps1 -Skill "math-engineering-verification,scientific-visualization" -Target "D:\DuAn\SignalLab"
```

## 6. Cách chọn preset

```powershell
# Liệt kê 25 canonical presets, 14 aliases và 11 preset V4.1 legacy
.\use-skills.ps1 -ListPresets

# Tự nghiên cứu & sinh bộ skill/KB cục bộ cho môn học hoặc project mới (QUICK / STANDARD mặc định / DEEP)
.\use-skills.ps1 -Preset domain-builder -Target "D:\HocTap\DigitalLogic" -Preview
.\use-skills.ps1 -Skill domain-skill-builder -Target "D:\HocTap\DigitalLogic" -Preview
# Sau khi cài vào project, dùng câu lệnh tự nhiên để chọn chế độ:
# - QUICK:    "Nghiên cứu nhanh môn Digital Logic và tạo skill cơ bản từ slide."
# - STANDARD: "Tìm tài liệu chính thống và tạo skill firmware cho ESP32-S3 Camera."
# - DEEP:     "Nghiên cứu chuyên sâu toàn văn PEFT Continual Learning phục vụ viết paper."

# Mặc định chỉ cài tầng primary + token-budget-guard
.\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn\MyPaper" -Preview

# Thêm supporting hoặc optional khi thực sự cần
.\use-skills.ps1 -Preset esp32 -Target "D:\DuAn\CamBot" -IncludeSupporting -Preview
.\use-skills.ps1 -Preset paper-writing -Target "D:\DuAn\PaperDraft" -IncludeSupporting -IncludeOptional -Preview

# Giữ danh sách V4.1 cũ cho workflow quen thuộc
.\use-skills.ps1 -Preset dl -LegacyCompat -Target "D:\DuAn\LegacyDL" -Preview
```

## 7. Cách sử dụng với Codex CLI

```powershell
.\use-skills.ps1 -Preset software-engineering -Target "D:\DuAn\MyApp" -Agent codex
```

Sau đó mở project `D:\DuAn\MyApp` trong Codex CLI; Codex sẽ quét thư mục `.agents\skills\`.

## 8. Cách sử dụng với Antigravity

```powershell
.\use-skills.ps1 -Preset software-engineering -Target "D:\DuAn\MyApp" -Agent antigravity
```

> **Lưu ý quan trọng:** Cả **Codex CLI** và **Antigravity** dùng **chung** đường dẫn `<Project>\.agents\skills\<skill-name>\SKILL.md`. Do đó mặc định `-Agent both` (mặc định của installer) cài **một lần duy nhất** là dùng được cho cả hai công cụ.

## 9. Cách sử dụng với project có sẵn (An toàn Git)

1. Luôn chạy `-Preview` (hoặc `-WhatIf`) trước để kiểm tra xem có xung đột với thư mục tự viết trong `.agents\skills\` hay không.
2. Installer **không** sửa `.gitignore` chung; nó chỉ tự động thêm `/.agents/`, `/.agents-tx/` và `/.domain-kb/` vào `.git/info/exclude` cục bộ. Ngoài ra `domain-skill-builder` tự kiểm tra trạng thái Git cục bộ qua `git_privacy.py` trước khi ghi `.domain-kb/`.
3. Nếu project là **Git linked worktree**, thêm `-AllowSharedGitExclude`; nếu project nằm sâu trong **thư mục con của repo cha**, thêm `-AllowParentGitExclude`; hoặc bỏ qua bằng `-SkipGitExclude`.
4. Kiểm tra toàn vẹn sau khi cài:
   ```powershell
   .\use-skills.ps1 -Verify -Target "D:\DuAn\MyApp"
   ```

## 10. Cách gỡ bỏ

Installer **chỉ** gỡ những skill do thư viện quản lý (trong `.agents\installed-skills.json`) và tự động tạo backup trước khi gỡ:

```powershell
.\use-skills.ps1 -Remove "sota-radar-researcher" -Target "D:\DuAn\MyApp" -Preview
.\use-skills.ps1 -Remove "sota-radar-researcher" -Target "D:\DuAn\MyApp"
```

## 11. Cách khôi phục (Backup / Restore / Rollback / Recover)

```powershell
# Tạo snapshot backup thủ công (in ra đường dẫn snapshot)
.\use-skills.ps1 -Backup -Target "D:\DuAn\MyApp"

# Khôi phục chính xác từ snapshot đã tạo
.\use-skills.ps1 -Restore "D:\DuAn\MyApp\.agents-tx\backups\<txId>" -Target "D:\DuAn\MyApp"

# Hoàn tác một giao dịch đã commit (xem txId trong .agents-tx\)
.\use-skills.ps1 -Rollback "<txId>" -Target "D:\DuAn\MyApp"

# Khôi phục giao dịch bị gián đoạn giữa chừng (crash / Ctrl+C)
.\use-skills.ps1 -Recover -Target "D:\DuAn\MyApp"
```

## 12. 13 ví dụ thực tế (sao chép dùng ngay — đổi `-Target` sang project của bạn)

Bỏ `-Preview` khi bạn đã hài lòng với danh sách file dự kiến:

1. **Học tập đại học:**
   `.\use-skills.ps1 -Preset academic-study -Target "D:\HocTap\MonHoc" -Preview`
2. **Ôn thi (Anki, đề thử, Cisco, IELTS):**
   `.\use-skills.ps1 -Preset exam-preparation -Target "D:\HocTap\OnThi" -Preview`
3. **Viết báo cáo (Word/PDF EN–VI):**
   `.\use-skills.ps1 -Preset report-writing -Target "D:\BaoCao\DoAn" -Preview`
4. **Viết paper khoa học (LaTeX/BibTeX):**
   `.\use-skills.ps1 -Preset paper-writing -Target "D:\Research\PaperTex" -IncludeSupporting -Preview`
5. **Phản biện paper kín (giữ offline):**
   `.\use-skills.ps1 -Preset research-review -Target "D:\Research\ReviewDraft" -Preview`
6. **Nghiên cứu Continual Learning:**
   `.\use-skills.ps1 -Preset continual-learning -Target "D:\Research\CL_Project" -Preview`
7. **Machine Learning:**
   `.\use-skills.ps1 -Preset machine-learning -Target "D:\ML\Experiments" -Preview`
8. **Computer Vision:**
   `.\use-skills.ps1 -Preset computer-vision -Target "D:\CV\Pipeline" -Preview`
9. **Lập trình Python:**
   `.\use-skills.ps1 -Preset software-engineering -Target "D:\Code\PythonApp" -Preview`
10. **Debug code:**
    `.\use-skills.ps1 -Preset debugging -Target "D:\Code\BugFix" -Preview`
11. **ESP32-S3 CAM:**
    `.\use-skills.ps1 -Preset esp32 -Target "D:\Embedded\ESP32_S3_CAM" -IncludeSupporting -Preview`
12. **STM32:**
    `.\use-skills.ps1 -Preset stm32 -Target "D:\Embedded\STM32_Board" -IncludeSupporting -Preview`
13. **FPGA (thuần RTL hoặc tăng tốc AI):**
    `.\use-skills.ps1 -Preset fpga -Target "D:\FPGA\FIFO_Design" -Preview`
    `.\use-skills.ps1 -Preset ai-hardware -Target "D:\FPGA\CNN_Accel" -Preview`

## 13. Những lỗi thường gặp & cách xử lý

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `running scripts is disabled on this system` | Chính sách ExecutionPolicy mặc định | Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (chỉ có hiệu lực trong cửa sổ PowerShell hiện tại). |
| `SECURITY: -Global is disabled` | Thư viện chặn cứng cài đặt toàn cục | Luôn truyền `-Target "<duong-dan-project>"`. |
| `PyYAML is required` khi chạy `-Info` | Python đang thiếu gói `pyyaml` | Dùng mục **`3`** trong menu (đọc từ manifest không cần Python) hoặc cài `pip install pyyaml` trong venv. |
| `CONFLICT: unmanaged ...` | Có sẵn thư mục skill cùng tên không do thư viện quản lý | Đổi tên hoặc sao lưu thủ công; chỉ dùng `-Force` cho thư mục skill (lưu ý `-Force` **không** ghi đè `AGENTS.md` đã chỉnh sửa). |
| `MIGRATION [RETIRED]: android-adb-device-ops` | Nâng cấp từ project `V5.1` từng cài Android skill đã nghỉ hưu | File Android & ledger cũ được giữ nguyên an toàn; skill active/policy vẫn nâng cấp. Dùng `-Remove android-adb-device-ops` nếu muốn gỡ chủ động. |
| `Skipping shared/linked Git metadata` | Project là Git linked worktree | Thêm `-AllowSharedGitExclude` nếu muốn cập nhật `.git/info/exclude` dùng chung. |
| `ReparsePoint (symlink/junction) refused` | Đường dẫn đích hoặc nguồn chứa symlink/junction | Trỏ `-Target` đến thư mục vật lý thật (không qua junction/symlink). |
| Chữ tiếng Việt lỗi font trong terminal | Terminal cũ không bật UTF-8 | Dùng Windows Terminal hoặc chạy `[Console]::OutputEncoding = [Text.Encoding]::UTF8`. |
