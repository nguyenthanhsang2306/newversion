# Hướng dẫn Sử dụng Thực hành (`USAGE_GUIDE_VI.md`)

Tài liệu chi tiết bổ sung cho [../QUICKSTART.md](../QUICKSTART.md), bao gồm các lệnh `use-skills.ps1` và ví dụ prompt theo 9 nhóm chuyên môn.

## 1. Các lệnh chính của `use-skills.ps1`

```powershell
# Mở menu tương tác tiếng Việt
.\use-skills.ps1

# Duyệt danh mục (chỉ đọc)
.\use-skills.ps1 -List
.\use-skills.ps1 -Search "continual"
.\use-skills.ps1 -Info "scientific-dl-experiment-rigor"
.\use-skills.ps1 -ListPresets

# Luôn xem trước trước khi ghi
.\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn\MyProject" -Agent both -Preview

# Cài mặc định (primary + token-budget-guard)
.\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn\MyProject" -Agent both

# Cài kèm tầng bổ trợ / tùy chọn / tương thích V4.1
.\use-skills.ps1 -Preset esp32 -Target "D:\DuAn\CamBot" -IncludeSupporting
.\use-skills.ps1 -Preset paper-writing -Target "D:\DuAn\Paper" -IncludeSupporting -IncludeOptional
.\use-skills.ps1 -Preset dl -LegacyCompat -Target "D:\DuAn\LegacyDL"

# Kiểm tra toàn vẹn, backup, gỡ, khôi phục & rollback
.\use-skills.ps1 -Verify -Target "D:\DuAn\MyProject"
.\use-skills.ps1 -Backup -Target "D:\DuAn\MyProject"
.\use-skills.ps1 -Remove "sota-radar-researcher" -Target "D:\DuAn\MyProject" -Preview
.\use-skills.ps1 -Restore "D:\DuAn\MyProject\.agents-tx\backups\<txId>" -Target "D:\DuAn\MyProject"
.\use-skills.ps1 -Rollback "<txId>" -Target "D:\DuAn\MyProject"
.\use-skills.ps1 -Recover -Target "D:\DuAn\MyProject"
```

*Ghi chú Git:* Với Git linked worktree thêm `-AllowSharedGitExclude`; với thư mục con sâu dưới repo cha thêm `-AllowParentGitExclude`; muốn bỏ qua hoàn toàn thao tác `.git/info/exclude` thêm `-SkipGitExclude`.

## 2. Ví dụ prompt theo 9 nhóm

1. **Nghiên cứu khoa học (`-Preset research`, `continual-learning`, `literature-review`):**
   - *"Phản biện cơ chế chọn mẫu theo entropy cho Class-IL: tìm giả định ngầm, 1 phản ví dụ, 2 giải thích đối thủ và điều kiện bác bỏ trước khi chạy GPU."*
   - *"Lập tổng quan PRISMA 2020 về Exemplar-Free Class-IL trên ViT/LoRA, tách rõ [Direct-Read] và [Abstract-Only]."*
2. **Viết paper LaTeX & Phản biện (`-Preset paper-writing`, `research-review`):**
   - *"Soạn khung bài báo ICLR `.tex` có Algorithm 1 (Train) tách biệt Algorithm 2 (Inference) và bảng `booktabs`."*
   - *"Đóng vai reviewer kín (giữ cục bộ, không tìm kiếm mạng), lập bảng Claim-Evidence Audit và nháp rebuttal W1/W2."*
   - *"Audit file `refs.bib`: phát hiện khóa trùng, DOI sai năm/tác giả, gắn nhãn `[UNVERIFIED-OFFLINE]` nếu không có mạng."*
3. **Báo cáo kỹ thuật & Văn phòng (`-Preset report-writing`, `presentation`, `office`):**
   - *"Hoàn thiện báo cáo thí nghiệm tiếng Việt từ `rtl/` và log ModelSim, tách rõ `[Simulated]` với `[Untested]`."*
   - *"Tạo 10 slide `.pptx` bảo vệ kèm Speaker Notes và 8 câu hỏi phản biện hội đồng."*
4. **Học tập & Ôn thi (`-Preset academic-study`, `exam-preparation`):**
   - *"Sắp xếp lộ trình học theo đồ thị DAG tiên quyết từ giáo trình PDF, giải thích trực giác vật lý kèm thuật ngữ tiếng Anh."*
   - *"Xuất 20 flashcard Anki chuẩn TSV (`Front\tBack\tTags`) và đề thi thử 60 phút tách riêng lời giải."*
5. **Toán học & Kỹ thuật (`-Preset mathematics`):**
   - *"Kiểm tra điều kiện SPD trước khi phân rã Cholesky và viết script NumPy đối chiếu sai phân hữu hạn."*
6. **AI / ML / DL / CV (`-Preset machine-learning`, `continual-learning`, `computer-vision`):**
   - *"Rà `train.py` trước khi chạy GPU: kiểm tra data leakage, đủ chỉ số AA/F_T/BWT/FWT/Plasticity và ước tính VRAM."*
   - *"Kiểm tra pipeline OpenCV/video tại sao val 99% nhưng test 62% (BGR/RGB, `INTER_NEAREST`, rò rỉ frame)."*
7. **Kỹ thuật phần mềm, Debug & Git (`-Preset software-engineering`, `debugging`):**
   - *"Viết module `ring_buffer.py` theo TDD: viết failing test trước, code tối giản và review rủi ro."*
   - *"Điều tra RCA 4 bước cho deadlock sau 40 phút; dừng tái thiết kế nếu quá 3 lần vá không triệt tiêu lỗi."*
8. **ESP32, STM32 & FPGA (`-Preset esp32`, `stm32`, `fpga`, `edge-ai`, `ai-hardware`):**
   - *"Thiết kế khung ESP-IDF ESP32-S3-CAM (OV2640, OPI PSRAM, I2S, FreeRTOS) — không chạy lệnh flash/eFuse."*
   - *"Cấu hình STM32 UART DMA Circular + IDLE line, bảo toàn `USER CODE BEGIN/END`."*
   - *"Thiết kế FIFO đồng bộ tham số hóa SystemVerilog + self-checking testbench + golden model Python."*
9. **Dữ liệu, Biểu đồ & Token Guard (`-Preset data-analysis`, `visualization`, `agent-skills-management`):**
   - *"EDA file CSV giữ nguyên ngoại lai thật, tóm tắt median/IQR cùng mean/SD."*
   - *"Vẽ biểu đồ vector `.pdf` bảng màu Okabe-Ito kèm dải 95% CI."*
   - *"Kiểm tra `SKILL.md` tùy chỉnh về ngân sách token và độ chồng lấn kích hoạt."*
