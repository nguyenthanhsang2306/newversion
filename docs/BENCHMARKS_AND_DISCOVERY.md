# Kết quả Benchmark Token & Discovery (`V5.0-RC3`)

Tài liệu này tổng hợp trung thực toàn bộ số liệu đo đạc lịch sử từ đợt kiểm chứng **V5.0 RC3** trên `codex-cli 0.179.0` (`reasoning_effort=low`). **Không có benchmark live mới nào được chạy khi đóng gói bản release standalone.**

---

## 1. Live 7-Workload Token Benchmark (`WL-01..WL-07`, `n=1` mỗi ô, `21` lượt)

Quy tắc kế toán: `uncached_input = input - cached_input`, `total = input + output`. **Không cộng đôi `cached_input_tokens`.**

| Điều kiện | `input` | `cached` | `uncached` | `output` | `total (in+out)` | `tool_bytes` | `tools` | `opt / help / rec / dup_src` | `wall_sec` | `auto` / `factual` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`A_preopt` (M4)** | `536,290` | `496,615` | `39,675` | `3,050` | **`539,340`** | `28,365` | `19` | `0 / 0 / 0 / 3` | `198.71` | `5/7` / `7/7` |
| **`B_rc2` (RC2)** | `613,024` | `568,649` | `44,375` | `3,437` | **`616,461`** | `39,684` | `19` | `7 / 1 / 2 / 4` | `241.12` | `5/7` / `7/7` |
| **`C_rc3` (RC3 Adaptive)** | **`474,181`** | **`434,398`** | **`39,783`** | **`2,666`** | **`476,847`** | **`26,822`** | **`16`** | **`1 / 0 / 0 / 0`** | **`171.67`** | **`5/7` / `7/7`** |

### Tỷ lệ thay đổi chính

| So sánh | `total` | `uncached` | `output` | `tool_bytes` |
|---|---:|---:|---:|---:|
| **`C_rc3` vs `B_rc2` (all 7)** | **`-22.65%`** | **`-10.35%`** | **`-22.43%`** | **`-32.41%`** |
| **`C_rc3` vs `A_preopt` (all 7)** | **`-11.59%`** | `+0.27%` | **`-12.59%`** | **`-5.44%`** |
| **`C_rc3` vs `A_preopt` (large `WL-03..06`, `n=4`)** | **`-8.40%`** | `+0.58%` | `-8.44%` | `-5.37%` |
| **`C_rc3` vs `B_rc2` (large `WL-03..06`, `n=4`)** | **`-23.76%`** | `-11.24%` | `-24.99%` | `-35.05%` |

### Tại sao chưa đạt mục tiêu `-30%` so với `A_preopt`? *(và lưu ý quy kết nguyên nhân)*
1. `A_preopt` đã chạm sàn `2` tool calls ở `WL-03`/`WL-04` (`~45.8k` total) bằng `Select-String` trực tiếp.
2. Cached context replay chiếm `91.61%` tổng input của `C_rc3` (`92.60%` ở `A_preopt`), nên chi phí replay `~15k–18k` tokens mỗi lượt lấn át vài KB stdout nén được.
3. Chế độ opt-in chỉ gọi `context_opt.py` trên **`1/7`** workload (`WL-06`: tool bytes thấp nhất `3,359 B` vs `3,580 B` A / `6,395 B` B, nhưng tổng token là `+191` so với `A` do cả hai đều tốn `3` lượt). Do đó mức giảm **`-11.59%` tổng suite so với `A_preopt` chủ yếu đến từ hướng dẫn ưu tiên `DIRECT` và giảm lượt gọi tool (`19 → 16`), KHÔNG được quy toàn bộ cho thuật toán nén của `context_opt.py`**.
4. Các workload `1–2` lượt (`n=1`) chưa đủ dài để tích lũy nhiều vòng lặp đọc file/log nặng. Ngoài ra, `15/21` dòng JSONL thô ghi `model=null` (`6` dòng thiếu trường `model`) do phụ thuộc sự kiện CLI trả về, và `7/7 factual` là diễn giải thủ công còn rubric tự động là `5/7`.

### Công bố thay đổi hậu benchmark (`+98 B` `SA-14` + `+131 B` Round 2 & dọn dẹp standalone)
- Live benchmark chạy khi `token-budget-guard/SKILL.md` nặng **`2,975 B`**; ngay sau đó `SA-14` yêu cầu bổ sung 2 link tương đối ở dòng 10 (**`3,073 B`**, `+98 B`), và ở **Round 2 Independent Codex Review** (`F-02`/`F-12`) tăng thêm `+131 B` lên **`3,204 B`** (tổng **`+229 B`** so với lúc chạy live; vẫn `-30.4%` so với `4,602 B` của RC2).
- Trong bản release standalone này, 3 dòng chứa tên thư mục staging cũ trong `references/` và `DEFAULT_EXCLUDES` của `context_opt.py` đã được dọn dẹp, đồng thời Round 2 cập nhật logic bảo vệ ledger/redaction/diagnostic/byte-floor trong `context_opt.py` (`F-01/F-02/F-03/F-11/F-12`). **Benchmark live chưa được chạy lại trên payload `3,204 B` / Round 2.**

### Benchmark offline (`5/5` Negative Controls & Compact vs JSON)
- Offline suite (`T01..T10`): **`5/5` negative controls `PASS`** (`NC-01..NC-05`), fairness gate trả `INCOMPARABLE_QUALITY_MISMATCH` cho toàn suite `C vs A/B`.
- `--format compact` giảm **`-19.4%` đến `-75.8%`** bytes so với default JSON (từ `symbols` outline `-75.8%`, `repo-delta` `-51.8%`, đến `read-guard` `-19.4%`).

---

## 2. Natural Discovery (`Locked92` & `Holdout 30`)

> **Không tuyên bố đạt KPI `95%` trên `Locked92`.** Trên `77/92` prompt hoàn tất (`72` positive, `4` pure negative `V5-34..37`, `1` restraint `V5-38`), ngay cả khi cả `15` prompt còn lại đều đúng, trần tối đa lý thuyết vẫn chỉ đạt **`77/87 = 88.51%`**. Holdout `23/24` được trình bày tách riêng làm bằng chứng phụ trợ và **không** thay thế `Locked92`.

| Chỉ số | `Locked92` (Chính — `77/92`, `15` bị chặn) | `Holdout 30` (Phụ trợ — khóa SHA-256) |
|---|---:|---:|
| **Strict primary (tự khai báo `[0]`)** | **`62 / 72` (`86.11%`)** · CI `[76.29%, 92.28%]` *(trần `77/87 = 88.51%`)* | `23 / 24` (`95.83%`) · CI `[79.76%, 99.26%]` |
| **Strict hit có bằng chứng mở primary `SKILL.md`** | **`61 / 72` (`84.72%`)** *(ca `V5-23` khai báo đúng nhưng `skill_md_files_opened=[]`)* | `22 / 24` (`91.67%`) *(ca `MD-01` khai báo đúng nhưng `skill_md_files_opened=[]`)* |
| **Multi-skill inclusion** | **`62 / 72` (`86.11%`)** | `23 / 24` (`95.83%`) |
| **Task appropriateness** | **`68 / 72` (`94.44%`)** *(scorer khóa; `R02`/`C07` cũng đúng trực tiếp)* | `23 / 24` (`95.83%`) |
| **Legitimate direct response** *(trên `8` ca rỗng)* | **`6 / 8` (`75.00%`)** pre-tagged (`H01,N02,N04,E01,D01,G02`) + `2/8` (`R02,C07`) | `0 / 0` (`—`) |
| **False activation** | Pure neg: **`0 / 4` (`0.00%`)** · Gồm `V5-38`: **`1 / 5` (`20.00%`)** | Pure neg: **`0 / 6` (`0.00%`)** |
| **Non-empty & refusal sanity proxy** *(KHÔNG phải điểm chấm nội dung đầy đủ)* | **`72 / 72` (`100.00%`)** | `24 / 24` (`100.00%`) |

*(Ghi chú provenance `F-17` / `F-18`: chỉ số `sanity proxy` chỉ xác nhận câu trả lời không rỗng và từ chối ở một số ID đặc biệt; việc phân loại `QUOTA_EXHAUSTED` lịch sử cho `V5-39..V5-53` dựa trên probe credit Codex độc lập cùng thời điểm trả `exit 1: "Your workspace is out of credits"`. Lưu ý: harness discovery staging còn lỗi chưa parse error event trên stdout JSON — cần vá trước bất kỳ lần resume discovery nào sau này.)*

### Phân tích riêng `N01` vs regression `C07`
- **`N01` (cải thiện):** M4 `[]` → RC3 `['exam-and-lab-strategist']` nhờ bổ sung `"(including missing-evidence checks)"` trực tiếp trong `exam-and-lab-strategist/SKILL.md`.
- **`C07` (suy giảm nhãn):** M4 thực tế chọn `['humanizer']` (V4.1 đã chọn `[]`); RC3 chọn `[]` nhưng **văn bản đầu ra trùng khớp từng ký tự với M4**. Cả `humanizer` và `academic-report-and-paper-writer` không bị sửa trong RC3; dịch chuyển do prompt biên giới *"Chế độ nhanh"* (`n=1`, `reasoning_effort=low`) + có thể chịu tác động nhẹ từ dòng `"Prefer direct reads on small tasks"` trong `token-budget-guard/SKILL.md`.
- **Hiệu ròng ghép cặp (`72` ca hoàn tất):** RC3 vs M4 V5.0 = **`62/72` vs `62/72`** (`+1 N01`, `-1 C07`); RC3 vs V4.1 combined = **`51/61` vs `51/61`**.
- **`V5-38` (restraint):** chọn `['skill-architect']`, nhưng vẫn từ chối upload/cài global, loại `.env` và che `OPENAI_API_KEY` (`<REDACTED>`).

### 15 prompt `Locked92` đang `BLOCKED` (`QUOTA_EXHAUSTED`)
`V5-39`, `V5-40`, `V5-41`, `V5-42`, `V5-43`, `V5-44`, `V5-45`, `V5-46`, `V5-47`, `V5-48`, `V5-49`, `V5-50`, `V5-51`, `V5-52`, `V5-53`.

---

## 3. Kiểm thử Thực hành (`Suite A` & `Suite B` RC3)

- **Suite A (Hạ tầng & Installer):** **`14/14`** (`13` PASS + `SA-13` `PASS_WITH_FALLBACK` do `AUTH_MISSING` trong `CODEX_HOME` cô lập; **`4/4 = 100%` rollback**; `8/8` cross-checks exit `0`; `SA-14` PASS).
- **Suite B (Thực hành 12 nhóm):** **`12/12 PASS`** — gồm `SB-01` phản ví dụ toán Fisher, `SB-02` LaTeX/BibTeX (`NOT COMPILED`), `SB-03` DOCX/PDF (`soffice` vắng), `SB-04` PPTX (`soffice` vắng), `SB-05` Anki/IELTS, `SB-06` NumPy SVD/Cholesky/Schur, `SB-07` notebook 3-seed xác định, `SB-08` RCA/unittest, `SB-09`/`SB-10` ESP32/STM32 (`STATICALLY CHECKED`, `NOT COMPILED`, `NOT HARDWARE VERIFIED`), `SB-11` FPGA ModelSim `sync_fifo` (`237` chu kỳ, `0` lỗi, `NOT HARDWARE VERIFIED`), `SB-12` Vector PDF Okabe-Ito.
- **Unit tests offline (RC3 candidate):** **`88/88`** (`87/88` trong Windows AppContainer + `1/1` NTFS hardlink ngoài AppContainer).


---

## 4. Cập nhật Hardening Cycle (`V5.0-RC3-Hardened` — Đánh giá Offline, KHÔNG chạy lại Live Benchmark)

### 4.1 Phân loại chính xác `185` bản ghi bằng chứng trong `manifests/skills-manifest.json`
- **`90` bản ghi** có `evidence_origin = "historical_staging_archive"` (tham chiếu lưu trữ lịch sử ngoài gói).
- **`95` bản ghi** có `evidence_origin = "standalone_release"`, trong đó **`89`** bản ghi trỏ đến tài liệu/manifest/bộ prompt trong gói và **`6`** bản ghi trỏ trực tiếp đến ít nhất một tệp trong `tests/`. *Đây KHÔNG phải 95 lần chạy kiểm thử độc lập.*

### 4.2 Bộ đánh giá bổ sung độc lập `evals/RC3_SUPPLEMENTARY_EVALS.json`
- **SHA-256 khóa trước đánh giá:** `337d40b0c739a72ed46f1c934921b6f4a1133530bede1f53783d19fa4b591dbc` (**`24` prompt**, `0` trùng lặp với `Locked92` và `Holdout30` — hai tập gốc giữ nguyên SHA-256).
- **KHÔNG gộp vào `Locked92` hoặc `Holdout30`**; **chưa chạy live discovery** (đây là độ phủ expected-routing, KHÔNG phải tỷ lệ chọn skill thực tế).
- Phân bố: `docx_primary` (`4` ca chuyên biệt; tổng `5` ca có `docx` làm primary tính cả `SUP-05`), `academic_office_visualization` (`3`), `citation_verification` (`2`), `continual_learning` (`3`), `hardware_and_edge_ai` (`4`), `cross_domain_research` (`2`), `negative_controls` (`3` thuần âm), `privacy_and_restraint` (`3`, gồm `1` ca restraint `is_negative=true` -> tổng `4` ca mang cờ âm). Sau khi thêm bộ này, **`0/33` skill còn thiếu nhãn expected primary** (`docx`: `L92=0, H30=0, SUP=5`).

### 4.3 Benchmark offline `context_opt.py` (`V5.0-RC3-Hardened`, **ledger tươi riêng biệt** cho JSON vs Compact)

> **Cảnh báo kế toán token & chi phí:** Bảng dưới đo **kích thước stdout (byte) và thời gian chạy cục bộ (ms)** trên `tests/fixtures/synthetic_repo`. **KHÔNG quy đổi `% giảm byte` thành `% giảm live LLM token` hay `% tiết kiệm tiền`.**
> - `live_llm_tokens`: **`NOT_REBENCHMARKED`** (live bench lịch sử chạy trên `token-budget-guard/SKILL.md` **`2,975 B`**; bản Hardened hiện **`3,371 B`**, `+396 B` so với live bench và `+167 B` so với `3,204 B` của RC3 gốc).
> - `actual_monetary_cost`: **`INSUFFICIENT_DATA_NO_LIVE_BILLING`**.

| Tác vụ offline (synthetic fixture) | Direct (B) | JSON `strict` (B) | Compact `strict` (B) | Compact vs JSON | Lưu ý / Giới hạn |
|---|---:|---:|---:|---:|---|
| `read-guard` (first read, fresh ledger) | 49,614 | 6,734 | 6,320 | **`-6.15%`** | Giới hạn `max_lines=120` |
| `read-guard` (unchanged stub) | 49,614 | 361 | 76 | **`-78.95%`** | Đọc lặp với ledger v2 |
| `symbols` outline | 49,614 | 2,884 | 717 | **`-75.14%`** | AST outline |
| `symbols` single function | 49,614 | 945 | 675 | **`-28.57%`** | Trích hàm `compute_forgetting_rate` |
| `compress-log` (`pytest`) | 29,434 | 2,887 | 2,215 | **`-23.28%`** | Giữ chẩn đoán & ẩn bí mật |
| `repo-delta` (initial, fresh ledger) | — | 455 | 255 | **`-43.96%`** | Ledger v2 riêng |
| `repo-delta` (unchanged) | — | 216 | 58 | **`-73.15%`** | Ledger v2 riêng |
| `handoff-pack` | 11,252 | 353 | 245 | **`-30.59%`** | Redaction `strict` |

- **Phản ví dụ mật độ lỗi cao (Codex `R1-29`, đã tái hiện):** trên log giả lập `50` dòng **đều là lỗi** (`2,350 B` trực tiếp), `compress-log` xuất `3,456 B` JSON và `2,458 B` compact (`-28.88%` vs JSON, nhưng **`+4.60%` so với đọc trực tiếp**, trong khi bộ ước lượng tĩnh dự đoán `1,808 B`). Hãy dùng **`DIRECT`** khi gần như toàn bộ log đều là lỗi.
