# Ma trận Đánh giá Chất lượng Toàn bộ 33 Skills (`RC3_SKILL_QUALITY_MATRIX.md`)

Đánh giá nội dung thực tế (không chỉ kiểm tra tồn tại file hay YAML) trên toàn bộ **33 skill** của **`V5.0-RC3-Hardened`**, theo 12 tiêu chí bắt buộc. Ký hiệu: **Tốt** (đầy đủ rõ ràng), **Đạt** (đủ dùng, có lưu ý nhỏ), **Lưu ý** (giới hạn đã biết của skill bên thứ ba giữ nguyên để bảo toàn Apache-2.0 parity).

**Chú thích 12 tiêu chí:** `1. Trigger` · `2. Phạm vi` · `3. Negative trigger` · `4. Quy trình` · `5. Kiểm tra đầu ra` · `6. Thiếu dữ liệu` · `7. Chống bịa đặt` · `8. Bảo vệ dữ liệu` · `9. Đúng chuyên môn` · `10. Tái sử dụng` · `11. Chi phí context` · `12. Trùng lặp`.

## 1. Bảng đánh giá 33 Skills

| Skill | Nhóm | `SKILL.md` (B) | Nguồn | 1-Trigger | 2-Phạm vi | 3-Neg | 4-Quy trình | 5-Kiểm tra | 6-Thiếu DL | 7-Chống bịa | 8-Bảo mật | 9-Chuyên môn | 10-Tái dùng | 11-Context | 12-Trùng lặp | Sửa đổi ở bản Hardened / Ghi chú |
|---|---|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `scientific-research-methodology` | Research | 3,999 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (phân biệt rõ Observation/Hypothesis/Estimand, cấm gửi ý tưởng kín). |
| `sota-radar-researcher` | Research | 4,062 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (chặn HTTP-200 trap, cổng privacy trước khi truy vấn ngoài). |
| `paper-dissector-reproducer` | Research | 3,373 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (`[Reported]` vs `[Inferred]`, đọc appendix trước khi kết luận). |
| `academic-peer-review` | Research | 3,621 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (bảo mật bản thảo cục bộ, không xếp hạng cá nhân). |
| `citation-verification` | Research | 4,304 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (notice-to-article retraction check, cấm bịa BibTeX từ trí nhớ). |
| `scientific-visualization` | Research | 3,438 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (zero baseline, Okabe-Ito, render kiểm tra file đầu ra). |
| `academic-report-and-paper-writer` | Paper/Report | 4,122 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (Fact-Lock Ledger, ưu tiên rubric, lưu ý `soffice` vắng). |
| `latex-paper-workflow` | Paper/Report | 4,541 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Vừa | Thấp | Giữ nguyên (quy tắc cập nhật rule hội nghị, nhãn `NOT TESTED` nếu thiếu `pdflatex`). |
| `docx` | Paper/Report | 7,488 | 3P* | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Đạt | Tốt | Tốt | Tốt | Vừa | Thấp | Giữ nguyên upstream + patch bảo mật `accept_changes.py`/`soffice.py`. Cần thử LibreOffice thật; đã thêm `4` ca `SUP-01..04`. |
| `pdf` | Paper/Report | 8,058 | 3P | Tốt | Tốt | Đạt | Tốt | Đạt | Đạt | Đạt | Đạt | Tốt | Tốt | Vừa | Thấp | Giữ nguyên byte-for-byte Apache-2.0. Kiểm tra riêng font tiếng Việt/OCR khi dùng. |
| `pptx` | Paper/Report | 28,365 | 3P* | Tốt | Tốt | Đạt | Tốt | Tốt | Đạt | Đạt | Đạt | Tốt | Tốt | **Cao (28 KB)** | Thấp | Giữ nguyên upstream + patch `soffice.py`. Chi phí context cao — chỉ nạp qua preset `presentation` hoặc khi cần sửa `.pptx`. |
| `xlsx` | Paper/Report | 9,770 | 3P* | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Vừa | Thấp | Giữ nguyên upstream + patch `soffice.py`. Lưu ý `recalc.py` cần LibreOffice thật. |
| `technical-writing` | Paper/Report | 3,029 | 3P | Đạt | Đạt | **Lưu ý** | Đạt | **Lưu ý** | **Lưu ý** | **Lưu ý** | **Lưu ý** | Tốt | Tốt | Nhẹ | Trung bình | Giữ nguyên byte-for-byte Apache-2.0 (Mindrally). Chỉ nạp opt-in/`supporting`; kiểm chứng lệnh trong môi trường đích. |
| `internal-comms` | Paper/Report | 1,511 | 3P | Đạt | Đạt | **Lưu ý** | Đạt | **Lưu ý** | **Lưu ý** | **Lưu ý** | **Lưu ý** | Đạt | Đạt | Rất nhẹ | Thấp | Giữ nguyên byte-for-byte Apache-2.0 (Anthropic). Chỉ nạp khi làm 3P/newsletter/FAQ. |
| `humanizer` | Paper/Report | 2,935 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (bảo toàn công thức/số liệu/citation byte-for-byte). |
| `first-principles-tutor` | Education | 3,334 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (cổng Intent 5 chế độ, không giảng dài khi hỏi đáp án nhanh). |
| `exam-and-lab-strategist` | Education | 3,005 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (bám chặt đề/lab hiện tại, cấm bịa log Packet Tracer/IELTS). |
| `math-engineering-verification` | Education | 3,524 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (tách Proof vs Symbolic vs Numerical sanity vs Engineering). |
| `world-explorer-mental-models` | Education | 3,151 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Đạt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (`[Fact]`/`[Inference]`/`[Forecast]`, không dùng thay nguồn paper). |
| `scientific-dl-experiment-rigor` | AI/ML/CL | 4,841 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 5 / `CG-05` + Round 1 `R1-25..R1-27`, `R1-33`):** gỡ giả định adapter-only & `ln(C)`/`loss->0` cứng; thêm kiểm tra identity/multiplicity optimizer, zero-grad init (LoRA), immutable slices/buffers, ma trận sanity theo cấu hình, tách Oracle vs Deployable, cột `Protocol`/`Provenance`/`FWT`/`Raw Seeds`. |
| `computer-vision-workflow` | AI/ML/CL | 3,192 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** bổ sung guard giữ ảnh/video riêng tư cục bộ và gắn nhãn `NOT MEASURED`/`MISSING` cho latency/annotation chưa đo. |
| `analytics-data-analysis` | AI/ML/CL | 6,551 | 3P | Tốt | Đạt | **Lưu ý** | Tốt | Đạt | Đạt | Đạt | Đạt | Tốt | Tốt | Vừa | Thấp | Giữ nguyên byte-for-byte Apache-2.0 (Mindrally). Khi dùng cho ML, luôn ghép cùng `scientific-dl-experiment-rigor` để kiểm tra trùng mẫu train/test. |
| `plan-first-debugger` | SE | 3,568 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (quy tắc 3 lần sửa thất bại phải dừng, hard-stop pin/điện). |
| `git-branch-hygiene` | SE | 3,090 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (read-only mặc định, bảo vệ worktree và file chưa commit). |
| `software-engineering-workflow` | SE | 3,626 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (TDD Red-Green-Refactor, YAGNI, diff review). |
| `folder-scaffold-organizer` | SE | 3,039 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Đạt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (cô lập `.git/info/exclude`, không nhân bản thư mục dự án). |
| `skill-architect` | Meta | 3,561 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Đạt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | Giữ nguyên (đối chiếu skill sẵn có trước khi tạo mới, eval mù). |
| `token-budget-guard` | Meta | 3,371 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 2 / `CG-01`, `CG-02` + Round 1 `R1-01..R1-05`, `R1-07..R1-16`, `R1-34`):** tách `--format` khỏi redaction (`strict` che cả JSON và compact), thêm `--raw-source` opt-in (`allow_abbrev=False`), `--path-mode relative|basename|absolute`, quoted-before-token scan, Python prefixes, metadata path redaction, atomic sidecar write, handoff validation. |
| `esp32-firmware` | Hardware | 3,365 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** đồng bộ 6 mức bằng chứng phần cứng (`Assumption`, `Datasheet verified`, `Static analysis`, `Compiled`, `Simulated`, `Hardware verified`). |
| `stm32-firmware` | Hardware | 3,470 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** đồng bộ 6 mức bằng chứng phần cứng. |
| `rtl-systemverilog-mentor` | Hardware | 3,887 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** đồng bộ 6 mức bằng chứng phần cứng (không suy từ mô phỏng ra FPGA thật). |
| `embedded-bringup` | Hardware | 3,221 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** đồng bộ 6 mức bằng chứng phần cứng (giữ hard-stop pin/nguồn). |
| `sim-to-real-edge-ai` | Hardware | 3,433 | 1P | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Tốt | Nhẹ | Thấp | **ĐÃ SỬA (Phase 6):** đồng bộ 6 mức bằng chứng phần cứng (tách bit-parity vs task accuracy). |

*Chú thích:* `1P` = skill tự biên soạn/tinh chỉnh (`26` skill); `3P` = Apache-2.0 giữ nguyên byte-for-byte (`4` skill: `pdf`, `internal-comms`, `analytics-data-analysis`, `technical-writing`); `3P*` = Apache-2.0 kèm patch bảo mật LibreOffice (`3` skill: `docx`, `pptx`, `xlsx` từ `anthropics/skills`, có `LICENSE.txt` đi kèm toàn bộ `7/7` skill; không sửa đổi nội dung nào ở vòng hardening này so với RC3 Original).

## 2. Xác nhận tuân thủ 6 mức bằng chứng phần cứng

Cả `5/5` skill phần cứng (`esp32-firmware`, `stm32-firmware`, `rtl-systemverilog-mentor`, `embedded-bringup`, `sim-to-real-edge-ai`) hiện phân biệt đồng nhất:
`Assumption` · `Datasheet verified` · `Static analysis` · `Compiled` · `Simulated` · `Hardware verified`
và cấm tuyên bố đã chạy trên bo mạch thật khi chưa có phần cứng vật lý.

## 3. Phạm vi sửa đổi bảo thủ (không viết lại hàng loạt)

- **Đã sửa (8 skill):** `token-budget-guard`, `scientific-dl-experiment-rigor`, `computer-vision-workflow`, `esp32-firmware`, `stm32-firmware`, `rtl-systemverilog-mentor`, `embedded-bringup`, `sim-to-real-edge-ai`.
- **Giữ nguyên byte-for-byte (25 skill):** gồm toàn bộ `7/7` skill Apache-2.0 (`docx`, `pdf`, `pptx`, `xlsx`, `internal-comms`, `analytics-data-analysis`, `technical-writing`) và `18` skill first-party đang đạt chất lượng tốt.
- Không thêm skill mới, không clone repository mới.
