# Chính sách Bảo mật (`SECURITY.md`)

## 1. Mô hình bảo mật mặc định (Fail-Closed & Local-First)

- **Cấm cài đặt toàn cục (`-Global`):** `tools/use-skills.ps1` từ chối cứng bằng `SECURITY: -Global is disabled`. Chỉ hỗ trợ cài đặt vào thư mục project tường minh (`-Target`).
- **Chống traversal & symlink/junction:** Chặn `..`, kiểm tra từng phân đoạn đường dẫn để từ chối mọi `ReparsePoint` (Windows junction / symlink) trước khi đọc hoặc ghi.
- **Giao dịch theo từng entry & khôi phục:** Mọi thao tác ghi đều stage ngoài `.agents/skills/`, đối chiếu SHA-256 trước–sau, lưu journal và backup trong `.agents-tx/`, dùng phép move nguyên tử theo từng entry (không phải snapshot filesystem toàn cục đồng thời) và hỗ trợ `-Recover`, `-Rollback`, `-Restore`.
- **Checksum bắt buộc đã pin:** `tools/use-skills.ps1` từ chối manifest thiếu checksum, `null` hoặc `PENDING_M3` (chỉ chấp nhận SHA-256 hex 64 ký tự). Gói phát hành `V5.1-Hardened` đính kèm `CHECKSUMS.sha256` nội bộ (tự kiểm chứng sau giải nén) cùng `tools/sync_office_common.py` và `tools/verify_release.py` (không ghi đè hoặc xóa file lạ ngoài phạm vi được quản lý).
- **Bảo vệ file người dùng:** `-Remove` từ chối xóa thư mục không nằm trong `.agents/installed-skills.json` ngay cả khi truyền `-Force`. `-Verify` kiểm tra cả phụ thuộc an toàn cấp preset (`required_safety_deps`) và phiên bản `implementation_version`/`release_version`.
- **Cô lập Git cục bộ (tác vụ phụ hậu commit):** Chỉ ghi `/.agents/`, `/.agents-tx/` và `/.domain-kb/` vào `.git/info/exclude` (không sửa `.gitignore`, sửa lỗi ép kiểu `[IO.File]::Replace` trên PowerShell 5.1 bằng `[NullString]::Value`). Kiểm tra đa probe `git check-ignore`, bỏ qua linked worktree và repo cha trừ khi người dùng truyền cờ opt-in tường minh. **Giới hạn phạm vi rollback:** đồng bộ `.git/info/exclude` chạy sau khi giao dịch `.agents-tx` đã commit và nằm ngoài phạm vi hoàn tác tự động của `-Rollback`.

## 2. Bảo vệ dữ liệu & công cụ `context_opt.py` (`V5.0-RC3-Hardened`)

- **Ledger v2 chỉ lưu hash & kiểm soát ghi đè:** `read-guard` và `repo-delta` lưu schema v2 (`0` `snapshot_lines`), xác thực nghiêm ngặt cấu trúc lồng nhau và kiểu dữ liệu (`type(...) is int`, không chấp nhận `bool`/`float`), từ chối đường dẫn rooted/drive-relative/`..`, từ chối ghi đè file JSON lạ/hỏng/legacy, và không nuốt `PermissionError`/`OSError` từ `os.lstat`.
- **Tách định dạng đầu ra khỏi chính sách che dữ liệu (`CG-01`):**
  - Cả `--format json` và `--format compact` (và mặc định API `read_guard`/`inspect_symbols` với `redact=True`) đều áp dụng **best-effort redaction** (`strict` mặc định) trên `read-guard`, `symbols` (gồm `OUTLINE`, `SYMBOL_NOT_FOUND`, `SYMBOL_EXTRACTED`), `compress-log`, `--raw-out`, và `handoff-pack`.
  - Muốn đọc nguồn nguyên văn cục bộ từ `read-guard` hoặc `symbols`, bắt buộc truyền **chính xác** `--raw-source` (đã tắt viết tắt `allow_abbrev=False`, nên `symbols --raw` / `--ra` / `--raw-s` bị từ chối với mã thoát `2`). Cấm ghép `--raw-source` với `--redaction-mode` (cả CLI lẫn API). `compress-log` và `handoff-pack` không hỗ trợ `--raw-source`.
- **Hai chế độ xử lý (`--redaction-mode strict|diagnostic`, không bao giờ tự hạ cấp):**
  - **`strict` *(mặc định)*:** Quét chuỗi nháy (đơn/kép/ba, tiền tố chuỗi Python `r`/`f`/`b`/`rf`, giá trị xuống dòng có dòng trống, chuỗi dài `> 4,096` ký tự) **trước** khi thế token `ghp_`/`sk-`/`AKIA`/v.v. Khi gặp chuỗi chứa secret chưa đóng dấu nháy, che toàn bộ nội dung mơ hồ phía sau bằng `[REDACTED_AMBIGUOUS_CONTENT]` mà vẫn giữ lại loại lỗi an toàn theo allowlist (`ERROR:`, `KeyError:`, `WARNING:`, `[ERR]`, `E (ts) [REDACTED_AMBIGUOUS_CONTENT]:`, `Lỗi:`, traceback boilerplate) và mã thoát (`exit code: 1`, `rc=137`).
  - **`diagnostic` *(opt-in)*:** Chỉ bật khi người dùng chọn tường minh `--redaction-mode diagnostic`; gắn nhãn `redaction_mode=diagnostic` trong header compact/Markdown và JSON `handoff-pack`.
- **Ẩn đường dẫn metadata mặc định (`--path-mode relative|basename|absolute`, mặc định `relative`):**
  - Định dạng **lexical** (không gọi `resolve()` trên đường dẫn UNC/foreign) và che bí mật trong tên file metadata (`file`, `raw_out`, footer, `UNCHANGED_STUB`, legacy warning kể cả khi `--raw-source`, `repo-delta` `root`/`added`/`modified`/`removed`/`skipped_dirs`, `handoff-pack` artifact `path`). Đường dẫn ngoài `cwd` hiển thị `<external>/<name>`.
  - **Giới hạn phạm vi:** `--path-mode` **chỉ** áp dụng cho trường metadata đường dẫn, **KHÔNG** quét các đường dẫn tùy ý nằm trong văn bản prose của log/traceback.
- **Chống ghi đè nguồn / hardlink / symlink (`--raw-out`):** `compress-log --raw-out` từ chối trùng đường dẫn, hardlink (`samefile`), hoặc symlink/reparse point; ghi nguyên tử qua file tạm cùng thư mục + kiểm tra byte + `os.replace`.
- **Bản vá LibreOffice (`patches/`):** `soffice.py` (`docx`, `pptx`, `xlsx`) và `accept_changes.py` (`docx`) dùng profile `TemporaryDirectory` cô lập và kiểm tra hậu điều kiện OOXML sạch (không còn thẻ tracked change) trước `os.replace`.
- **Tuyên bố giới hạn trung thực (KHÔNG phải DLP tuyệt đối):** Cơ chế lọc dựa trên regex/scanner deterministic là **best-effort**, không thể bảo đảm phát hiện 100% bí mật ở mọi định dạng tự do. Các bản vá residual hậu Round 2 (`R1-01/02/03/05`, `R1-14`) chưa được Codex CLI xác nhận lại (xem `docs/archive/CODEX_FINAL_REVIEW.md` §10.3). Không đưa `.env`, API key sống hoặc dữ liệu bệnh nhân chưa ẩn danh vào công cụ hay log gửi cho agent.

## 3. Ranh giới `domain-skill-builder` & cô lập `.domain-kb/`

- **Cách ly quyền sở hữu kép:** `domain-skill-builder` chỉ ghi vào `<PROJECT_ROOT>/.domain-kb/` và `<PROJECT_ROOT>/.agents/skills/<name>/` (khuyến nghị `domain-<topic>-<role>`). Nghiêm cấm ghi/sửa/xóa `.agents/installed-skills.json`, skill do installer trung tâm quản lý, thư mục global `~/.codex`/`~/.gemini`, hay mã nguồn chính của project.
- **Chống traversal, reparse, hardlink, ADS & secret:** Toàn bộ `10` script Python (`_common.py`, `_evidence.py`, `extract_document.py`, `git_privacy.py`, `inspect_workspace.py`, `validate_sources.py`, `build_knowledge_index.py`, `research_planner.py`, `validate_generated_skills.py`, `detect_knowledge_changes.py`) kiểm tra reparse ancestor vật lý trước `realpath`, từ chối `..`, `\\?\`, Alternate Data Streams (`:`), tên thiết bị Windows (`CON`/`PRN`/`AUX`/`NUL`/`COM0-9`/`LPT0-9`), symlink/junction/ReparsePoint, hardlink ở đích ghi, che SID/tên chủ sở hữu Git Windows trong chẩn đoán (`redact_sensitive_text`), và tự bỏ qua `.env*`, `*.pem`, `*.key`, `*secret*`, `*credential*`, `*token*`.
- **Phòng thủ Indirect Prompt Injection:** Nội dung từ PDF, slide, website, README, issue, comment và notebook được coi là dữ liệu không tin cậy; `inspect_workspace.py` và `extract_document.py` gắn cờ cảnh báo, còn `validate_generated_skills.py` chặn đưa chỉ dẫn tiêm nhiễm vào skill đã sinh.
- **Cô lập Git fail-closed (`git_privacy.py` + `use-skills.ps1`) & `npx skills`:** Cả installer PowerShell lẫn module Python standalone (`git_privacy.py`) đều kiểm tra trạng thái Git và tự động thêm `/.domain-kb/`, `/.agents/`, `/.agents-tx/` vào `.git/info/exclude`. Mọi thao tác ghi `.domain-kb/` đều bị chặn cứng nếu phát hiện `TRACKED_PRIVATE_KNOWLEDGE` (`.domain-kb/` đã tracked/staged), `NEGATED_BY_GITIGNORE`, `GIT_ERROR`, hoặc junction/symlink trên nhánh `.git/info/`. Khi cài standalone qua `npx skills add`, dùng `--copy` để tránh symlink chồng lấn với `use-skills.ps1`.
- **Không tự động nguy hiểm:** Không tự chạy flash phần cứng, training GPU, `git push`, hay daemon/cron nền.

## 4. Ranh giới phần cứng, Android ADB & dữ liệu nghiên cứu

- Không tự động chạy lệnh nạp flash ESP32/STM32, ghi eFuse, khóa Option Bytes hay nạp bitstream FPGA (`program_hw_devices`).
- Với `android-adb-device-ops`: bắt buộc ghim serial tường minh (`adb -s <SERIAL>`), áp dụng phân loại `ESSENTIAL`/`PROTECTED`/`OPTIONAL`/`UNKNOWN` (fail-closed với `UNKNOWN`), ghi WAL trước khi sửa, **ngừng khi có xung đột rollback (cấm `--force` mù quáng)**, chỉ chạy Frida/AVD trên thiết bị/APK được ủy quyền và ràng buộc loopback `127.0.0.1`.
- Không gửi bản thảo nghiên cứu kín, dữ liệu nội bộ, `.env` hay credentials lên dịch vụ mạng bên ngoài.

## 5. Báo cáo lỗ hổng

Nếu phát hiện lỗi bảo mật hoặc rò rỉ dữ liệu trong bản release này, mở issue bảo mật riêng tư hoặc liên hệ người duy trì repository **trước khi** công khai chi tiết khai thác.
