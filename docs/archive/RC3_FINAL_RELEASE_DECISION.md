# Đánh giá Cuối cùng & Quyết định Phát hành (`RC3_FINAL_RELEASE_DECISION.md`)

**Ngày đánh giá:** `2026-12-23`
**Phiên bản đánh giá:** `V5.0-RC3-Hardened` *(so sánh trực tiếp với `V4.1` và `V5.0-RC3 Original`)*
**Người quyết định cuối cùng:** Người dùng (`FINAL USER CHECKPOINT`) — **chưa** thay thế `V4.1`, **chưa** commit/push, **chưa** phát hành GitHub.

---

## 1. Rubric chấm điểm 14 tiêu chí (tổng trọng số = `100%`, thang `0–10`)

- `9.0–10.0`: Đầy đủ, đã kiểm chứng độc lập trên môi trường thực tế mục tiêu, không còn hạn chế lớn.
- `7.5–8.9`: Chắc chắn, kiểm thử tốt cục bộ; còn giới hạn đã biết về môi trường, công cụ ngoài hoặc góc biên không chặn sử dụng có kiểm soát.
- `6.0–7.4`: Đáp ứng nhu cầu chính nhưng còn thiếu bằng chứng thực thi hoặc góc biên cần lưu ý khi sử dụng.
- `< 6.0`: Thiếu bằng chứng đáng kể hoặc có lỗi ảnh hưởng đáng tin cậy.

*Không tự nâng điểm vì đã hoàn tất các phase; mọi điểm số đều gắn trực tiếp với bằng chứng thực tế hoặc ghi `INSUFFICIENT EVIDENCE`.*

| # | Tiêu chí | Trọng số | `V5.0-RC3-Hardened` (/10) | Bằng chứng & Lý do trừ điểm trung thực |
|---|---|---:|---:|---|
| 1 | **Architecture** | 8% | **8.5** | Tách 4 tầng preset, 33 skill độc lập, shared `.agents/skills/`, pure-stdlib `context_opt.py`, `standalone_release`/`dev`/`installed` scopes. Trừ điểm vì chưa tách hẳn parser CommonMark đầy đủ và chưa thử Linux/PS 7. |
| 2 | **Skill content quality** | 10% | **8.3** | 26 skill 1P chặt chẽ, đã vá CL/hardware/CV; 7 skill 3P Apache-2.0 giữ nguyên parity (`pptx` 28 KB nặng context; `internal-comms`/`technical-writing` thiếu negative boundary). |
| 3 | **Research support** | 9% | **8.4** | Đầy đủ methodology, SOTA radar, dissector, peer review, citation verification, visualization. Trừ điểm vì `Locked92` `62/72 = 86.11% < 95%` và chưa chạy live discovery trên `RC3_SUPPLEMENTARY_EVALS`. |
| 4 | **Paper and report writing** | 8% | **7.8** | Quy trình LaTeX, report Fact-Lock, DOCX/PDF/PPTX/XLSX đầy đủ, đã bổ sung 5 ca `docx` primary. Trừ điểm vì host thiếu `pdflatex` và `soffice` (chưa render PDF/LibreOffice thật). |
| 5 | **Education support** | 6% | **8.4** | `first-principles-tutor`, `exam-and-lab-strategist`, `math-engineering-verification` rõ chế độ, cấm bịa đáp án/log. Trừ điểm vì chưa kiểm chứng thực tế trên buổi học/đề thi mới sau RC3. |
| 6 | **ML and Continual Learning** | 9% | **8.5** | Gỡ giả định cứng adapter-only và `ln(C)`/`loss->0`; kiểm tra optimizer multiplicity, zero-grad init (LoRA), slice/buffer immutability, Oracle vs Deployable (`R1-25..R1-27`, `R1-33` `CLOSED` bởi Codex R2). Trừ điểm vì chưa chạy training GPU thật từ bản vá này. |
| 7 | **ESP32, STM32 and FPGA** | 8% | **7.4** | An toàn pin/Option Bytes/CDC/self-checking TB tốt, đồng bộ 6 mức bằng chứng trên 5/5 skill. Trừ điểm nặng vì thiếu `idf.py`, `arm-none-eabi-gcc`, bo mạch thật (`NOT COMPILED` / `NOT HARDWARE VERIFIED`). |
| 8 | **Token efficiency** | 7% | **7.0** | `compact` giảm `-6.15%` đến `-78.95%` bytes so với JSON (ledger tươi tách biệt). Trừ điểm vì live token bench cũ (`n=1`, `2,975 B` vs `3,371 B` hiện tại) chưa đạt `-30%`, `1/7` gọi helper, chưa có billing thật, log 100% lỗi phình `+4.6%` so với direct. |
| 9 | **Privacy and data protection** | 10% | **7.3** | Đã sửa `CG-01`/`CG-02`/`R1-04`/`R1-06` (`allow_abbrev=False`, JSON strict parity, `--path-mode` lexical, metadata redaction, zero privacy findings). Trừ điểm thẳng tay vì **Codex Round 2 vẫn tái hiện residual ở 4 P1 (`R1-01/02/03/05`)**, bản vá hậu R2 chưa được Codex kiểm lại, và regex không thể bảo đảm DLP tuyệt đối. |
| 10 | **Installation & rollback reliability** | 9% | **8.6** | `24/24` canonical, `14/14` aliases, `11/11` legacy preview; `13/13` priority E2E; `6/6` CLI; `5/5` safety (`ExactRollback`, `RecoverInterrupted`, `UnmanagedRemoveRefused`); chặn `-Global`. Trừ điểm vì chưa fault-injection toàn bộ 24 preset (`R1-35`). |
| 11 | **Portability** | 5% | **7.4** | Chạy độc lập ngoài repo gốc (spaces, Vietnamese, 8.3 short path, long path dir `len=153`, non-Git/Git/worktree). Trừ điểm vì chưa kiểm chứng thực tế trên PowerShell 7, Linux, macOS (`BLOCKED_ENVIRONMENT` / `NOT_TESTED`). |
| 12 | **Test coverage** | 4% | **8.3** | `100` unit/integrity/hardening tests + E2E suite + TDD red→green + `RC3_SUPPLEMENTARY_EVALS` (24 prompt). Trừ điểm vì `R1-28` (ma trận unclosed quote chưa đủ `symbols` ở mọi nhánh, chưa mock chặn mạng, một số assertion gộp). |
| 13 | **Documentation** | 4% | **8.7** | Bộ tài liệu tiếng Việt đầy đủ, trung thực mọi giới hạn, giữ nguyên lịch sử RC2/RC3/Round 1–5/Hardening R1–R2, có bảng so sánh & quyết định rõ. |
| 14 | **Maintainability** | 3% | **8.1** | Manifest Draft 2020-12, `CHECKSUMS.sha256` nội bộ + ngoài, `third_party_audit.json`, `patches/`, zero cache/symlink. Trừ điểm vì `context_opt.py` ngày càng lớn (~1.6k dòng) và regex redaction phức tạp. |
| | **Tổng có trọng số** | **100%** | **`8.04 / 10`** | *(Đính chính số học: bản trước ghi nhầm `8.01 / 10`; tổng chính xác từ 14 dòng hiển thị là **`8.038 / 10`**, làm tròn **`8.04 / 10`** theo phát hiện độc lập của ChatGPT. Chỉ mang tính tham khảo định lượng kèm rubric; KHÔNG dùng thay phán quyết rủi ro bảo mật ở mục 3.)* |

---

## 2. So sánh trực tiếp 3 phiên bản: `V4.1` vs `V5.0-RC3 Original` vs `V5.0-RC3 Hardened`

| Tiêu chí | `V4.1` (Baseline) | `V5.0-RC3 Original` | `V5.0-RC3 Hardened` |
|---|---|---|---|
| Số skills / presets | `23` skills / `11` presets | `33` skills / `24` canonical (`+14` alias, `+11` legacy) | `33` skills / `24` canonical (`+14` alias, `+11` legacy) |
| Trình cài đặt & rollback | Cơ bản (`use-skills.ps1` cũ) | Giao dịch staging + SHA-256 + rollback + menu tiếng Việt + khóa `-Global` | Tương đương RC3 + kiểm tra E2E `13/13` priority, `24/14/11` preview, `7/7` paths |
| `read-guard`/`symbols` `--format json` strict redaction | Không có `context_opt.py` | **Lộ plaintext** khi dùng `--format json` (`CG-01`) | **Mặc định che cả JSON & compact**; `--raw-source` opt-in (`allow_abbrev=False`); vá thêm residual hậu R2 *(chưa re-audit Codex)* |
| Ẩn đường dẫn username mặc định (`--path-mode`) | Không áp dụng | In đường dẫn tuyệt đối có `Users/` (`CG-02`) | Mặc định `relative` lexical + `<external>/<name>` + redaction tên file metadata |
| Kiểm tra Markdown & cách ly workspace | Không có `test_release_integrity.py` | Nhận nhầm `` `[void](...)` ``, quét cả workspace dev (`CG-03`/`CG-04`) | Parser bóc inline code/fences/dot-path Windows; tách 3 scope; `audit_installed_project()` an toàn (`R1-06` `CLOSED`) |
| `scientific-dl-experiment-rigor` (CL) | Bản V4.1 ngắn | Giả định cứng adapter-only, `ln(C)`, `loss -> 0` (`CG-05`) | Gỡ giả định cứng; kiểm tra optimizer/slices/buffers/Oracle vs Deployable (`R1-25..27`, `R1-33` `CLOSED`) |
| `CHECKSUMS.sha256` nội bộ trong ZIP | Không | Không (chỉ có bên ngoài ZIP) | **Có** (tự kiểm chứng sau giải nén, `REQUIRE_INTERNAL_CHECKSUMS=1`) |
| Độ phủ eval cho `docx` primary | `INSUFFICIENT EVIDENCE` | `0` trong `Locked92` & `Holdout30` | Vẫn giữ nguyên 2 tập khóa + thêm `RC3_SUPPLEMENTARY_EVALS.json` (`5` ca `docx` primary) |
| Live discovery (`Locked92`) | `51/61` (subset chung lịch sử) | `62/72` (`86.11%`, `15` ca `BLOCKED`) | **Không chạy lại** (`INSUFFICIENT EVIDENCE` cho chênh lệch live vs RC3 Original/V4.1) |
| Live token / billing | `INSUFFICIENT EVIDENCE` | `-11.59%` vs preopt (`n=1`, `2,975 B`, `1/7` gọi helper) | **Không chạy lại** (`INSUFFICIENT EVIDENCE`; `SKILL.md` `3,371 B`) |
| Chất lượng đầu ra thực tế tác vụ ghép cặp vs `V4.1` | — | Chưa chạy A/B đối đầu trực tiếp | **`INSUFFICIENT EVIDENCE`** (chưa chạy cùng 1 tập tác vụ thực tế đối đầu V4.1) |
| Unit tests & integrity | Không có bộ test RC3 | `84/84 PASS` | **`100/100 PASS`** (trong đó `1` NTFS ngoài AppContainer; có test hồi quy cho cả `CG-01..04` và `R1-01..34`) |
| Đánh giá độc lập cuối | Không | ChatGPT: dùng thử có kiểm soát, giữ V4.1 | Codex R2: **`CONTROLLED PERSONAL USE / NO Default Unrestricted / NO Full Replacement`** (trước vá hậu R2) |

---

## 3. Năm phán quyết phát hành riêng biệt

| Mức phán quyết | Antigravity | Codex CLI (`Round 2`, trước vá hậu R2) | Lý do & Điều kiện còn thiếu |
|---|---|---|---|
| **`READY FOR CONTROLLED USE`** | **`PASS`** | **`YES`** | Đủ an toàn và đáng tin cậy để dùng theo từng project trên dữ liệu đã kiểm soát / giả lập, cài cục bộ qua `-Preview`, giữ V4.1 dự phòng. |
| **`READY FOR DEFAULT PERSONAL USE`** | **`CONDITIONAL PASS`** | **`NO`** *(unrestricted sensitive inputs)* | Tốt hơn rõ rệt cho quy trình hằng ngày không đưa credential sống vào `context_opt.py`. Điều kiện chuyển sang `PASS`: hoàn tất kiểm chứng độc lập bản vá hậu R2 trên `R1-01/02/03/05` và chạy thử 1 tác vụ thực tế trên mỗi nhóm chính (CL, paper, DOCX, nhúng) với Codex/Antigravity. |
| **`READY FOR GITHUB PRIVATE RELEASE`** | **`PASS`** | **`CONDITIONAL`** *(sanitized source only)* | Đã sạch dữ liệu cá nhân (`AUDIT_FINDINGS=0`), không có nested `.git`/cache/repo ngoài, có `CHECKSUMS.sha256` nội bộ + ngoài. **Không** đẩy `<STAGING_WORKSPACE>/`, log/ledger hay dữ liệu dự án thật lên GitHub. |
| **`READY FOR GITHUB PUBLIC RELEASE`** | **`HOLD`** | **`HOLD`** | Cần điền chủ bản quyền chính thức trong `LICENSE`, kiểm chứng trên PowerShell 7/Linux/macOS, chạy lại benchmark live minh bạch nếu muốn công bố số liệu mới, và khép lại kiểm chứng độc lập P1 privacy. |
| **`READY FOR FULL REPLACEMENT OF V4.1`** | **`HOLD`** *(khuyến nghị giữ V4.1 dự phòng)* | **`NO`** | Chưa có phép đo A/B tác vụ thực tế đối đầu trực tiếp với `V4.1`, chưa xác minh native discovery tự động của Antigravity/Codex trên bản mới, chưa có LibreOffice/`pdflatex`/hardware toolchain thật, và bản vá hậu R2 chưa qua Codex xác nhận. |

---

## 4. Trả lời trực tiếp 8 câu hỏi của Người dùng

1. **Bản mới có thực sự tốt hơn V4.1 không?**
   - **Về kiến trúc, công cụ, quy trình an toàn, độ rộng chuyên môn và kiểm thử: CÓ rõ rệt** (`23 → 33` skill, giao dịch nguyên tử + rollback + menu tiếng Việt, khóa `-Global`, 6 mức bằng chứng phần cứng, sửa lỗi cứng trong CL rigor, bộ `context_opt.py` có redaction/path privacy/hash-only ledger). **Về kết quả thực tế đầu cuối (discovery accuracy & chất lượng đầu ra trên cùng tác vụ so với V4.1): `INSUFFICIENT EVIDENCE`** vì chưa chạy benchmark A/B ghép cặp trực tiếp.
2. **Những cải thiện nào đã được kiểm chứng thực tế?**
   - Tách `--format json`/`compact` với `strict` redaction (`CG-01`), tắt `allow_abbrev` (`R1-04` `CLOSED`), `--path-mode relative` ẩn username metadata (`CG-02`, `R1-09/10` `CLOSED`), `audit_installed_project()` chặn traversal/reparse (`R1-06` `CLOSED`), Markdown parser sửa lỗi `` `[void](...)` `` và Windows `...` (`CG-03`), gỡ giả định cứng trong `scientific-dl-experiment-rigor` (`R1-25..27`, `R1-33` `CLOSED`), bộ `RC3_SUPPLEMENTARY_EVALS.json` khóa SHA-256 (`R1-31` `CLOSED`), `CHECKSUMS.sha256` nội bộ, E2E `24/14/11/13/6/5/7` `0` failures, `AUDIT_FINDINGS=0`.
3. **Có còn lỗi P0 hoặc P1 không?**
   - **P0:** **`0`**.
   - **P1:** Theo **Codex CLI Round 2** (chưa kiểm bản vá hậu R2): **`2/6` đã `CLOSED` (`R1-04`, `R1-06`), `4/6` `PARTIALLY_CLOSED` (`R1-01`, `R1-02`, `R1-03`, `R1-05`)**. Sau Round 2, Antigravity **đã vá cục bộ cả 4 residual P1 này** (và pass regression tests), nhưng vì dừng đúng 2 vòng Codex nên trạng thái trung thực là: **`0` P1 tái hiện cục bộ, `4` bản vá P1 hậu Round 2 CHƯA được Codex CLI xác nhận lại.**
4. **Có nên thay thế V4.1 vào thời điểm này không?**
   - **CHƯA nên xóa/thay thế hoàn toàn V4.1.** Nên dùng `V5.0-RC3-Hardened` theo từng project mới/bản sao dự án và **giữ nguyên V4.1 để quay lại ngay khi cần**.
5. **Có phù hợp để sử dụng lâu dài cho nghiên cứu và đồ án không?**
   - **CÓ, với điều kiện dùng có kỷ luật:** luôn cài theo từng project bằng `-Preview`, không đưa bí mật thật/API key/dữ liệu bệnh nhân chưa ẩn danh vào `context_opt.py` hoặc log gửi lên agent, kiểm chứng compile/mô phỏng/bo mạch/LibreOffice thực tế trước khi đưa số liệu vào paper hoặc báo cáo.
6. **Có cần tiếp tục phát triển RC4 ngay không?**
   - **KHÔNG cần mở RC4 ngay.** Các nhu cầu cốt lõi đã đủ để dùng thực tế có kiểm soát. Chỉ nên mở đợt bảo trì nhỏ sau này nếu gặp lỗi thực tế trong quá trình dùng hoặc khi bạn muốn (a) kiểm chứng độc lập bản vá hậu R2 trên `context_opt.py`, (b) test trên Linux/PS 7/LibreOffice/`pdflatex`/phần cứng thật, hoặc (c) chạy live discovery cho `RC3_SUPPLEMENTARY_EVALS.json` + `15` ca `Locked92` còn thiếu.
7. **Những giới hạn nào người dùng cần biết trước khi sử dụng?**
   - Redaction dựa trên regex/scanner **best-effort**, không phải DLP tuyệt đối; `--path-mode` chỉ ẩn metadata đường dẫn, **không** quét đường dẫn trong prose của log/traceback; bản vá hậu Round 2 chưa được Codex xác nhận; log 100% lỗi có thể phình byte (`+4.6%` so với direct); `pptx` nặng `28,365 B` context; thiếu `pdflatex`/`soffice`/`idf.py`/`arm-none-eabi-gcc`/board thật; native discovery và Linux/PS 7/macOS chưa kiểm chứng; `Locked92` `62/72` chưa đạt KPI `95%`.
8. **Giữ thư viện trong một folder riêng và chỉ cài theo project — đây có phải phương án phù hợp nhất với thiết kế hiện tại không?**
   - **CÓ — đây chính xác là phương án tối ưu nhất với kiến trúc hiện tại.** Giải nén `Personal-AI-Skills-Library-V5.0-RC3-Hardened.zip` vào một thư mục cố định riêng biệt (ngoài repository phát triển, ngoài global `~/.codex` / `~/.gemini`), rồi dùng `.\use-skills.ps1 -Preset <preset> -Target <Project> -Preview` để cài đúng những skill cần cho từng project. Cách này vừa giữ context gọn, tránh nhiễm chéo project, dễ backup/rollback, vừa dễ quay lại V4.1 bất kỳ lúc nào.
