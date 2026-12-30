# Personal AI Skills Library (`V5.2.0`)

![Version](https://img.shields.io/badge/version-V5.2.0-blue)
![Skills](https://img.shields.io/badge/skills-34-brightgreen)
![Presets](https://img.shields.io/badge/presets-25%20canonical%20%2B%2014%20aliases%20%2B%2011%20legacy-blue)
![Policy](https://img.shields.io/badge/policy-EN%20internal%20%7C%20VI%20default-orange)
![Platform](https://img.shields.io/badge/platform-Windows%20PS%205.1%20%7C%20Python%203.12-lightgrey)

## 1. Giới thiệu thư viện

**Personal AI Skills Library** là bộ kỹ năng (**Agent Skills**) cá nhân, lưu độc lập và cài theo từng project (`<Project>\.agents\skills\`) — **không** cài global, **không** làm phình ngữ cảnh, hỗ trợ kiểm tra SHA-256, backup, nâng cấp an toàn và rollback giao dịch.

## 2. Phiên bản hiện tại

- **Phiên bản mục tiêu / ứng viên phát hành:** **`V5.2.0`** — *Effectiveness & Verification* *(nâng cấp trên nền ổn định **`V5.1.1-Hardened`** `d9561fa`: giữ nguyên đóng băng danh mục `34` skills / `25` canonical presets / `14` aliases / `11` legacy presets, `AGENTS.md` `1,524 B`, `7/7` Apache-2.0 byte-for-byte với `V5.1.1`; bổ sung định tuyến theo ý định `skill_router.py`, kiểm chứng claim & BibTeX 8 trạng thái tách biệt structural vs semantic entailment, kiểm chứng toán kỹ thuật 2 phương pháp `verify_math.py`, thang 7 cấp phần cứng `hardware_evidence.py`, kiểm thử C99 MinGW GCC + mô phỏng 6 Verilog RTL trên ModelSim qua `run_engineering_fixtures.py` (`HARDWARE_NOT_TESTED`), tối ưu ngữ cảnh thích ứng & `failure-first` log (`context_opt.py`), bộ đánh giá 3 tầng `V5.2` (`evals/v52/`) và thí điểm live `flash`)* — chi tiết tại **[docs/V52_BENCHMARK_METHODOLOGY.md](docs/V52_BENCHMARK_METHODOLOGY.md)** và **[docs/V52_MIGRATION_GUIDE.md](docs/V52_MIGRATION_GUIDE.md)**.
- Các bản sao lưu rollback lịch sử (`newversion-pre-v511-d0753a8.bundle`, `newversion-baseline-V5.0-RC3-Hardened-a71f307.zip/.bundle`) được giữ nguyên vẹn ngoài repository.
- Ghi chú phát hành: **[RELEASE_NOTES.md](RELEASE_NOTES.md)** · **[CHANGELOG.md](CHANGELOG.md)**.

## 3. Mục đích sử dụng

- Nghiên cứu khoa học, AI/ML/DL, **Continual Learning**, tái lập paper, phản biện và kiểm chứng trích dẫn.
- Viết paper LaTeX, báo cáo học thuật/đồ án Word (`.docx`), PDF, slide (`.pptx`), bảng tính (`.xlsx`).
- Học tập từ gốc rễ (`first-principles`), ôn thi, lab Packet Tracer/IELTS và kiểm chứng toán kỹ thuật.
- Phát triển phần mềm, debug, Git hygiene, phần cứng **ESP32/ESP32-S3, STM32, FPGA/SystemVerilog RTL và Edge AI**.
- Tối ưu ngữ cảnh/token có kiểm soát bảo mật và hỗ trợ di chuyển giữa các project.

## 4. Hỗ trợ Antigravity và Codex CLI

Cả **Antigravity** và **Codex CLI** cùng đọc cấu trúc `<Project>\.agents\skills\<ten-skill>\SKILL.md`, nên mặc định `-Agent both` chỉ cần cài một lần cho mỗi project.

- **Antigravity:** đọc `.agents/skills/*/SKILL.md`, `.agents/rules/language-policy.md`, `AGENTS.md`, và tra cứu `.agents/policies/skill-routing.md` theo nhu cầu.
- **Codex CLI:** đọc `.agents/skills/*/SKILL.md`, `AGENTS.md`, và tra cứu `.agents/policies/skill-routing.md` theo nhu cầu.
- Trình cài đặt **cấm cứng `-Global`** và chỉ ghi `/.agents/`, `/.agents-tx/`, `/.domain-kb/` vào `.git/info/exclude` cục bộ (không sửa `.gitignore` của project người dùng). Ngoài ra `domain-skill-builder` kèm sẵn `git_privacy.py` kiểm tra fail-closed ngay cả khi cài standalone qua `npx --copy`.

## 5. Chính sách tiếng Anh nội bộ, trả lời tiếng Việt

Nguồn duy nhất chính sách ngôn ngữ tại **[policies/language-policy.md](policies/language-policy.md)** (`725` B) và bảng điều tuyến nạp theo nhu cầu **[policies/skill-routing.md](policies/skill-routing.md)** (`AGENTS.md` gốc & project đích chỉ giữ phần tóm tắt gọn `1,524` B, `0` lặp trong `SKILL.md`):

- **Hướng dẫn nội bộ (skills/references/checklists):** concise technical English.
- **Trả lời mặc định cho người dùng:** tiếng Việt tự nhiên, giữ nguyên thuật ngữ tiếng Anh, identifiers, API, commands, công thức và code.
- **Tôn trọng yêu cầu ngôn ngữ trực tiếp & định dạng đầu ra:** paper/abstract/code/tài liệu tiếng Anh viết bằng tiếng Anh khi được yêu cầu hoặc do chuẩn định dạng; không nhân đôi toàn bộ câu trả lời nếu không được yêu cầu.
- Khi cài vào project, `use-skills.ps1` tự cài `.agents/rules/language-policy.md`, `.agents/policies/skill-routing.md` (nạp theo nhu cầu), và `AGENTS.md` gọn nhẹ (trừ khi thêm `-SkipLanguagePolicy`). **Không bao giờ ghi đè** `AGENTS.md` có sẵn của người dùng.

Chi tiết: **[docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md](docs/LANGUAGE_POLICY_AND_TOKEN_EFFICIENCY.md)**.

## 6. Danh sách 34 skill

| Nhóm | Skills (`34`: `27` first-party + `7` Apache-2.0 third-party) |
|---|---|
| **Nghiên cứu & Học thuật** (`6`) | `scientific-research-methodology`, `sota-radar-researcher`, `paper-dissector-reproducer`, `academic-peer-review`, `citation-verification`, `scientific-visualization` |
| **Viết Paper, Báo cáo & Văn phòng** (`9`) | `latex-paper-workflow`, `academic-report-and-paper-writer`, `humanizer`, `technical-writing` *(3P)*, `internal-comms` *(3P)*, `docx` *(3P)*, `pdf` *(3P)*, `pptx` *(3P)*, `xlsx` *(3P)* |
| **Học tập & Toán** (`4`) | `first-principles-tutor`, `exam-and-lab-strategist`, `math-engineering-verification`, `world-explorer-mental-models` |
| **AI/ML/DL & Dữ liệu** (`3`) | `scientific-dl-experiment-rigor`, `computer-vision-workflow`, `analytics-data-analysis` *(3P)* |
| **Phần mềm & Quản trị thư viện** (`7`) | `software-engineering-workflow`, `plan-first-debugger`, `git-branch-hygiene`, `folder-scaffold-organizer`, `skill-architect`, `token-budget-guard`, `domain-skill-builder` |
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
| **Tự nghiên cứu & tạo bộ skill theo lĩnh vực** | **`domain-builder`** | `domain-skill-builder`, `token-budget-guard` |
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

Chi tiết kiến trúc, chế độ nghiên cứu, bằng chứng & kết quả benchmark: **[DOMAIN_BUILDER_USAGE.md](docs/DOMAIN_BUILDER_USAGE.md)** · **[DOMAIN_BUILDER_ARCHITECTURE.md](docs/DOMAIN_BUILDER_ARCHITECTURE.md)** · **[DOMAIN_BUILDER_RESEARCH_MODES.md](docs/DOMAIN_BUILDER_RESEARCH_MODES.md)** · **[DOMAIN_BUILDER_EVIDENCE_VALIDATION.md](docs/DOMAIN_BUILDER_EVIDENCE_VALIDATION.md)** · **[DOMAIN_BUILDER_RETRIEVAL_BENCHMARK.md](docs/DOMAIN_BUILDER_RETRIEVAL_BENCHMARK.md)** · **[DOMAIN_BUILDER_CHATGPT_FINDINGS.md](docs/archive/DOMAIN_BUILDER_CHATGPT_FINDINGS.md)** · **[DOMAIN_BUILDER_TEST_REPORT.md](docs/archive/DOMAIN_BUILDER_TEST_REPORT.md)** · **[DOMAIN_BUILDER_CODEX_REVIEW.md](docs/archive/DOMAIN_BUILDER_CODEX_REVIEW.md)** · **[DOMAIN_BUILDER_FINAL_DECISION.md](docs/archive/DOMAIN_BUILDER_FINAL_DECISION.md)**.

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

# Nâng cấp an toàn các skill/policy đã lỗi thời (OUTDATED) — bảo toàn skill MODIFIED khi không dùng -Force, và LUÔN bảo toàn AGENTS.md đã chỉnh sửa kể cả khi dùng -Force
.\use-skills.ps1 -Upgrade -Target "D:\DuAn\CL_Experiment" -Preview
.\use-skills.ps1 -Upgrade -Target "D:\DuAn\CL_Experiment"

# Gỡ skill do thư viện quản lý (không xóa skill tự viết của bạn; cũng không xóa AGENTS.md đã chỉnh sửa)
.\use-skills.ps1 -Remove "sota-radar-researcher" -Target "D:\DuAn\CL_Experiment" -Preview
```

- **Di trú từ `V5.1-Hardened` có `android-adb-device-ops`:** Khi chạy `-Upgrade`, installer phát cảnh báo `MIGRATION [RETIRED]`, giữ nguyên file cục bộ và bản ghi `android-adb-device-ops` trong ledger (không tự xóa hoặc cài lại), tiếp tục nâng cấp các skill active & policy, hỗ trợ `-Verify` (`[RETIRED-PRESERVED]`) và `-Rollback`. Mọi yêu cầu cài mới `android-adb-device-ops`, `-Preset android-ops`, `android` hoặc `adb` đều bị từ chối fail-closed.
- **Bảo toàn `AGENTS.md` và cờ `-Force`:** Dù dùng `-Force`, installer **không bao giờ ghi đè** `AGENTS.md` unmanaged hoặc `AGENTS.md` managed đã được người dùng chỉnh sửa; thay vào đó phát cảnh báo để bạn tự đối chiếu với `.agents/rules/language-policy.md` và `.agents/policies/skill-routing.md`. Cờ `-Force` chỉ sao lưu rồi thay thế skill hoặc các rule nội bộ trong `.agents/`.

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

- **Bộ test tự động (`REQUIRE_INTERNAL_CHECKSUMS=1`):** chạy toàn bộ `tests/test_*.py` cùng `sync_office_common.py --check`, `audit_skill_budget.py --check`, `verify_eval_locks.py`, `update_release_metadata.py --check`, `verify_release.py --zip-only` và `verify_release.py --package-smoke` (chi tiết số liệu từng lần chạy ghi trong [docs/INDEPENDENT_REVIEWS.md](docs/INDEPENDENT_REVIEWS.md)).
- **Yêu cầu môi trường test (`tests/README.md`):** Python 3.12+, Windows PowerShell 5.1+/`pwsh`, `pyyaml` (bắt buộc cho CI workflow validation & `-Info`) và `pymupdf` (PDF extraction tests).
- **Language policy smoke test:** `3/3` prompt đại diện lịch sử chạy trực tiếp trên **Codex CLI** đạt kỳ vọng (VI mặc định, EN abstract + VI note, explicit EN override). Antigravity: `STATICALLY_VERIFIED_SPEC` (headless live `LIVE_HEADLESS_UNVERIFIED`).
- **Tập đánh giá khóa tách biệt (`8` bộ lịch sử + `1` holdout):** `Locked92`, `Holdout30`, `V5_48`, `RC3_SUPPLEMENTARY_EVALS.json` (`24` ca), `RC3_LANGUAGE_POLICY_EVALS.json` (`36` ca), `DOMAIN_BUILDER_DISCOVERY_EVALS.json` (`64` ca), `DOMAIN_BUILDER_RESEARCH_MODES_EVALS.json` (`40` ca), `V5_ROUTING_AND_ANDROID_EVALS.json` (`28` ca lịch sử giữ nguyên byte-for-byte), và `V51_ROUTING_HOLDOUT_EVALS.json` (`28` ca holdout `LOCKED_OFFLINE_ONLY`).

## 18. Known limitations

- **Live LLM discovery & billing chưa đo trực tiếp:** Chưa chạy live LLM evaluation trên `34` skills (`Locked92` lịch sử `62/72`, `15` `BLOCKED`; `Holdout30`, `Supplementary24`, `Language36`, `Discovery64`, `ResearchModes40`, `V5_ROUTING_AND_ANDROID_EVALS`, `V51_ROUTING_HOLDOUT_EVALS` mới đánh giá offline heuristic/unit tests) và chưa đo token billing thực tế (`ACTUAL_BPE_TOKENIZER = NOT_AVAILABLE`; dùng `ESTIMATED_CHARS_DIV_4`).
- Redaction trong `context_opt.py` là **best-effort**, không phải DLP tuyệt đối; `--path-mode` chỉ xử lý metadata đường dẫn, không quét prose/traceback; log 100% lỗi có thể phình byte dưới `compact`.
- **`pptx/SKILL.md` đã tinh gọn từ `28,636` B xuống `5,761` B trên đĩa (`1,224.25` est. body tokens `<= 1,300`)** nhờ tổ chức lại 3 tài liệu `skills/pptx/references/*.md`; bốn skill Apache-2.0 còn lại chưa chỉnh sửa (`docx`, `pdf`, `xlsx`, `analytics-data-analysis`) vẫn giữ nguyên bản gốc trên 1,300 est. tokens.
- Thiếu toolchain/phần cứng thật trên máy kiểm thử (`pdflatex`/`xelatex`, `soffice`, `idf.py`, `arm-none-eabi-gcc`, board ESP32/STM32/FPGA).
- Chưa kiểm thử trực tiếp trên Linux/macOS cho luồng `-Upgrade`/installer (CI chạy `windows-latest` + `ubuntu-latest`).
- Cần điền chủ sở hữu bản quyền chính thức trong `LICENSE` trước khi phát hành công khai rộng rãi.

## 19. Lịch sử nâng cấp `V4.1` → `V5.1.1-Hardened Final`

| Tiêu chí | `V4.1` | `DB4` (`a71f307`) | `V5.1.1-Hardened Final` *(34 Skills)* |
|---|---|---|---|
| Skills / Presets | `23` / `11` | `34` / `25` (`+14` alias, `+11` legacy) | **`34` / `25`** (`+14` alias, `+11` legacy; bỏ Android, giữ `domain-skill-builder` #34 & `7/7` 3P) |
| Routing & Context Budget | Cơ bản (`0 B` `AGENTS.md`) | `language-policy.md` + `AGENTS.md` `839 B` | **`AGENTS.md` gọn `1,524 B` + `.agents/policies/skill-routing.md` nạp theo nhu cầu + `pptx` slim `5,761 B` + khôi phục 3 bảng trace & 4-stack ASCII V4.1** |
| Office & Modularization | Monolith | Độc lập, monolith test `271 KB` | **`tools/office_common/` SSOT (`50/50` x 3) + tách module/test `< 30 KB/file` (giữ `VGS` ổn định)** |
| Trình cài đặt, Scope & Eval Locks | Cơ bản | Giao dịch + SHA-256 + `-Upgrade` | **Giao dịch + `.agents/policies/` + `verify_eval_locks.py` (`8` + `1`) + `verify_release.py` + scope Git worktree / no-`.git` dev / R3-04** |
| `CHECKSUMS.sha256` nội bộ | Không | Có (`413` tệp) | **Có (bảo vệ toàn bộ cây sạch, từ chối `.env`/`.git`/`.github`/cache)** |
| Backup rollback | — | `a71f307.zip` | **`newversion-pre-v511-d0753a8.bundle` + `newversion-baseline-V5.0-RC3-Hardened-a71f307.zip` + checkpoint `upgrade/v5.1.1-hardened`** |

## 20. Tổng hợp đánh giá độc lập

- **ChatGPT & Codex CLI lịch sử:** đối chiếu `CG-01..CG-11` (`V5.0-RC3`), `CG-01..CG-04` (`domain-skill-builder`), kiểm toán so sánh các phiên bản lịch sử (`HISTORICAL_VERSION_AUDIT.md`, Codex `gpt-6.3-astra`), và 1 vòng Codex closure review cuối cho `V5.1.1-Hardened Final`; chi tiết tại **[docs/INDEPENDENT_REVIEWS.md](docs/INDEPENDENT_REVIEWS.md)** và **[docs/archive/](docs/archive/)**.
