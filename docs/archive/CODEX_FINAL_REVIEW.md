# Đánh giá Kỹ thuật Độc lập Cuối cùng — Codex CLI (`V5.0-RC3`)

Tài liệu này tổng hợp đầy đủ và trung thực phiên phản biện độc lập **3 vòng** giữa **Antigravity** và **Codex CLI** đối với gói phát hành độc lập **Personal AI Skills Library `V5.0-RC3`**. Không giả lập phản hồi, không viết thay kết luận của Codex, không che giấu các phát hiện còn tồn tại.

> **Lưu ý về tính trung thực kiểm toán:** Sau khi nhận kết quả **Round 3** từ Codex CLI, Antigravity **không** chỉnh sửa bất kỳ mã nguồn, skill, script, bản vá, manifest skill hay bài test nào (`skills/` tree SHA-256 giữ nguyên tuyệt đối `942ad9512d07b92a5d4758b74d5012352ffcc582de162b9583a4d84f6072bdae`). Bước hoàn tất sau Round 3 chỉ gồm viết tài liệu này, đồng bộ số liệu metadata phát hành (`R3-05`, `R3-08`), đóng gói lại ZIP và cập nhật `CHECKSUMS.sha256` / `RELEASE_MANIFEST.json`.

---

## 1. Thông tin phiên đánh giá

| Hạng mục | Giá trị thực tế |
|---|---|
| **Agents thực sự tham gia** | **Antigravity** *(Developer chính, triển khai, sửa lỗi, kiểm thử)* và **Codex CLI** *(Independent Technical Reviewer, chỉ đọc)* — **không** có agent thứ ba nào khác tham gia. |
| **Phiên bản Codex CLI** | `codex-cli 0.179.0` |
| **Model thực tế (Codex CLI)** | **`gpt-6.3-astra`** |
| **Reasoning effort** | **`xhigh`** |
| **Sandbox / Quyền hạn** | **`read-only`** (`-s read-only`, không chỉnh sửa file, không migration, không đổi Git/cấu hình) |
| **Số vòng trao đổi thực tế** | **`3` vòng** *(Round 1 Independent Audit: `68` lệnh chỉ đọc → Round 2 Antigravity Evaluation & Remediation → Round 3 Final Independent Review: `48` lệnh chỉ đọc, nối tiếp cùng một phiên)* |
| **Phạm vi được giữ nguyên** | `33` skills (`0` skill mới), `24` canonical presets (`14` aliases, `11` legacy V4.1), `0` `START.bat`, `0` local promotion/migration sang V4.1, `0` phát triển RC4, `0` chạy lại benchmark live, `0` commit/push |
| **Trạng thái lịch sử bảo toàn** | Các kết luận tiền đóng gói (M5-TO, RC2 Round 3B, RC3 Round 1/2A và sự cố `QUOTA_EXHAUSTED` trước khi nạp lại credit) được giữ nguyên tại [INDEPENDENT_REVIEWS.md](../INDEPENDENT_REVIEWS.md). |

---

## 2. Tổng hợp Round 1 — Independent Technical Audit (`Codex CLI`)

Ở Round 1, Codex CLI kiểm tra độc lập toàn bộ `15` hạng mục kiến trúc/bảo mật/license/benchmark và `6` trọng điểm (`88` test candidate vs `60` test release, `332` file / `333` checksum entries, `SA-13` fallback, vấn đề chưa đóng RC3, `P2` metadata lag, delta đóng gói).

- **Xác minh độc lập của Codex ở Round 1:** `332` file release, `333/333` checksum, ZIP `testzip() == None`, `33/33` skill hash & YAML, `7/7` third-party parity, `24/14/11` preset/alias/legacy, `25/25` upstream commit lock, `4/4` patch round-trip, `SA-13` `PASS_WITH_FALLBACK` (`AUTH_MISSING`), `6/6` `test_release_integrity.py` & `22/22` counterexample scorer PASS. Ghi nhận trung thực giới hạn sandbox của Codex (`WinError 5` tại `tempfile.mkdtemp()`: candidate `31` PASS / `57` BLOCKED; release `14` PASS / `46` BLOCKED).
- **Tổng số phát hiện Round 1:** **`20` phát hiện** — **`0` P0, `7` P1 (`F-01..F-07`), `11` P2 (`F-08..F-18`), `2` P3 (`F-19..F-20`)**.

---

## 3. Round 2 — Đánh giá & xử lý của Antigravity (`F-01..F-20`)

Phân loại tổng thể: **`15 ACCEPT` · `4 PARTIALLY ACCEPT` · `1 DEFER` · `0` standalone `REJECT`** *(có từ chối các hạng mục con cụ thể trong `F-10`, `F-12`, `F-15` với lý do kỹ thuật rõ ràng)*.

| Mã | Mức | Quyết định | Tóm tắt xử lý & lý do kỹ thuật |
|---|---|---|---|
| `F-01` | P1 | **ACCEPT** | Thêm `ALLOWED_LEDGER_KEYS` & `_validate_ledger_dict()` trong `scripts/context_opt.py`; `read_guard()` và `repo_delta()` từ chối file lạ, JSON hỏng, thư mục và legacy `snapshot_lines`; `repo_delta()` reset baseline khi thiếu/sai `repo_root`. |
| `F-02` | P1 | **ACCEPT** | Mở rộng `SECRET_REDACT_PATTERNS` cho truncated PEM (`BEGIN` thiếu `END` tới EOF), multiline quoted secrets và unclosed quote tới EOL; làm rõ trong `SECURITY.md`, `SKILL.md` và `token-optimization-protocols.md` rằng redact là best-effort và JSON mặc định `read-guard`/`symbols` trả nguồn chưa che cho caller cục bộ. |
| `F-03` | P1 | **ACCEPT** | Mở rộng `WARNING_RE` và `ERROR_RE` cho ESP-IDF `E/W (ts) tag:`, `[ERR]/[WRN]`, và từ khóa tiếng Việt (`lỗi`, `thất bại`, `cảnh báo`); cập nhật mô tả trung thực phạm vi lớp chẩn đoán. |
| `F-04` | P1 | **ACCEPT** | Root launcher `use-skills.ps1` chặn `-Global` trước khi rẽ nhánh menu và từ chối `-Menu` kèm cờ CLI khác (`-Preview`, `-Target`, `-SkipGitExclude`...). `tools/use-skills-menu.ps1` (khôi phục UTF-8 BOM) kiểm tra giá trị trả về từ `Invoke-EngineSafe`, hủy ghi khi preview lỗi ở mục 5/6/9/10, thêm `-Preview` + `y/N` cho Backup, kiểm tra `[IO.Path]::IsPathRooted($t)`. Không tạo `START.bat`. |
| `F-05` | P1 | **ACCEPT** | Thêm ngoại lệ `.gitignore` cho `4` fixture `tests/fixtures/synthetic_repo/` (`.venv/` và `logs/*.log`), thêm `.gitattributes` (`* -text`), sửa `tests/test_release_integrity.py` chỉ bỏ qua root `.git` (vẫn chặn nested `.git`). |
| `F-06` | P1 | **ACCEPT** | Khử đường dẫn hồ sơ cá nhân trong `RELEASE_MANIFEST.json` (`<TEMP>`, `<TOP_LEVEL_FOLDER>`) và `PORTABILITY_REPORT.md` (`<USER~1>`). |
| `F-07` | P1 | **ACCEPT** | Sửa `skills/docx/scripts/accept_changes.py` stage bản sao sang `.lo_accept_tmp_*.docx` cùng thư mục `output_path`, chỉ `os.replace()` sau khi LibreOffice trả exit `0` và file stage khác rỗng; tái sinh `patches/accept_changes_hardening.patch` (round-trip forward/reverse khớp SHA-256 CRLF upstream `4996798d...` & patched `b21c6ecc...`). |
| `F-08` | P2 | **ACCEPT** | `tools/use-skills.ps1` và `manifests/skills-manifest.schema.json` bắt buộc checksum SHA-256 `64`-hex, loại bỏ `PENDING_M3`, `null` và fallback băm source cục bộ. |
| `F-09` | P2 | **ACCEPT** | Lưu `required_safety_deps` và `legacy_compat` vào `installed-skills.json`; `-Verify` kiểm tra thiếu `required_safety_deps` khi còn managed skill (giữ ngoại lệ cho `-Preset office` và cài `-Skill` lẻ). |
| `F-10` | P2 | **PARTIALLY ACCEPT** | **Từ chối mở rộng** sang filesystem snapshot toàn cục hoặc tự động hoàn tác `.git/info/exclude` vì vượt phạm vi RC3 và có nguy cơ phá hủy chỉnh sửa exclude thủ công của người dùng. Đã làm rõ ngữ nghĩa move nguyên tử theo từng entry và `.git/info/exclude` là tác vụ phụ hậu commit trong `SECURITY.md` / `docs/ARCHITECTURE.md`; bổ sung test `test_f10_recover_interrupted_swapping_transaction`. |
| `F-11` | P2 | **ACCEPT** | Thêm `.agents-tx` vào `DEFAULT_EXCLUDES`, thêm `_is_reparse_or_link()`, kiểm tra `root` là thư mục tồn tại, dùng `onerror=walk_errors.append` trong `os.walk` và báo lỗi trước khi ghi ledger. |
| `F-12` | P2 | **PARTIALLY ACCEPT** | **Giữ nguyên** ngưỡng sweep đã hiệu chuẩn và seeding `COMPACT` cho `repeat_count >= 2` nhằm bảo toàn hợp đồng nhiều lượt; bổ sung guard `if explicit_bytes and est >= direct: return DIRECT` cho `read`/`log`/`symbols`/`handoff` và trả `DIRECT` cho clean repo `60` file lượt đơn. |
| `F-13` | P2 | **ACCEPT** | Siết `skills-manifest.schema.json` bắt buộc `verification_evidence`, `release_version`, `implementation_version`, `last_verified_version`, `verification_scope`, `evidence_origin`, `checksum` `64`-hex; ghi thêm `implementation_version` & `release_version` vào `installed-skills.json`. |
| `F-14` | P2 | **ACCEPT** | Gắn `evidence_origin` cho đủ `183/183` `test_records` (`93` `standalone_release` resolve nội bộ + `90` `historical_staging_archive` có `standalone_summary_ref` nội bộ); kiểm chứng trong `test_release_integrity.py`. |
| `F-15` | P2 | **PARTIALLY ACCEPT** | **Từ chối sửa** file lock lịch sử `rc3_candidate_hashes.json` để bảo toàn bằng chứng kiểm toán. Bổ sung snapshot thực tế hậu README cuối (`296` file, `4,659,715 B`, `beb7793c...`, `+4,977 B`) trong `RELEASE_MANIFEST.json`. |
| `F-16` | P2 | **ACCEPT** | Đính kèm nguyên văn `LICENSE.txt` Apache-2.0 từ root `Mindrally/skills` (`1eb85fc9...`) vào `skills/analytics-data-analysis/` và `skills/technical-writing/`; cập nhật `third_party_audit.json`, `THIRD_PARTY_NOTICES.md`, `LICENSE` và kiểm chứng đủ `7/7` skill trong `test_release_integrity.py`. |
| `F-17` | P2 | **PARTIALLY ACCEPT** | Không sửa JSONL lịch sử hay chạy lại live discovery. Đã tách rõ `self-reported` (`62/72`, `23/24`) vs `SKILL.md opened` (`61/72`, `22/24` — ghi rõ `V5-23`, `MD-01`), đổi tên `72/72`/`24/24` thành `Non-empty & refusal sanity proxy`, và nêu rõ mức `-11.59%` live chủ yếu do `DIRECT`-default và giảm tool call (`19 → 16`). |
| `F-18` | P2 | **DEFER** | Harness discovery nội bộ nằm ngoài gói standalone và không chạy lại discovery live; đã ghi nhận nguồn gốc `QUOTA_EXHAUSTED` từ probe độc lập và điều kiện tiên quyết phải vá error-event parsing trước mọi lần resume sau này trong [BENCHMARKS_AND_DISCOVERY.md](../BENCHMARKS_AND_DISCOVERY.md). |
| `F-19` | P3 | **ACCEPT** | Cập nhật [tests/README.md](../../tests/README.md) liệt kê đủ `3` test staging không đóng gói (bổ sung `test_rc2_round3_agy_crosscheck.py`) và file test mới `test_rc3_round2_fixes.py`. Bảo toàn nguyên trạng các báo cáo lịch sử. |
| `F-20` | P3 | **ACCEPT** | Đưa bảng tóm tắt hiệu chuẩn break-even độc lập ngay trong `skills/token-budget-guard/references/token-optimization-protocols.md` và ghi chú raw sweep nằm ở hồ sơ kiểm chứng ngoài gói. |

### Bằng chứng kiểm chứng Round 2 của Antigravity (trước Round 3)
- **Unit & integrity tests (`tests/`, 9 file):** **`72/72 PASS`** (`71/72` trong Windows AppContainer + `1/1` NTFS `os.link` hardlink ngoài AppContainer `0.027s`).
- **Schema check + negative counterexamples:** `0` lỗi trên manifest RC3; `3/3` phản ví dụ (thiếu `verification_evidence`, `checksum = null`, thiếu `evidence_origin`) bị chặn.
- **Clean Git Clone (`core.autocrlf=true`):** `0` file bị ignore, `4/4` fixture hiện diện, `0` sai lệch SHA-256 trên `33/33` skill, `test_release_integrity.py` PASS khi có root `.git`, `-Preview` PASS, và **`72/72` unittest PASS bên trong clone**.
- **Menu tiếng Việt mục `11` (có UTF-8 BOM):** `33 / 33` skill khớp SHA-256 (`24 canonical | 14 aliases | 11 legacy`).
- **ZIP smoke test sau Round 2 (`336` file, `967,848 B`, SHA-256 `c4e886d5...`):** `testzip() == None`, `336/336` SHA-256 khớp sau giải nén, `list=33 presets=35 verified=4`, `test_release_integrity` `exit 0`.

---

## 4. Kết quả Round 3 — Final Independent Review (`Codex CLI`)

### 4.1 Hạng mục Codex CLI xác nhận độc lập
- **Đạt / đồng ý:** `F-05` *(tĩnh — `0` file bị ignore; chưa tự clone)*, `F-08`, `F-14` *(về tham chiếu `183/183`)*, `F-16` *(cả `7/7` `LICENSE.txt`)*, `F-19`, `F-10` *(chấp nhận partial)*, `F-12` *(chấp nhận partial có điều kiện)*, `F-15` *(chấp nhận partial)*, `F-17` *(chấp nhận partial)*, `F-18` *(đồng ý defer)*.
- **Toàn vẹn đóng gói (trước bước bổ sung tài liệu này):** `336/336` file standalone (`5,193,413 B`), `337/337` checksums, ZIP `967,848 B` (`testzip() == None`), `33/33` skills & YAML, `24/14/11` preset/alias/legacy, `25` upstream commits, `4/4` patch round-trip, `7/7` PS 5.1 syntax (`5` UTF-8 BOM + `2` pure ASCII), `0` `__pycache__`/`.pyc`/nested `.git`/symlink, `START.bat` không tồn tại.
- **Frozen baselines:** `candidate/skills` (`d252cf37...`), `candidate/README.md` (`8f5de407...`), snapshot đầy đủ `candidate/` (`296/296`), backup V4.1 (`243/243`), V4.1 live M1 (`242/243`, khác duy nhất `README.md` tiền-RC3), `git status` chỉ có thư mục staging.
- **Giới hạn kiểm thử độc lập trong sandbox của Codex:** `72` test được phát hiện (`18` PASS, **`0` assertion failure**, **`54` BLOCKED do `WinError 5` tại `mkdtemp`**). Codex giữ nguyên kết quả `72/72` và clean clone ở mức bằng chứng Round 2 của Antigravity.

### 4.2 Tám phát hiện còn sót / hồi quy mới (`R3-01..R3-08`) & lưu ý privacy

| Mã | Mức | Liên quan | Bằng chứng & nội dung phát hiện của Codex CLI | Trạng thái tại thời điểm đóng gói cuối |
|---|---|---|---|---|
| **`R3-01`** | **P1** | `F-04` | `tools/use-skills-menu.ps1:L131` gọi `& $EnginePath @EngineArgs` nên dòng `Write-Output "PREVIEW $Target (no changes)"` (`tools/use-skills.ps1:L769`) bị trộn với `$false` thành `Object[]` khi engine throw → `if (-not $prevOk)` không hủy sau preview lỗi. `IsPathRooted()` cũng còn nhận `D:project` / `\project`. | **CÒN TỒN TẠI** *(chưa vá hậu Round 3 để giữ bất biến code)* |
| **`R3-02`** | **P1** | `F-01` | Entry lồng nhau không hợp lệ `{"files":{"notes.txt":"CANARY"}}` vượt qua `_validate_ledger_dict()`; `read_guard()` âm thầm lọc bỏ còn `repo_delta()` sao chép `CANARY` sang ledger mới. | **CÒN TỒN TẠI** |
| **`R3-03`** | **P1** | `F-02`/`F-03` | *(Hồi quy biên từ Round 2)* Regex multiline giới hạn `4,096` ký tự để lọt canary vượt `4,096` ký tự; chuỗi `password='incomplete\nERROR: disk full\nexit code: 1\nnext='ok'` bị regex multiline nuốt dòng chẩn đoán trước `_protected_lines()` (`error_count=0`, `exit_code_lines=[]`, `COMPLETE_NO_LINES_DROPPED`). | **CÒN TỒN TẠI** |
| **`R3-04`** | **P1** | `F-07` | `skills/docx/scripts/accept_changes.py:L56,86-90` copy input sang stage trước khi gọi `soffice`, nên nếu mock/`soffice` trả exit `0` mà không sửa tài liệu thì vẫn `os.replace` và báo thành công. *(Nhận định bổ sung của Antigravity: lỗi mất `output_file` cũ khi LibreOffice lỗi/timeout/thiếu binary đã được vá; kiểm tra hậu điều kiện OOXML `w:ins`/`w:del` là tăng cường đáng làm ở đợt vá tới.)* | **CÒN TỒN TẠI** |
| **`R3-05`** | **P1** *(metadata)* | Đóng gói | Trước bước tài liệu cuối này, `4` tài liệu ngoài gói (`RELEASE_NOTES.md`, `FINAL_RELEASE_DECISION.md`, `GITHUB_READINESS_REPORT.md`, `PORTABILITY_REPORT.md`) còn mang số liệu cũ (`332` file, `60` test, SHA ZIP `c9ef6f...`). | **ĐÃ ĐỒNG BỘ** ở bước Final Documentation này |
| **`R3-06`** | **P2** | `F-09`/`F-13` | `Test-Installed` chưa kiểm tra `release_version`, cho phép thiếu `implementation_version`, và còn giữ `required_safety_deps` cũ nếu gỡ preset + guard trong khi giữ lại skill explicit. | **CÒN TỒN TẠI** |
| **`R3-07`** | **P2** | `F-11` | `_is_reparse_or_link()` bắt mọi `OSError` trả `True`, nên `os.lstat` `PermissionError` khiến `repo_delta()` âm thầm coi file đang tồn tại là `removed`. | **CÒN TỒN TẠI** |
| **`R3-08`** | **P2** | Tài liệu / delta | `skills/token-budget-guard/SKILL.md` tăng `2,975 B → 3,073 B` (`+98 B` `SA-14`) `→ 3,204 B` (`+131 B` Round 2, tổng **`+229 B`** so với live benchmark). Cần liệt kê đủ `4` delta guard trong `RELEASE_MANIFEST.json` và thống nhất mô tả `AND` vs `OR` trong `token-optimization-protocols.md`. | **ĐÃ ĐỒNG BỘ** số liệu byte/delta trong tài liệu & `RELEASE_MANIFEST.json` *(chưa sửa bảng `AND`/`OR` trong `token-optimization-protocols.md` để giữ bất biến `skills/`)* |

**Lưu ý thêm về privacy từ Codex Round 3:** `tests/test_release_integrity.py` vẫn chứa regex mẫu tên cá nhân & mã dự án nội bộ để tự kiểm tra cấm rò rỉ (và tự loại trừ chính file đó khỏi quét). Cần thay bằng pattern tổng quát (đưa danh sách định danh cá nhân ra công cụ audit nội bộ ngoài repo) trước khi phát hành GitHub Public.

---

## 5. Vấn đề còn tồn tại & giới hạn thực tế

1. **6 hạng mục code/test mở từ Round 3 (`R3-01..R3-04`, `R3-06`, `R3-07`) + privacy regex `tests/test_release_integrity.py` + ghi chú `AND`/`OR` ở `token-optimization-protocols.md`.**
2. **Đánh giá chưa hoàn tất & KPI chưa đạt:** `15/92` prompt `Locked92` (`V5-39..V5-53`) còn thiếu (trần lý thuyết `77/87 = 88.51% < 95%`); `F-18` harness discovery staging cần sửa error-event parsing trước khi resume; benchmark token live `n=1` chạy trên payload `2,975 B` cũ (`-8.40%` workload lớn vs `A_preopt`, chưa đạt `-30%`).
3. **Giới hạn môi trường & phần cứng:** `SA-13` giữ mức `PASS_WITH_FALLBACK` (`AUTH_MISSING`); thiếu `pdflatex`, `soffice`, `idf.py`, `arm-none-eabi-gcc`, `pytest`, `tiktoken`, `scipy`, `pandas`, và bo mạch ESP32/STM32/FPGA (`NOT COMPILED`, `NOT HARDWARE VERIFIED`); PowerShell 7+, Linux, macOS: `NOT TESTED`.

---

## 6. Kết luận độc lập 5 mức (`Codex CLI` vs `Antigravity`)

| Mức độ | Kết luận Codex CLI (`Round 3` nguyên văn) | Kết luận độc lập của Antigravity (hậu `Round 3`) |
|---|---|---|
| **`READY FOR CONTROLLED USE`** | **`CONDITIONAL PASS`** *(Dùng CLI trực tiếp trên project có backup, hạn chế helper trên dữ liệu nhạy cảm.)* | **`CONDITIONAL PASS`** *(Đồng thuận siết khuyến nghị về CLI trực tiếp + `-Preview`, tạm tránh dựa vào menu `y/N` sau preview lỗi và tránh đưa dữ liệu nhạy cảm nhiều dòng qua `context_opt.py` cho tới khi vá `R3-01..R3-03`.)* |
| **`READY FOR DEFAULT USE`** | **`NOT READY`** *(Đóng các lỗi P1 còn lại và kiểm chứng lại những luồng ghi thực tế.)* | **`NOT READY`** *(Đồng thuận — còn `R3-01..R3-04`, `Locked92 <= 88.51%`, benchmark `n=1` / `-8.40%`.)* |
| **`READY FOR GITHUB PRIVATE RELEASE`** | **`HOLD`** *(Đồng bộ metadata, sửa lỗi menu và các lỗi bảo vệ dữ liệu trước khi gắn release chính thức. Có thể dùng repo private để review nội bộ.)* | **`CONDITIONAL PASS` (đẩy repo private chỉ để review nội bộ) / `HOLD` (trước khi gắn tag release chính thức)** *(metadata `R3-05`/`R3-08` đã đồng bộ, nhưng vẫn cần vá `R3-01..R3-04` trước release chính thức.)* |
| **`READY FOR GITHUB PUBLIC RELEASE`** | **`HOLD`** *(Hoàn thành điều kiện private, loại định danh cá nhân còn sót và tái kiểm tra gói phát hành cuối.)* | **`HOLD`** *(Đồng thuận — cần vá `R3-01..R3-04`, `R3-06`, `R3-07`, gỡ định danh cá nhân khỏi regex `tests/test_release_integrity.py` và điền chủ bản quyền `LICENSE`.)* |
| **`READY FOR FULL REPLACEMENT`** | **`NOT READY`** *(Giữ nguyên V4.1. Chưa đủ bằng chứng về discovery, host integration và độ ổn định của toàn bộ luồng sử dụng thực tế.)* | **`NOT READY`** *(Đồng thuận — giữ nguyên V4.1 làm baseline chính.)* |

---

## 7. Đề xuất bước tiếp theo cho Người dùng (`FINAL USER CHECKPOINT`)

Nếu Người dùng muốn đóng triệt để các phát hiện Round 3 trước khi gắn release GitHub hoặc cân nhắc `DEFAULT USE`, phạm vi đợt vá kỹ thuật mục tiêu đề xuất (vẫn trong RC3, không mở RC4, không thêm skill mới):

1. Sửa `R3-01` (`Out-Host` trong `Invoke-EngineSafe`, kiểm tra đường dẫn fully qualified, thêm test output-before-throw).
2. Sửa `R3-02` (xác thực schema lồng nhau của `files`/`repo_files` đồng nhất ở cả `read_guard` và `repo_delta`).
3. Sửa `R3-03` (bỏ giới hạn `4,096` ký tự gây lọt canary, không để multiline redaction nuốt dòng diagnostic trước `_protected_lines()`).
4. Sửa `R3-04` (kiểm tra hậu điều kiện DOCX/tracked changes trước `os.replace` trong `accept_changes.py`).
5. Sửa `R3-06` (verify `release_version` + `implementation_version`, tính lại `required_safety_deps` khi gỡ preset) và `R3-07` (phân biệt `PermissionError` với reparse point trong `_is_reparse_or_link()`).
6. Chuyển regex định danh cá nhân ra khỏi `tests/test_release_integrity.py` sang công cụ audit nội bộ trước khi công khai GitHub, và thống nhất chữ `AND`/`OR` trong `token-optimization-protocols.md`.

*(Không có thao tác `git commit`, `git push`, local promotion hay gọi Codex vòng 4 nào được thực hiện tự động.)*

---

## 8. Round 4 & Round 5 — Đợt vá mục tiêu hậu Round 3 & Kiểm chứng độc lập (`Codex CLI`, `gpt-6-sol`, `high`, `read-only`)

> **Lưu ý về tính trung thực kiểm toán:** Sau Round 3, theo yêu cầu trực tiếp của Người dùng, Antigravity đã sao lưu gói `V5.0-RC3` cũ (ZIP SHA-256 `29d787312ed72e866a484ac4b61f62015a76fcbbc952813a2701a7f010c4af09`, `337` tệp), viết regression tests `tests/test_rc3_round3_fixes.py` tái hiện `41` failures trước khi vá, khắc phục toàn bộ `R3-01..R3-04`, `R3-06..R3-08` và privacy regex trong `tests/test_release_integrity.py` (`81/81 PASS`), rồi mời **Codex CLI** phản biện chỉ đọc **Round 4** và **Round 5**. Sau khi nhận kết quả **Round 5**, Antigravity **không** chỉnh sửa bất kỳ mã nguồn, skill, script, patch, manifest hay test nào (`skills/` tree SHA-256 giữ nguyên tuyệt đối `86ae4527f3b043c4b076a83b2eb2cfeb82449cf1c17cea6445c0279765f0e249`). **ChatGPT Web không tham gia.**

### 8.1 Tổng hợp bản vá hậu Round 3 & kiểm chứng cục bộ của Antigravity

| Mã | Mức gốc | Nội dung đã khắc phục | Bằng chứng kiểm thử cục bộ |
|---|---|---|---|
| `R3-01` | P1 | `tools/use-skills-menu.ps1` (giữ UTF-8 BOM): cô lập stdout engine bằng `\| Out-Host` trong `Invoke-EngineSafe`, thêm `[void](...)` cho lời gọi chỉ đọc, thay `IsPathRooted` bằng `Test-FullyQualifiedPath` (chặn `D:project`, `\project`, `/project`, `D:\`, `\\?\D:\proj`, relative path). | `test_rc3_round3_fixes.py` (`2/2` method PASS cả mock + engine thật) + E2E menu `1,4,11,12,0` (`33/33`, không rò boolean). |
| `R3-02` | P1 | `context_opt.py` (`_validate_ledger_dict`): xác thực nghiêm ngặt cấu trúc lồng nhau của `files` (v2/v1), `repo_files` (chặn `..`, key thừa), `schema_version` kiểu boolean, `repo_root` tuyệt đối ở cả `read-guard` và `repo-delta`. | `9/9` payload lỗi bị từ chối & giữ nguyên byte trên đĩa; combined ledger hoạt động bình thường. |
| `R3-03` | P1 | `context_opt.py` (`_redact_quoted_assignments`): thay regex giới hạn `4,096` ký tự bằng bộ quét tuyến tính không giới hạn độ dài (`'`, `"`, `'''`, `"""`); đợt sửa sau Round 4 bổ sung che fail-closed các dòng nối tiếp của chuỗi nháy chưa đóng (`LF`/`CRLF`/`ANSI`/`\`/`ERROR: password=...`) và dừng trước dòng chẩn đoán/khoa học kế tiếp hoặc phép gán `key=value` cấp cao mới. | Tất cả subtest A–E (gồm `>5 KB` multiline, exact Round 3 repro và cả `5` phản ví dụ Round 4) PASS cục bộ. |
| `R3-04` | P1 | `skills/docx/scripts/accept_changes.py` (giữ nguyên CRLF): kiểm tra no-op (`mtime_ns` + SHA-256) và `_verify_clean_docx()` (ZIP CRC, `word/document.xml`, cấm `DOCTYPE`/`ENTITY`, cấm thẻ tracked change `w:ins`/`w:del`/`w:rPrChange`... trên `word/*.xml`) trước `os.replace`. Tái sinh `patches/accept_changes_hardening.patch` (`4cff3cad7dc5...`). | `test_accept_changes_hardening.py` `7/7` + `test_r3_04` PASS (mocked); patch round-trip `accept_changes` (`autocrlf=true`) và `soffice` (cả `docx`/`pptx`/`xlsx`) PASS. |
| `R3-06` | P2 | `tools/use-skills.ps1` (`-Verify`): bắt buộc `implementation_version` và `release_version` hiện diện và khớp chính xác (cập nhật `manifests/skills-manifest.schema.json`); `Get-RequiredSkills` và `Get-LedgerText` tính lại `required_safety_deps` khi `-Remove`. | Tamper 3 biến thể đều FAIL `-Verify`; gỡ `preset + guard` không cần `-Force` còn `[]` & PASS `-Verify`; bất biến `F-09` giữ nguyên. |
| `R3-07` | P2 | `context_opt.py` (`_is_reparse_or_link`): truyền thẳng `PermissionError`/`OSError` từ `os.lstat` trong `repo_delta()` (bảo toàn ledger, không báo `removed` giả); giữ guard an toàn ở hàm tư vấn `_repo_sizes()`. | `test_r3_07` PASS cho cả file và thư mục. |
| `R3-08` | P2 | Đồng bộ bảng `AND`/`OR` trong `skills/token-budget-guard/references/token-optimization-protocols.md` khớp `recommend_mode()`; giữ nguyên `SKILL.md` **`3,204 B`**. | `test_r3_08` PASS (`6/6` case biên). |
| Privacy regex | P2 | `tests/test_release_integrity.py`: xuất `BANNED_PATTERNS` tổng quát, bỏ tự loại trừ (`100%` file được quét). Đưa danh sách định danh cá nhân/mã dự án nội bộ sang công cụ audit nội bộ ngoài gói. | `test_release_integrity.py` `7/7 PASS`; external privacy audit **`AUDIT_SCANNED_FILES=342, AUDIT_FINDINGS=0`**. |

- **Toàn bộ unit & integrity tests (cục bộ Antigravity sau Round 4 fix):** **`81/81 PASS`** (`80/81` trong AppContainer + `1/1` NTFS `os.link` hardlink ngoài AppContainer `0.010s`).
- **Di động ZIP (pre-docs-sync Round 3 fix, đường dẫn có dấu tiếng Việt & khoảng trắng):** `338/338` SHA-256 khớp, workflow đầy đủ PASS, menu `11` (`33/33`), `example_fpga_rtl.ps1` PASS, `unittest` `80/81` trong AppContainer. *(Bản ZIP cuối sau đồng bộ tài liệu Round 5 được kiểm chứng lại bằng `CHECKSUMS.sha256`, `testzip()`, `7/7` `test_release_integrity.py` và smoke extract.)*
- **Clean Git clone (`core.autocrlf=true`, bản pre-Round-4-R3-03-tweak):** `0` ignored, `4/4` fixture, `0` SHA mismatch trên `33/33` skill, `test_release_integrity` `7/7 PASS`, `81/81` dấu chấm sạch (0 failures, 0 errors).

### 8.2 Phiên Round 4 (`Codex CLI`, `codex-cli 0.179.0`, `gpt-6-sol`, `high`, `read-only`)

- **Xác nhận `VERIFIED_CLOSED`:** `R3-02` *(nested ledger validation)*, `R3-07` *(`lstat` `PermissionError`)*, `R3-08` *(thresholds + `SKILL.md` `3,204 B`)*, `Privacy regex` *(0 match trên cả `338/338` file gồm cả file bị test bỏ qua)*.
- **Ghi nhận `PARTIAL` (chỉ vì sandbox read-only của Codex không có `mkdtemp` ghi được):** `R3-01`, `R3-04` *(cả 2 patch `git apply --check` PASS)*, `R3-06`, tests/artifact (`7/7` `test_release_integrity` PASS; `2` PASS / `7` setup errors `mkdtemp`; `339/339` checksums; ZIP `338/338` `testzip()==None`; `git status --short == "?? <STAGING_WORKSPACE>/"`).
- **Tái mở (`REOPENED` — P1):** `R3-03` — chuỗi nháy chưa đóng rơi về chỉ che dòng đầu, làm lộ các dòng nối tiếp (`password='first\nSECOND_SECRET\nthird\n`, `CRLF`, `ANSI-split`, trailing `\`, và `ERROR: password='first\nMORE_SECRET\n`).
- **Phán quyết Round 4 của Codex:** **`No`** trên cả 5 mức do lỗi P1 `R3-03` tái mở.

### 8.3 Phiên Round 5 (`Codex CLI`, `codex-cli 0.179.0`, `gpt-6-sol`, `high`, `read-only`)

Sau khi Antigravity sửa `R3-03` (che fail-closed dòng nối tiếp của chuỗi nháy chưa đóng), Codex kiểm chứng độc lập trên ZIP `cb6e3742a60bbebebca66a433acdef24fbef02e9a8aa38755ffa49c68b94558d` (`skills_tree_sha256` `86ae4527...`):

- **`VERIFIED_CLOSED`:** Cả **5** phản ví dụ Round 4 (`LF`, `CRLF` giữ nguyên 3 dòng & 3 `CRLF`, `ANSI-split password`, trailing `\`, `ERROR: password=...` giữ `ERROR:` & `error_count=1`), dòng chẩn đoán (`ERROR: disk full`, `exit code: 1`, `next='ok'`), chuỗi nháy đóng `>10 KB` (đơn/kép/ba), contractions, blank/indented/double/triple/backslash continuations.
- **Toàn vẹn & bất biến:** `339/339` checksums khớp, ZIP `338` entries `testzip()==None` & `338/338` payload parity, `7/7` `test_release_integrity.py` PASS, `candidate/skills` (`d252cf376f...`), `candidate/README.md` (`8f5de407...`), backup ZIP (`29d78731...`), `git status --short == "?? <STAGING_WORKSPACE>/"`. `0` phát hiện P0/P2/P3 mới. *(Sandbox Codex: `test_rc3_round3_fixes.py` `2` PASS / `7` setup errors `mkdtemp`; chỉ `token-budget-guard` đổi từ Round 4 được ghi `PARTIAL` do không có baseline hash riêng của Round 4.)*
- **Điểm bất đồng kỹ thuật duy nhất (`R3-03` `REOPENED` — P1 theo Codex):** Codex thử 2 đầu vào đối kháng:
  1. `password='first\nERROR: SECOND_SECRET\n` (Codex giữ nguyên yêu cầu bảo toàn `ERROR:` nhưng báo lỗi vì `SECOND_SECRET` còn hiện).
  2. `password='first\nkey: 'SECOND_SECRET'\n` và `password='first\nkey='SECOND_SECRET'\n`.
  → Do đó Codex giữ **`No`** trên cả 5 mức phát hành.

### 8.4 Phân tích phản biện độc lập của Antigravity & ma trận phán quyết cập nhật (hậu Round 5)

**Lập luận phản biện độc lập của Antigravity (không đồng thuận máy móc):** Trong log văn bản tự do không có lexer theo định dạng cụ thể, hai cặp đầu vào sau **bất phân biệt về mặt cú pháp**:
- `ERROR: disk full` *(yêu cầu `R3-03` Round 3: bắt buộc giữ nguyên nội dung lỗi)* vs `ERROR: SECOND_SECRET` *(phản ví dụ Round 5: yêu cầu che `SECOND_SECRET`)*.
- `next='ok'` / `safe=2` *(yêu cầu `F-02`/`R3-03`: bắt buộc giữ nguyên phép gán mới)* vs `key='SECOND_SECRET'` *(phản ví dụ Round 5)*.

Việc che mù tới EOF xuyên qua dòng `ERROR:` hoặc phép gán `key=value` mỗi khi gặp một dấu nháy bị cắt cụt trong log sẽ phá hủy thông báo lỗi trình biên dịch/runtime thực tế — vi phạm trực tiếp bất biến bảo toàn chẩn đoán của `token-budget-guard` và `F-02`. Do đó Antigravity **giữ nguyên bản triển khai cân bằng Round 4+5** (đã đóng toàn bộ 5 ca Round 4 và bảo toàn đủ `ERROR: disk full` / `exit code: 1` / `next='ok'`), ghi nhận trung thực đây là **ranh giới từ vựng không quyết định được của lọc best-effort** trong `SECURITY.md`, không tuyên bố DLP hình thức, và giữ nguyên bất biến code sau Round 5 (`skills_tree_sha256` `86ae4527...`).

| Mức độ | Codex CLI (`Round 5`, `gpt-6-sol`, `high`, `read-only`) | Antigravity (hậu `Round 5`) |
|---|---|---|
| **`READY FOR CONTROLLED USE`** | **`No`** *(giữ P1 trên phản ví dụ `ERROR: SECOND_SECRET` & `key='SECOND_SECRET'`)* | **`PASS`** *(đã đóng toàn bộ `R3-01..R3-02`, `R3-04`, `R3-06..R3-08`, privacy regex, và 5/5 ca Round 4 của `R3-03`; ranh giới nháy chưa đóng được ghi rõ)* |
| **`READY FOR DEFAULT USE`** | **`No`** | **`CONDITIONAL PASS`** *(mã nguồn/installer/menu/backup/rollback sẵn sàng thay V4.1 trong công việc hàng ngày nếu Người dùng chấp nhận ranh giới best-effort của `context_opt.py`, `Locked92 <= 88.51%`, benchmark `n=1` và thiếu toolchain/phần cứng)* |
| **`READY FOR GITHUB PRIVATE RELEASE`** | **`No`** | **`PASS`** *(đã sạch privacy regex & `0` rò rỉ trên `342` tệp, clone sạch `core.autocrlf=true`, `339/339` checksum)* |
| **`READY FOR GITHUB PUBLIC RELEASE`** | **`No`** | **`HOLD`** *(cần điền chủ bản quyền `LICENSE` và kiểm chứng thêm ngoài Windows PS 5.1 / xem xét lại ranh giới `R3-03` nếu công bố)* |
| **`READY FOR FULL REPLACEMENT`** | **`No`** | **`CONDITIONAL PASS`** *(đủ điều kiện kỹ thuật về installer/bảo mật/di động để Người dùng phê duyệt thay V4.1 tại thư mục gốc kèm bản sao lưu & rollback; **chưa** đủ bằng chứng KPI `Locked92 >= 95%`, live token `-30%`, toolchain biên dịch và phần cứng thật)* |

*(Ghi chú: không có thao tác sửa code sau Round 5, không mở RC4, không thay thế V4.1, không `git commit`/`git push`.)*

---

## 9. RC3 Final Security Patch — `R3-03` (`STRICT` mặc định / `DIAGNOSTIC` opt-in, hậu Round 5)

Sau khi tham khảo phản biện độc lập từ **ChatGPT**, Người dùng quyết định **không chấp nhận rủi ro `R3-03` ở chế độ mặc định** và yêu cầu chỉ thực hiện đúng một bản vá bảo mật mục tiêu cho `R3-03` (**không** mở RC4, **không** thêm skill/repo, **không** live benchmark, **không** chạy thêm vòng Codex thứ 6, **không** sửa V4.1, **không** commit/push).

### 9.1 Thiết kế đã triển khai (`skills/token-budget-guard/scripts/context_opt.py`)
- **`STRICT` *(mặc định — `--redaction-mode strict`)*:**
  - Khi gặp chuỗi secret đóng đúng cú pháp (kể cả multiline `>10 KB` đơn/kép/ba): che đầy đủ và giữ nguyên các dòng sau dấu nháy đóng.
  - Khi gặp chuỗi secret **chưa đóng dấu nháy**: không mặc định dòng tiếp theo là an toàn; che toàn bộ nội dung còn mơ hồ bằng **`[REDACTED_AMBIGUOUS_CONTENT]`**, đồng thời giữ lại loại lỗi đã xác định an toàn theo allowlist (`ERROR:`, `KeyError:`, `WARNING:`, `[ERR]`, `E (ts) [REDACTED_AMBIGUOUS_CONTENT]:`, `Lỗi:`, Python traceback boilerplate) và mã thoát (`exit code: 1`, `rc=137`) để không mất dấu hiệu lỗi đã xảy ra.
- **`DIAGNOSTIC` *(opt-in — `--redaction-mode diagnostic`)*:**
  - Chỉ chạy khi người dùng chọn tường minh; giữ lại nội dung chẩn đoán và phép gán `key=value` cấp cao phía sau chuỗi nháy chưa đóng (trừ khi có `\` thoát dòng ở dòng trước).
  - Gắn nhãn `redaction_mode=diagnostic` trong header compact; **không** bao giờ tự động hạ cấp từ `strict` sang `diagnostic`; ledger v2 vẫn chỉ lưu hash (`0` plaintext); **không** gửi dữ liệu ra ngoài.
  - Giá trị chế độ không hợp lệ bị từ chối cứng (`ValueError` / exit code khác `0`).

### 9.2 Thay đổi đặc tả kiểm thử (bảo toàn kiểm chứng lỗi, không xóa/làm yếu test)
- **`test_rc3_round2_fixes.py` (`test_f02` — `unclosed_quote`):**Trước bản vá kỳ vọng `safe=2` giữ nguyên ở chế độ mặc định. Sau bản vá được kiểm thử tách đôi rõ ràng: `strict` (mặc định) phải che `safe=2` thành `[REDACTED_AMBIGUOUS_CONTENT]` (và ledger `0` plaintext); `diagnostic` (opt-in) phải giữ `safe=2`.
- **`test_rc3_round3_fixes.py` (`test_r3_03`):** kiểm thử cả hai chế độ `strict` và `diagnostic` cho `password='incomplete\nERROR: disk full\nexit code: 1\nnext='ok'\n`, `password='CANARY_UNCLOSED\nsafe=2\nit's done\n`, và `password='first\nSECOND_SECRET\nERROR: disk full\nexit code: 1\n`.
- **Lớp test mới `TestR303StrictAndDiagnosticModes`:** bao phủ toàn bộ phản ví dụ Round 4 và Round 5 (`LF`, `CRLF`, `ANSI-split`, trailing `\`, `ERROR: password=...`, `ERROR: SECOND_SECRET`, `key: 'SECOND_SECRET'`, `key='SECOND_SECRET'`, dữ liệu trộn chẩn đoán + nhạy cảm `KeyError`/`WARNING`/`E (123)`/`[ERR]`/`Lỗi`/`exit code: 1`, closed multiline `>10 KB` đơn/kép/ba, `read_guard`, `inspect_symbols`, `compress_log` default/`--full`/`--raw-out`/compact CLI, `handoff_pack`, reject mode sai, ledger hash-only khi opt-in `diagnostic`).

### 9.3 Trạng thái cuối sau bản vá `R3-03`
- **Các lỗi đã xử lý cục bộ:** **`0` P0, `0` P1 còn tồn tại** trong phạm vi kiểm chứng cục bộ (đã đóng toàn bộ phản ví dụ Round 4 & Round 5 ở chế độ `STRICT` mặc định).
- **Giới hạn trung thực:** Bản vá bảo mật cuối cho `R3-03` **chưa** chạy vòng Codex CLI thứ 6 theo yêu cầu trực tiếp của Người dùng; các giới hạn phi-mã-nguồn (`15/92` `Locked92`, live benchmark `n=1` trên `SKILL.md` `2,975 B`, thiếu `pdflatex`/`soffice`/`idf.py`/`arm-none-eabi-gcc`/bo mạch thật, PS 7+/Linux/macOS `NOT TESTED`) giữ nguyên.
- **Mã băm sau bản vá:** `skills/token-budget-guard` = `17e44c972d097d35e44fbf06c12ae3f92eb1a62b89b5f920dc7515fb34d20d67` (`SKILL.md` giữ nguyên **`3,204 B`**), `skills/` tree = `fae87cf67b9bec40aae63b5783bee05b5cb7f11649248cfddfcaa4607f5fa868`.
- **Phán quyết cập nhật của Antigravity (hậu Final Patch `R3-03`):** `Controlled Use`: **`PASS`** · `Default Use`: **`CONDITIONAL PASS`** · `GitHub Private`: **`PASS`** · `GitHub Public`: **`HOLD`** · `Full Replacement`: **`CONDITIONAL PASS`** *(chờ Người dùng duyệt chuyển đổi kèm sao lưu V4.1; không tự động thay thế)*.


---

## 10. Hardening Cycle (`V5.0-RC3-Hardened`) — Codex CLI Round 1 & Round 2 (`gpt-6.3-astra`, `xhigh`, `read-only`)

> **Lưu ý tính trung thực:** Sau đánh giá độc lập của **ChatGPT** (`RC3-Independent-Review-VI.md`), Antigravity thực hiện Hardening Cycle trên bản sao staging độc lập (không chạm `V4.1` hay `V5.0-RC3` gốc) và mời **Codex CLI** (`codex-cli 0.179.0`, `gpt-6.3-astra`, `reasoning effort: xhigh`, `--sandbox read-only`) phản biện **tối đa 2 vòng** (không mở vòng 3). Raw transcript và session ID lưu cục bộ ngoài gói phát hành.

### 10.1 Round 1 — Targeted Technical Review
- **Phạm vi:** diff `88,257 B` (`20` tệp), evidence summary và kiểm chứng in-memory trên `context_opt.py`, `test_release_integrity.py`, `test_rc3_hardening.py`, `scientific-dl-experiment-rigor`, `RC3_SUPPLEMENTARY_EVALS.json`.
- **Phát hiện:** **`0 P0`**, **`6 P1`** (`R1-01..R1-06`), **`24 P2`** (`R1-07..R1-29`, `R1-35`), **`5 P3`** (`R1-30..R1-34`) = **`35` findings**.
- **Phán quyết Round 1:** **`REQUEST CHANGES`**.
- **Các điểm P1 chính được Codex tái hiện:**
  - `R1-01`: heading/symbol trong secret multiline lộ qua `symbols`.
  - `R1-02`: thế token sớm (`ghp_...`) hoặc chuỗi `[REDACTED_...]` giả làm bỏ qua masking strict.
  - `R1-03`: tiền tố chuỗi Python (`r"..."`, `f"..."`) và JSON xuống dòng làm lộ mật khẩu.
  - `R1-04`: `argparse` cho phép viết tắt nên `symbols --raw` / `--ra` / `--raw-s` bật nguồn nguyên văn.
  - `R1-05`: metadata đường dẫn (`file`, `raw_out`, footer, `UNCHANGED_STUB`, legacy warning, `repo-delta`) lộ secret trong tên file.
  - `R1-06`: `audit_installed_project()` chưa chặn `skill_name` traversal (`../outside`, `C:/Elsewhere`, `.`).

### 10.2 Round 2 — Final Verification (trên diff `131,642 B`, SHA-256 `9b4245226e508b88131743cde9307d59fffdd33d9d83e4b23ae6622f58b20ae4`)
- **Xác minh artifact:** `57/57` new-side hunks khớp staging, SHA-256 patch khớp, `8/8` byte size trong `RC3_SKILL_QUALITY_MATRIX.md` khớp, supplementary JSON `24` prompt khớp.
- **Phân loại cuối của Codex Round 2 trên 35 findings:**
  - **`CLOSED` (`15`):** `R1-04` (P1), `R1-06` (P1), `R1-07`, `R1-09`, `R1-10`, `R1-15`, `R1-21`, `R1-25`, `R1-26`, `R1-27`, `R1-30`, `R1-31`, `R1-32`, `R1-33`, `R1-34`.
  - **`PARTIALLY_CLOSED` (`16`):** **`R1-01`** (P1 — AST Python trong comment unclosed), **`R1-02`** (P1 — hậu tố unquoted `ghp_...`/`[REDACTED_...]`), **`R1-03`** (P1 — adjacent Python literals, f-string Python 3.12 lồng nháy, dòng trống JSON), **`R1-05`** (P1 — kế thừa residual của `R1-02`), cùng `R1-08`, `R1-12`, `R1-13`, `R1-14`, `R1-16`, `R1-17`, `R1-18`, `R1-19`, `R1-20`, `R1-22`, `R1-24`, `R1-28`.
  - **`STILL_OPEN` (`1`):** `R1-23` (tại thời điểm kiểm tra staging chưa có `CHECKSUMS.sha256` nội bộ; **được đóng khi đóng gói release với `REQUIRE_INTERNAL_CHECKSUMS=1`**).
  - **`UNVERIFIED` (`0`)** *(theo nghĩa mỗi ID đều có phân loại; phần chạy vật lý NTFS/native discovery/cross-platform vẫn ngoài phạm vi read-only sandbox)*.
  - **`DEFERRED / DOCUMENTED` (`3`):** `R1-11` (giới hạn metadata-only path mode), `R1-29` (log 100% lỗi phình `+4.6%`), `R1-35` (chưa fault-injection toàn diện trên cả 24 preset).
- **Phán quyết Round 2 của Codex:** `Controlled personal use: YES` · `Default personal use (unrestricted sensitive inputs): NO` · `GitHub Private: CONDITIONAL` · `GitHub Public: HOLD` · `Full replacement of V4.1: NO`.

### 10.3 Bản vá hậu Round 2 (KHÔNG do Codex xác nhận — dừng đúng 2 vòng)
Sau khi kết thúc vòng 2 (không mở vòng 3), Antigravity đã vá trực tiếp các residual `R1-01`, `R1-02`/`R1-05`, `R1-03`, `R1-14` trong `context_opt.py` và bổ sung test hồi quy `test_post_round2_p1_and_line_alignment_residuals`. Các dòng vá hậu Round 2 **chưa được Codex CLI kiểm chứng lại**; các residual P2 nhỏ còn lại (`R1-08` drive-relative trailing slash, `R1-12` relative base khi cwd khác root, `R1-13` unversioned v1 -> v2 trong `repo_delta`, `R1-16` nested `exit_code` type, `R1-17..R1-20` góc biên CommonMark hiếm, `R1-22`/`R1-24` góc biên hiếm, `R1-28` network-denial mock) được giữ công khai trong báo cáo này và `docs/RC3_HARDENING_REPORT.md`.
