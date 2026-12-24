# Personal AI Skills Library (`V5.0-RC3-Hardened`)

![Version](https://img.shields.io/badge/version-V5.0--RC3--Hardened-blue)
![Skills](https://img.shields.io/badge/skills-34-brightgreen)
![Presets](https://img.shields.io/badge/presets-25%20canonical%20%2B%2014%20aliases%20%2B%2011%20legacy-blue)
![Policy](https://img.shields.io/badge/policy-EN%20internal%20%7C%20VI%20default-orange)
![Platform](https://img.shields.io/badge/platform-Windows%20PS%205.1%20%7C%20Python%203.12-lightgrey)

## 1. Giới thiệu thư viện

**Personal AI Skills Library** là bộ kỹ năng (**Agent Skills**) cá nhân, lưu độc lập và cài theo từng project (`<Project>\.agents\skills\`) — **không** cài global, **không** làm phình ngữ cảnh, hỗ trợ kiểm tra SHA-256, backup, nâng cấp an toàn và rollback giao dịch.

## 2. Phiên bản hiện tại

- **Phiên bản chính:** **`V5.0-RC3-Hardened` + `domain-skill-builder` `5.0.0-db4` Follow-up** *(bản chính sử dụng cá nhân trên nhánh `main` — `CONDITIONAL GO`, thăng cấp ngày `2026-12-24` thay thế bản `V5.0-RC3-Hardened` `33` skill tại commit `8da3636`; giữ nguyên tên phiên bản thư viện `V5.0-RC3-Hardened`, chưa gắn tag `V5.0 Stable`).*
- Bản sao lưu rollback duy nhất của phiên bản `main` liền trước (`8da3636`, `353` tệp) được lưu riêng ngoài repository (`Previous-Main.zip`, đã kiểm chứng toàn vẹn `353/353` và `8/8 test_release_integrity.py`).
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
- Trình cài đặt **cấm cứng `-Global`** và chỉ ghi `/.agents/`, `/.agents-tx/`, `/.domain-kb/` vào `.git/info/exclude` cục bộ (không sửa `.gitignore` của project người dùng). Ngoài ra `domain-skill-builder` kèm sẵn `git_privacy.py` kiểm tra fail-closed ngay cả khi cài standalone qua `npx --copy`.

## 5. Chính sách tiếng Anh nội bộ, trả lời tiếng Việt

Nguồn duy nhất tại **[policies/language-policy.md](policies/language-policy.md)** (`725` B, `0` lặp trong `33` skill):

- **Hướng dẫn nội bộ (skills/references/checklists):** concise technical English.
- **Trả lời mặc định cho người dùng:** tiếng Việt tự nhiên, giữ nguyên thuật ngữ tiếng Anh, identifiers, API, commands, công thức và code.
- **Tôn trọng yêu cầu ngôn ngữ trực tiếp & định dạng đầu ra:** paper/abstract/code/tài liệu tiếng Anh viết bằng tiếng Anh khi được yêu cầu hoặc do chuẩn định dạng; không nhân đôi toàn bộ câu trả lời nếu không được yêu cầu.
- Khi cài vào project, `use-skills.ps1` tự cài `.agents/rules/language-policy.md` và `AGENTS.md` (trừ khi thêm `-SkipLanguagePolicy`). **Không bao giờ ghi đè** `AGENTS.md` có sẵn của người dùng.

Chi tiết: **[docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md)**.

## 6. Danh sách 34 skill

| Nhóm | Skills (`34`: `27` first-party + `7` Apache-2.0 third-party) |
|---|---|
| **Nghiên cứu & Học thuật** (`6`) | `scientific-research-methodology`, `sota-radar-researcher`, `paper-dissector-reproducer`, `academic-peer-review`, `citation-verification`, `scientific-visualization` |
| **Viết Paper, Báo cáo & Văn phòng** (`9`) | `latex-paper-workflow`, `academic-report-and-paper-writer`, `humanizer`, `technical-writing` *(3P)*, `internal-comms` *(3P)*, `docx` *(3P)*, `pdf` *(3P)*, `pptx` *(3P)*, `xlsx` *(3P)* |
| **Học tập & Toán** (`4`) | `first-principles-tutor`, `exam-and-lab-strategist`, `math-engineering-verification`, `world-explorer-mental-models` |
| **AI/ML/DL & Dữ liệu** (`3`) | `scientific-dl-experiment-rigor`, `computer-vision-workflow`, `analytics-data-analysis` *(3P)* |
| **Phần mềm & Quản trị thư viện** (`7`) | `software-engineering-workflow`, `plan-first-debugger`, `git-branch-hygiene`, `folder-scaffold-organizer`, `skill-architect`, `token-budget-guard`, **`domain-skill-builder`** *(mới #34)* |
| **Phần cứng & Edge AI** (`5`) | `esp32-firmware`, `stm32-firmware`, `rtl-systemverilog-mentor`, `embedded-bringup`, `sim-to-real-edge-ai` |

*(Ghi chú đếm: `6 + 9 + 4 + 3 + 7 + 5 = 34` skill — `technical-writing`, `internal-comms`, `docx`, `pdf`, `pptx`, `xlsx` và `analytics-data-analysis` là 7 skill Apache-2.0.)* Chi tiết từng skill: **[docs/SKILLS_CATALOG.md](docs/SKILLS_CATALOG.md)**.

## 7. Bảng chọn preset theo nhu cầu (`25` canonical + `14` aliases + `11` legacy V4.1)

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
| **Tự nghiên cứu & tạo bộ skill theo lĩnh vực** | **`domain-builder`** *(mới #25)* | `domain-skill-builder`, `token-budget-guard` |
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

### Ví dụ `domain-skill-builder` (Skill #34 — tự nghiên cứu & tạo bộ skill chuyên biệt)

```powershell
# Method A: cài lẻ (standalone, 0 dependency bắt buộc)
.\use-skills.ps1 -Skill domain-skill-builder -Target "D:\HocTap\DigitalLogic" -Preview
# Method B: cài preset domain-builder (mặc định 2 skills; thêm -IncludeSupporting / -IncludeOptional khi cần)
.\use-skills.ps1 -Preset domain-builder -Target "D:\DuAn\ESP32S3_Cam" -Preview
# Method C: GitHub direct (cài trực tiếp từ nhánh main trên GitHub; khuyến nghị --copy)
npx skills add nguyenthanhsang2306/newversion --skill domain-skill-builder --agent antigravity codex --copy
```

#### Bảng lựa chọn chế độ nghiên cứu cho `domain-skill-builder` (`QUICK` vs `STANDARD` vs `DEEP`)

| Tiêu chí | `QUICK` | `STANDARD` *(Mặc định)* | `DEEP` |
|---|---|---|---|
| **Khi nào sử dụng** | Học cấp tốc, project nhỏ, xem qua codebase/môn học để lấy kiến thức nền gọn nhẹ | Học tập dài hạn, xây project thực tế, cần sự cân bằng chất lượng, ví dụ thực hành và hướng dẫn debug | Viết paper, đồ án tốt nghiệp, nghiên cứu khoa học, tối ưu hệ thống kỹ thuật/phần cứng đòi hỏi độ chính xác cao |
| **Chi phí ngữ cảnh / ngân sách tương đối** | Thấp (~`2–5` nguồn, `max_pages=40`, `max_context_tokens=12,000` est.) | Trung bình (~`5–12` nguồn, `max_pages=150`, `max_context_tokens=35,000` est.) | Cao (~`10–30+` nguồn, `max_pages=800`, `max_sources=35`, `max_context_tokens=90,000` est.) |
| **Khả năng offline** | Tốt (ưu tiên tài liệu local và official docs có sẵn trên máy) | Tốt với nguồn local đã tải; báo `UNAVAILABLE` cho phần thiếu | Có thể nâng/cập nhật offline trên local corpus; nếu thiếu toàn văn gắn `DEEP_PARTIAL_FULL_TEXT_UNAVAILABLE` (không bịa) |
| **Yêu cầu Internet** | Tùy chọn (chỉ khi tìm tài liệu công khai bổ sung) | Tùy chọn (đối chiếu tài liệu/repo chính thức khi cần) | Cần khi thu thập paper/repo công khai mới; hỗ trợ tái sử dụng corpus đã cache |
| **Mức độ đọc tài liệu** | Đọc section thiết yếu và mục lục (`READ_PARTIAL`/`READ_FULL`) | Đọc sâu các chương/API liên quan; phân tích lỗi phổ biến & ví dụ | Đọc toàn văn các core paginated sources (`FULL_REVIEWED`), phụ lục và đối chiếu source code chính thức |
| **Mức độ kiểm chứng** | Đủ cổng cấu trúc, provenance, citation, hardware safety & Git privacy (`QUICK_COMPLETE`) | Thêm `claims.json` có locator + >=1 substantive verified source (`STANDARD_COMPLETE`) | Bắt buộc >=2 independent eligible core works (khi có >=2 core source), >=1 substantive claim/RQ, kiểm tra mâu thuẫn & code divergence (`DEEP_COMPLETE`) |
| **Giới hạn** | Chưa đối chiếu chéo nhiều công trình hay phân tích ablation sâu | Chưa phủ toàn bộ phụ lục toán hoặc mọi benchmark đối chứng | Tốn thời gian/token hơn; kiểm tra tự động chỉ xác thực cấu trúc & hash/locator, vẫn cần người nghiên cứu duyệt semantic entailment |
| **Ví dụ câu lệnh tiếng Việt** | *"Nghiên cứu nhanh môn thiết kế mạch số và tạo skill cơ bản từ slide trong thư mục này."* | *"Tìm tài liệu và xây dựng bộ trợ lý chuyên môn cho project ESP32-S3 Camera."* | *"Nghiên cứu chuyên sâu toàn văn các phương pháp PEFT Continual Learning để phục vụ viết paper và tìm research gap."* |

Chi tiết kiến trúc, chế độ nghiên cứu, bằng chứng & kết quả benchmark: **[DOMAIN_BUILDER_USAGE.md](docs/DOMAIN_BUILDER_USAGE.md)** · **[DOMAIN_BUILDER_ARCHITECTURE.md](docs/DOMAIN_BUILDER_ARCHITECTURE.md)** · **[DOMAIN_BUILDER_RESEARCH_MODES.md](docs/DOMAIN_BUILDER_RESEARCH_MODES.md)** · **[DOMAIN_BUILDER_EVIDENCE_VALIDATION.md](docs/DOMAIN_BUILDER_EVIDENCE_VALIDATION.md)** · **[DOMAIN_BUILDER_RETRIEVAL_BENCHMARK.md](docs/DOMAIN_BUILDER_RETRIEVAL_BENCHMARK.md)** · **[DOMAIN_BUILDER_CHATGPT_FINDINGS.md](docs/DOMAIN_BUILDER_CHATGPT_FINDINGS.md)** · **[DOMAIN_BUILDER_TEST_REPORT.md](docs/DOMAIN_BUILDER_TEST_REPORT.md)** · **[DOMAIN_BUILDER_CODEX_REVIEW.md](docs/DOMAIN_BUILDER_CODEX_REVIEW.md)** · **[DOMAIN_BUILDER_FINAL_DECISION.md](docs/DOMAIN_BUILDER_FINAL_DECISION.md)**.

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

- **Bộ test tự động (`REQUIRE_INTERNAL_CHECKSUMS=1`):** kiểm thử đầy đủ trên Windows 11 / PowerShell 5.1 / Python 3.12 (`243` test tổng cộng trong suite `tests/test_*.py`, gồm `137` test riêng cho `domain-skill-builder` + `106` test nền/RC2/RC3/integrity; `242/243` PASS trong sandbox + `1/1` PASS bài `test_raw_out_cannot_overwrite_source_or_hardlink` chạy ngoài AppContainer sandbox; `8/8 PASS` `tests/test_release_integrity.py`).
- **Kiểm thử phản biện độc lập & Demo tổng hợp (`5.0.0-db4` Follow-up):** `24/24 PASS` trên `3/3` bộ test độc lập (`test_db3_local_first_review.py` `8/8`, `test_db4_local_first_review.py` `6/6`, `test_db4_followup.py` `10/10`) và `4/4 PASS` runnable synthetic Local-First demos (`examples/domain-skill-builder-demos/run_local_first_demos.py`, dữ liệu `SIMULATED_SYNTHETIC_FIXTURES`).
- **Lịch sử kiểm chứng ZIP `V5.0-RC3-Hardened` pre-promotion (`3649679f...`):** ChatGPT xác minh độc lập trên Linux (`346/346` checksum, `91` PASS / `9` PS skipped, `92/92` ca CLI bổ sung, `48/48` tổ hợp 4 lỗi P1 residual, LaTeX PDF smoke test OK).
- **Language policy smoke test:** `3/3` prompt đại diện chạy trực tiếp trên **Codex CLI** đạt kỳ vọng (VI mặc định, EN abstract + VI note, explicit EN override). Antigravity: `STATICALLY_VERIFIED_SPEC` (headless live `LIVE_HEADLESS_UNVERIFIED`).
- **Tập đánh giá khóa tách biệt:** `Locked92`, `Holdout30`, `V5_48`, `RC3_SUPPLEMENTARY_EVALS.json` (`24` ca), `RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca), `DOMAIN_BUILDER_DISCOVERY_EVALS.json` (`64` ca), và `DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json` (`40` ca).

## 18. Known limitations

- **Codex CLI Round 3 cho `domain-skill-builder` `5.0.0-db4` bị `BLOCKED` do hết credit workspace (KHÔNG đạt pass Round 3):** toàn bộ bản vá hậu Round 2 (`R2-01..R2-23`) và bản vá hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` do Antigravity triển khai và tự kiểm chứng (`243/243` tests, `24/24` independent review tests, `4/4` synthetic demos), chưa qua tái kiểm toán Codex vòng 3; do đó bản chính sử dụng cá nhân ở trạng thái **`CONDITIONAL GO`** và **`HOLD`** cho phát hành công khai/production rộng rãi.
- Redaction trong `context_opt.py` là **best-effort**, không phải DLP tuyệt đối; `--path-mode` chỉ xử lý metadata đường dẫn, không quét prose/traceback; log 100% lỗi có thể phình byte dưới `compact`.
- `pptx/SKILL.md` nặng `28,636` B context (`35,174` B LF cả preset `presentation`).
- Chưa chạy live LLM evaluation/discovery lại trên `Locked92` (`62/72` lịch sử, `15` `BLOCKED`), `Holdout30`, `Supplementary24`, `Language36`, `DOMAIN_BUILDER_DISCOVERY_EVALS` (`64` ca), `DOMAIN_BUILDER_RESEARCH_MODES_EVALS` (`40` ca), và chưa đo token billing thực tế (`actual_llm_tokens = NOT_MEASURED`; dùng ước lượng `ESTIMATED_CHARS_DIV_4`).
- Thiếu toolchain/phần cứng thật trên máy kiểm thử (`pdflatex`/`xelatex`, `soffice`, `idf.py`, `arm-none-eabi-gcc`, board ESP32/STM32/FPGA).
- Chưa kiểm thử trực tiếp trên PowerShell 7+, Linux/WSL hoặc macOS cho luồng `-Upgrade`/installer.
- Cần điền chủ sở hữu bản quyền chính thức trong `LICENSE` trước khi phát hành công khai rộng rãi.

## 19. Lịch sử nâng cấp `V4.1` → `V5.0-RC3-Hardened` (`5.0.0-db4` Follow-up)

| Tiêu chí | `V4.1` | `V5.0-RC3` gốc | `V5.0-RC3-Hardened` + `5.0.0-db4` *(Main hiện tại)* |
|---|---|---|---|
| Skills / Presets | `23` / `11` | `33` / `24` (`+14` alias, `+11` legacy) | `34` / `25` (`+14` alias, `+11` legacy; gồm `domain-skill-builder` `5.0.0-db4` #34 & preset `domain-builder` #25) |
| Ngôn ngữ | Chỉ chú thích nội bộ | Chưa có rule dự án tự động | **`policies/language-policy.md` + `AGENTS.md` + `.agents/rules/`** |
| Trình cài đặt | Cơ bản | Giao dịch + SHA-256 + menu VI + khóa `-Global` | **Thêm `-Upgrade` + 7 trạng thái rõ + menu mục `13`** |
| Bảo mật `context_opt.py` | Chưa có | Lộ plaintext ở JSON strict (`CG-01`) | **Mặc định strict JSON & compact, `--raw-source`, `--path-mode`** |
| `CHECKSUMS.sha256` nội bộ | Không | Không | **Có (tự kiểm chứng sau giải nén/clone)** |
| Backup rollback | — | — | **Lưu 1 bản duy nhất của `main` liền trước (`Previous-Main.zip`, commit `8da3636`) ngoài repo** |

## 20. Tổng hợp đánh giá độc lập

- **ChatGPT (`RC3-Independent-Review-VI.md`, `RC3-Hardened-Independent-Review-VI.md` & `Domain-Skill-Builder-Review-VI.md`):** đối chiếu `CG-01..CG-11` RC3 và xác minh ZIP 34 skills (`d8f0ade2...`), chỉ ra 4 vấn đề `CG-01..CG-04` trên `domain-skill-builder` (đã khắc phục toàn bộ kèm `QUICK`/`STANDARD`/`DEEP` tại [docs/DOMAIN_BUILDER_CHATGPT_FINDINGS.md](docs/DOMAIN_BUILDER_CHATGPT_FINDINGS.md)).
- **Codex CLI (`gpt-6.3-astra`, `xhigh`, `read-only`):** 2 vòng cho `V5.0-RC3-Hardened`, 3 vòng cho `domain-skill-builder` nền, 3 vòng cho Research Intelligence (`R1..R3`), và cho `5.0.0-db4` Local-First Hardening gồm Round 1 (`NO-GO`: `36` findings), Round 2 (`NO-GO`: `15 FIXED`/`21 PARTIAL` + `23` findings `R2-01..R2-23`), và Round 3 **`BLOCKED` sau `6m56s` do hết credit workspace** (không tuyên bố Round 3 pass). Toàn bộ bản vá `R2-01..R2-23` và hậu kiểm `DB4-01..DB4-04`/`R2-12`/`R2-15` đã được kiểm chứng bằng `243/243` tests, `24/24` independent review tests và `4/4` synthetic demos.
- **Báo cáo chi tiết:** [docs/INDEPENDENT_REVIEWS.md](docs/INDEPENDENT_REVIEWS.md) · [docs/CODEX_FINAL_REVIEW.md](docs/CODEX_FINAL_REVIEW.md) · [docs/CHATGPT_FINDINGS_RESOLUTION.md](docs/CHATGPT_FINDINGS_RESOLUTION.md) · [docs/DOMAIN_BUILDER_CHATGPT_FINDINGS.md](docs/DOMAIN_BUILDER_CHATGPT_FINDINGS.md) · [docs/DOMAIN_BUILDER_CODEX_REVIEW.md](docs/DOMAIN_BUILDER_CODEX_REVIEW.md) · [docs/DOMAIN_BUILDER_FINAL_DECISION.md](docs/DOMAIN_BUILDER_FINAL_DECISION.md) · [docs/RC3_HARDENING_REPORT.md](docs/RC3_HARDENING_REPORT.md) · [docs/RC3_SKILL_QUALITY_MATRIX.md](docs/RC3_SKILL_QUALITY_MATRIX.md) · [docs/RC3_FINAL_RELEASE_DECISION.md](docs/RC3_FINAL_RELEASE_DECISION.md) · [SECURITY.md](SECURITY.md) · [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
