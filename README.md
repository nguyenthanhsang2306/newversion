# Personal AI Skills Library (`V5.0-RC3-Hardened`)

![Version](https://img.shields.io/badge/version-V5.0--RC3--Hardened-blue)
![Skills](https://img.shields.io/badge/skills-33-brightgreen)
![Presets](https://img.shields.io/badge/presets-24%20canonical%20%2B%2014%20aliases%20%2B%2011%20legacy-blue)
![Policy](https://img.shields.io/badge/policy-EN%20internal%20%7C%20VI%20default-orange)
![Platform](https://img.shields.io/badge/platform-Windows%20PS%205.1%20%7C%20Python%203.12-lightgrey)

## 1. Giới thiệu thư viện

**Personal AI Skills Library** là bộ kỹ năng (**Agent Skills**) cá nhân, lưu độc lập và cài theo từng project (`<Project>\.agents\skills\`) — **không** cài global, **không** làm phình ngữ cảnh, hỗ trợ kiểm tra SHA-256, backup, nâng cấp an toàn và rollback giao dịch.

## 2. Phiên bản hiện tại

- **Phiên bản chính:** **`V5.0-RC3-Hardened`** *(đã thay thế `V4.1` từ `2026-12-23`; chưa gắn tag `V5.0 Stable`, không bắt đầu `RC4`).*
- Sao lưu độc lập `V4.1` (`243` tệp, ZIP + Git bundle) được lưu riêng ngoài repository.
- Ghi chú phát hành: **[RELEASE_NOTES.md](RELEASE_NOTES.md)** · **[CHANGELOG.md](CHANGELOG.md)**.

## 3. Mục đích sử dụng

- Nghiên cứu khoa học, AI/ML/DL, **Continual Learning**, tái lập paper, phản biện và kiểm chứng trích dẫn.
- Viết paper LaTeX, báo cáo học thuật/đồ án Word (`.docx`), PDF, slide (`.pptx`), bảng tính (`.xlsx`).
- Học tập từ gốc rễ (`first-principles`), ôn thi, lab Packet Tracer/IELTS và kiểm chứng toán kỹ thuật.
- Phát triển phần mềm, debug, Git hygiene, phần cứng **ESP32/ESP32-S3, STM32, FPGA/SystemVerilog RTL và Edge AI**.
- Tối ưu ngữ cảnh/token có kiểm soát bảo mật và hỗ trợ di chuyển giữa các project.

## 4. Hỗ trợ Antigravity và Codex CLI

Cả **Antigravity** và **Codex CLI** cùng đọc cấu trúc `<Project>\.agents\skills\<ten-skill>\SKILL.md`, nên mặc định `-Agent both` chỉ cần cài một lần cho mỗi project.

- **Antigravity:** đọc `.agents/skills/*/SKILL.md`, `.agents/rules/language-policy.md` và `AGENTS.md`.
- **Codex CLI:** đọc `.agents/skills/*/SKILL.md` và `AGENTS.md`.
- Trình cài đặt **cấm cứng `-Global`** và chỉ ghi `/.agents/`, `/.agents-tx/` vào `.git/info/exclude` cục bộ (không sửa `.gitignore` của project người dùng).

## 5. Chính sách tiếng Anh nội bộ, trả lời tiếng Việt

Nguồn duy nhất tại **[policies/language-policy.md](policies/language-policy.md)** (`725` B, `0` lặp trong `33` skill):

- **Hướng dẫn nội bộ (skills/references/checklists):** concise technical English.
- **Trả lời mặc định cho người dùng:** tiếng Việt tự nhiên, giữ nguyên thuật ngữ tiếng Anh, identifiers, API, commands, công thức và code.
- **Tôn trọng yêu cầu ngôn ngữ trực tiếp & định dạng đầu ra:** paper/abstract/code/tài liệu tiếng Anh viết bằng tiếng Anh khi được yêu cầu hoặc do chuẩn định dạng; không nhân đôi toàn bộ câu trả lời nếu không được yêu cầu.
- Khi cài vào project, `use-skills.ps1` tự cài `.agents/rules/language-policy.md` và `AGENTS.md` (trừ khi thêm `-SkipLanguagePolicy`). **Không bao giờ ghi đè** `AGENTS.md` có sẵn của người dùng.

Chi tiết: **[docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md)**.

## 6. Danh sách 33 skill

| Nhóm | Skills (`33`: `26` first-party + `7` Apache-2.0 third-party) |
|---|---|
| **Nghiên cứu & Học thuật** (`6`) | `scientific-research-methodology`, `sota-radar-researcher`, `paper-dissector-reproducer`, `academic-peer-review`, `citation-verification`, `scientific-visualization` |
| **Viết Paper, Báo cáo & Văn phòng** (`9`) | `latex-paper-workflow`, `academic-report-and-paper-writer`, `humanizer`, `technical-writing` *(3P)*, `internal-comms` *(3P)*, `docx` *(3P)*, `pdf` *(3P)*, `pptx` *(3P)*, `xlsx` *(3P)* |
| **Học tập & Toán** (`4`) | `first-principles-tutor`, `exam-and-lab-strategist`, `math-engineering-verification`, `world-explorer-mental-models` |
| **AI/ML/DL & Dữ liệu** (`3`) | `scientific-dl-experiment-rigor`, `computer-vision-workflow`, `analytics-data-analysis` *(3P)* |
| **Phần mềm & Quản trị thư viện** (`6`) | `software-engineering-workflow`, `plan-first-debugger`, `git-branch-hygiene`, `folder-scaffold-organizer`, `skill-architect`, `token-budget-guard` |
| **Phần cứng & Edge AI** (`5`) | `esp32-firmware`, `stm32-firmware`, `rtl-systemverilog-mentor`, `embedded-bringup`, `sim-to-real-edge-ai` |

*(Ghi chú đếm: `6 + 9 + 4 + 3 + 6 + 5 = 33` skill — `technical-writing`, `internal-comms`, `docx`, `pdf`, `pptx`, `xlsx` và `analytics-data-analysis` là 7 skill Apache-2.0.)* Chi tiết từng skill: **[docs/SKILLS_CATALOG.md](docs/SKILLS_CATALOG.md)**.

## 7. Bảng chọn preset theo nhu cầu (`24` canonical + `14` aliases + `11` legacy V4.1)

| Nhu cầu | Preset (`-Preset`) | Skills cài mặc định (`primary + token-budget-guard`) |
|---|---|---|
| Khởi đầu / tổng quát | `general` (`bootstrap`, `explore`) | `folder-scaffold-organizer`, `plan-first-debugger`, `first-principles-tutor`, `token-budget-guard` |
| Nghiên cứu chung / phản biện / tổng quan | `research` / `research-review` / `literature-review` | Bộ nghiên cứu tương ứng + `token-budget-guard` |
| Continual Learning | `continual-learning` | `scientific-dl-experiment-rigor`, `paper-dissector-reproducer`, `sota-radar-researcher`, `token-budget-guard` |
| Viết paper / tái lập paper | `paper-writing` / `paper-reproduction` | `latex-paper-workflow` + `citation-verification` / `paper-dissector-reproducer` + `scientific-dl-experiment-rigor` (+ `token-budget-guard`) |
| Báo cáo / slide / biểu đồ | `report-writing` (`report`) / `presentation` / `visualization` | `academic-report-and-paper-writer` + `docx` + `pdf` / `pptx` + `scientific-visualization` / `scientific-visualization` (+ `token-budget-guard`) |
| Học tập / ôn thi / toán | `academic-study` (`study`) / `exam-preparation` (`laboratory`) / `mathematics` | `first-principles-tutor` / `exam-and-lab-strategist` / `math-engineering-verification` (+ `token-budget-guard`) |
| ML / CV / dữ liệu | `machine-learning` (`dl`, `kaggle`) / `computer-vision` / `data-analysis` (`analytics`) | Tương ứng theo lĩnh vực (+ `token-budget-guard`) |
| Phần mềm / debug / quản lý skill | `software-engineering` (`coding`) / `debugging` / `agent-skills-management` (`meta`) | Tương ứng theo lĩnh vực (+ `token-budget-guard`) |
| ESP32 / STM32 / FPGA / Edge AI / AI HW | `esp32` / `stm32` / `fpga` / `edge-ai` (`embedded`) / `ai-hardware` (`fpga-ai`) | Firmware/RTL/Edge AI + `embedded-bringup` (tùy preset) + `token-budget-guard` |
| Tương thích Office V4.1 | `office` *(legacy)* | `pdf`, `docx`, `pptx`, `xlsx` |

Danh mục đầy đủ: **[docs/PRESETS_CATALOG.md](docs/PRESETS_CATALOG.md)**.

## 8. Hướng dẫn sử dụng trong 5 phút

1. Clone repo hoặc giải nén gói ZIP vào một thư mục cố định.
2. Mở PowerShell 5.1 tại thư mục gốc; nếu bị chặn script, chỉ mở cho phiên hiện tại:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```
3. Mở **menu tương tác tiếng Việt** (`13` chức năng + `0. Thoát`):
   ```powershell
   .\use-skills.ps1
   ```
4. Hoặc duyệt nhanh bằng CLI:
   ```powershell
   .\use-skills.ps1 -List
   .\use-skills.ps1 -ListPresets
   .\use-skills.ps1 -Info "scientific-dl-experiment-rigor"
   ```

Chi tiết: **[QUICKSTART.md](QUICKSTART.md)** · **[docs/USAGE_GUIDE_VI.md](docs/USAGE_GUIDE_VI.md)**.

## 9. Ví dụ research và paper

```powershell
.\use-skills.ps1 -Preset research -Target "D:\DuAn\ResearchIdea" -Preview
.\use-skills.ps1 -Preset research -Target "D:\DuAn\ResearchIdea"
.\use-skills.ps1 -Preset paper-writing -Target "D:\DuAn\IEEE_Paper" -Preview
.\use-skills.ps1 -Preset literature-review -Target "D:\DuAn\PRISMA_Survey" -Preview
```

## 10. Ví dụ học tập và report

```powershell
.\use-skills.ps1 -Preset academic-study -Target "D:\HocTap\ToanKyThuat" -Preview
.\use-skills.ps1 -Preset exam-preparation -Target "D:\HocTap\PacketTracerLab" -Preview
.\use-skills.ps1 -Preset report-writing -Target "D:\BaoCao\DoAnTotNghiep" -Preview
```

## 11. Ví dụ ESP32, STM32 và FPGA

```powershell
.\use-skills.ps1 -Preset esp32 -Target "D:\Hardware\ESP32S3_Cam" -Preview
.\use-skills.ps1 -Preset stm32 -Target "D:\Hardware\STM32H7_DMA" -Preview
.\use-skills.ps1 -Preset fpga -Target "D:\Hardware\SV_Accelerator" -Preview
```

*(Tất cả 5 skill phần cứng tách bạch 6 mức bằng chứng: `Assumption`, `Datasheet verified`, `Static analysis`, `Compiled`, `Simulated`, `Hardware verified`.)*

## 12. Ví dụ Continual Learning

```powershell
.\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn\CL_Experiment" -Preview
.\use-skills.ps1 -Preset continual-learning -Target "D:\DuAn\CL_Experiment"
.\use-skills.ps1 -Verify -Target "D:\DuAn\CL_Experiment"
```

## 13. Hướng dẫn tối ưu token

- Chỉ cài preset tối thiểu theo từng project (`primary + required_safety_deps`); nạp `-IncludeSupporting` / `-IncludeOptional` khi thực sự cần.
- Với log/file dài, dùng `skills/token-budget-guard/scripts/context_opt.py` (`read-guard`, `symbols`, `compress-log`, `repo-delta`, `handoff-pack`).
- Chế độ mặc định che bí mật `strict` trên **cả** `--format json` và `--format compact`, và `--path-mode relative` ẩn username ở metadata đường dẫn. Chỉ dùng `--raw-source` (phải gõ đầy đủ, đã tắt viết tắt) khi cần đọc mã nguồn cục bộ nguyên văn.
- Không quy đổi phần trăm giảm byte offline thành tiết kiệm token/chi phí LLM thực tế. Xem **[docs/BENCHMARKS_AND_DISCOVERY.md](docs/BENCHMARKS_AND_DISCOVERY.md)** và **[docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md)**.

## 14. Cài đặt, nâng cấp, verify và remove

```powershell
# Cài lẻ skill
.\use-skills.ps1 -Skill "docx,citation-verification" -Target "D:\DuAn\BaoCao" -Preview

# Kiểm tra trạng thái: UP-TO-DATE, OUTDATED, MODIFIED, UNMANAGED, CONFLICT, MISSING, VERIFIED
.\use-skills.ps1 -Verify -Target "D:\DuAn\CL_Experiment"

# Nâng cấp an toàn các skill/policy đã lỗi thời (OUTDATED) — KHÔNG ghi đè skill MODIFIED
.\use-skills.ps1 -Upgrade -Target "D:\DuAn\CL_Experiment" -Preview
.\use-skills.ps1 -Upgrade -Target "D:\DuAn\CL_Experiment"

# Gỡ skill do thư viện quản lý (không xóa skill tự viết của bạn)
.\use-skills.ps1 -Remove "sota-radar-researcher" -Target "D:\DuAn\CL_Experiment" -Preview
```

## 15. Backup, restore và rollback

```powershell
.\use-skills.ps1 -Backup -Target "D:\DuAn\CL_Experiment"
.\use-skills.ps1 -Restore "D:\DuAn\CL_Experiment\.agents-tx\backups\<txId>" -Target "D:\DuAn\CL_Experiment"
.\use-skills.ps1 -Rollback "<txId>" -Target "D:\DuAn\CL_Experiment"
.\use-skills.ps1 -Recover -Target "D:\DuAn\CL_Experiment"
```

## 16. Nguồn gốc third-party và license

- Giữ nguyên byte-for-byte **7/7 skill Apache-2.0** (`docx`, `pdf`, `pptx`, `xlsx`, `internal-comms`, `analytics-data-analysis`, `technical-writing`) kèm `LICENSE.txt` và `manifests/third_party_audit.json`.
- Chi tiết ghi nhận bản quyền & bản vá LibreOffice cục bộ (`patches/`): **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)** · **[LICENSE](LICENSE)** · **[docs/UPSTREAM_AUDIT_SUMMARY.md](docs/UPSTREAM_AUDIT_SUMMARY.md)**.

## 17. Kết quả kiểm thử thực tế

- **Bộ test tự động (`REQUIRE_INTERNAL_CHECKSUMS=1`):** kiểm thử đầy đủ trên Windows 11 / PowerShell 5.1 / Python 3.12 (`test_release_integrity`, `test_language_policy_and_upgrade`, `test_rc3_hardening`, `test_rc3_round2_fixes`, `test_rc3_round3_fixes`, và test `context_opt`/`accept_changes`/`soffice`), gồm cả test NTFS hardlink ngoài AppContainer.
- **Lịch sử kiểm chứng ZIP `V5.0-RC3-Hardened` pre-promotion (`3649679f...`):** ChatGPT xác minh độc lập trên Linux (`346/346` checksum, `91` PASS / `9` PS skipped, `92/92` ca CLI bổ sung, `48/48` tổ hợp 4 lỗi P1 residual, LaTeX PDF smoke test OK).
- **Language policy smoke test:** `3/3` prompt đại diện chạy trực tiếp trên **Codex CLI** đạt kỳ vọng (VI mặc định, EN abstract + VI note, explicit EN override). Antigravity: `STATICALLY_VERIFIED_SPEC` (headless live `LIVE_HEADLESS_UNVERIFIED`).
- **Tập đánh giá khóa tách biệt:** `Locked92`, `Holdout30`, `V5_48`, `RC3_SUPPLEMENTARY_EVALS.json` (`24` ca), `RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca).

## 18. Known limitations

- Redaction trong `context_opt.py` là **best-effort**, không phải DLP tuyệt đối; `--path-mode` chỉ xử lý metadata đường dẫn, không quét prose/traceback; log 100% lỗi có thể phình byte dưới `compact`.
- `pptx/SKILL.md` nặng `28,636` B context (`35,174` B LF cả preset `presentation`).
- Chưa chạy live discovery lại trên toàn bộ `Locked92` (`62/72` lịch sử, `15` `BLOCKED`) / `Holdout30` / `Supplementary24` / `Language36` và chưa có live billing benchmark mới.
- Thiếu toolchain/phần cứng thật trên máy kiểm thử (`pdflatex`/`xelatex`, `soffice`, `idf.py`, `arm-none-eabi-gcc`, board ESP32/STM32/FPGA).
- Chưa kiểm thử trực tiếp trên PowerShell 7+, Linux/WSL hoặc macOS cho luồng `-Upgrade`/installer.
- Cần điền chủ sở hữu bản quyền chính thức trong `LICENSE` trước khi phát hành công khai rộng rãi.

## 19. Lịch sử nâng cấp `V4.1` → `V5.0-RC3-Hardened`

| Tiêu chí | `V4.1` | `V5.0-RC3` gốc | `V5.0-RC3-Hardened` *(Chính thức)* |
|---|---|---|---|
| Skills / Presets | `23` / `11` | `33` / `24` (`+14` alias, `+11` legacy) | `33` / `24` (`+14` alias, `+11` legacy) |
| Ngôn ngữ | Chỉ chú thích nội bộ | Chưa có rule dự án tự động | **`policies/language-policy.md` + `AGENTS.md` + `.agents/rules/`** |
| Trình cài đặt | Cơ bản | Giao dịch + SHA-256 + menu VI + khóa `-Global` | **Thêm `-Upgrade` + 7 trạng thái rõ + menu mục `13`** |
| Bảo mật `context_opt.py` | Chưa có | Lộ plaintext ở JSON strict (`CG-01`) | **Mặc định strict JSON & compact, `--raw-source`, `--path-mode`** |
| `CHECKSUMS.sha256` nội bộ | Không | Không | **Có (tự kiểm chứng sau giải nén/clone)** |
| Backup & rollback V4.1 | — | — | **Lưu độc lập ngoài repo (ZIP + Git bundle)** |

## 20. Tổng hợp đánh giá độc lập

- **ChatGPT (`RC3-Independent-Review-VI.md` & `RC3-Hardened-Independent-Review-VI.md`):** đối chiếu `CG-01..CG-11` (`8 ACCEPT`, `3 PARTIALLY ACCEPT`); xác nhận độc lập ZIP `3649679f...` (`91` Linux PASS, `92/92` CLI, `48/48` P1 residual), chỉ ra lỗ hổng `SKIP` khi nâng cấp và sai số rubric `8.01` → **`8.04/10`** (đã xử lý cả hai).
- **Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`, 2 vòng):** Round 1 (`35` findings), Round 2 (`15 CLOSED`, `16 PARTIALLY_CLOSED`, `1 STILL_OPEN` `R1-23` đã đóng, `3 DEFERRED/DOCUMENTED`). Bản vá residual hậu Round 2 đã qua test cục bộ & đối chứng của ChatGPT (**chưa** chạy vòng Codex thứ 3).
- **Báo cáo chi tiết:** [docs/INDEPENDENT_REVIEWS.md](docs/INDEPENDENT_REVIEWS.md) · [docs/CODEX_FINAL_REVIEW.md](docs/CODEX_FINAL_REVIEW.md) · [docs/CHATGPT_FINDINGS_RESOLUTION.md](docs/CHATGPT_FINDINGS_RESOLUTION.md) · [docs/RC3_HARDENING_REPORT.md](docs/RC3_HARDENING_REPORT.md) · [docs/RC3_SKILL_QUALITY_MATRIX.md](docs/RC3_SKILL_QUALITY_MATRIX.md) · [docs/RC3_FINAL_RELEASE_DECISION.md](docs/RC3_FINAL_RELEASE_DECISION.md) · [SECURITY.md](SECURITY.md) · [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
