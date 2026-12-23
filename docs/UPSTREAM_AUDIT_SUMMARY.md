# Tổng hợp Audit 25 Repository Upstream (`UPSTREAM_AUDIT_SUMMARY.md`)

Toàn bộ **`25` repository** (`18` repo kiến thức + `7` repo tối ưu token) với **`1,432` tệp `SKILL.md` ngoài** đã được kiểm kê tĩnh ở chế độ chỉ đọc (không chạy script upstream, `core.symlinks=false`). Commit SHA đầy đủ xem tại [../manifests/upstream-lock.json](../manifests/upstream-lock.json).

---

## 1. Phân loại quyền phân phối trong bản release `V5.0-RC3`

| Nhóm | Repo | License xác minh | Mức sử dụng trong release |
|---|---|---|---|
| **Phân phối lại (Apache-2.0)** | `anthropics/skills` (`c82f95bc9d`) | Apache-2.0 *(có `LICENSE.txt` từng skill)* | Đóng gói `5` skill: `docx` *(patched)*, `pdf`, `pptx` *(patched)*, `xlsx` *(patched)*, `internal-comms`. |
| **Phân phối lại (Apache-2.0)** | `Mindrally/skills` (`7682ca7771`) | Apache-2.0 *(root `LICENSE`)* | Đóng gói `2` skill: `analytics-data-analysis`, `technical-writing`. |
| **Chưng cất ý tưởng clean-room (MIT / Apache-2.0)** | `obra/superpowers`, `openai/skills` *(bỏ Figma)*, `Orchestra-Research/AI-Research-SKILLs`, `K-Dense-AI/scientific-agent-skills` *(bỏ bio/chem GPL/NC/Proprietary)*, `lowwwbank/anything-to-course`, `grantwilk/espressif-skills`, `lao-xian-a/stm32cubemx-cmake`, `Eriemon/verilog-generator` *(bỏ `assets/offline/` GPL-2.0)*, `phamcuong21478/rtl-skills`, `alexex1993/mcu-skills`, `jaxels1/token-guard` | MIT / Apache-2.0 / BSD-3-Clause *(từng phần)* | Không copy script/hook/binary; chỉ chưng cất quy trình tổng quát viết lại thành `MIT-Custom`. |
| **Chỉ tham khảo / Tích hợp tùy chọn (KHÔNG đóng gói)** | `yamadashy/repomix` (`MIT`, 12 symlinks), `rtk-ai/rtk` (`Apache-2.0` + `BUSL-1.1`), `mksglu/context-mode` (`Elastic-2.0`), `jgravelle/jcodemunch-mcp` (`Dual-Use v1.3`), `vercel-labs/skills` (`MIT` CLI), `openai/plugins` *(mixed/no root license)* | Hỗn hợp / Source-available / Dual-Use / CLI | Xem [OPTIONAL_INTEGRATIONS.md](OPTIONAL_INTEGRATIONS.md); không đóng gói vào release. |
| **Chưa xác minh license / Cách ly (KHÔNG đóng gói)** | `adamlipecz/esp32-firmware-engineer-skill`, `Aidankong/embedded-development-skill`, `lijie-wansui/stm32-skills`, `QingquanYao/xilinx-skill` *(không có file LICENSE + `ssh-mcp` sudo)*, `Kulaxyz/token-diet`, `doggy8088/codex-cli-token-efficiency-benchmark` | **`NO_LICENSE_FILE`** *(copyright default)* | **Tuyệt đối không** sao chép mã nguồn, tài liệu hay binary. |

## 2. Rà soát rủi ro chính đã loại bỏ

- Loại trừ hoàn toàn `assets/offline/windows-x64-icarus/` (`GPL-2.0`) của `Eriemon/verilog-generator`.
- Loại trừ `12` symlink trong `yamadashy/repomix`.
- Từ chối các cờ nguy hiểm từng gặp trong repo ngoài (`--dangerously-bypass-approvals-and-sandbox`, `SANDBOX=danger-full-access`, `git reset --hard && git clean -fdx`, `curl | bash` cài global hook, trần `<= 10 tests/session`).
- Xác nhận **`0` symlink/junction** và **`0` repo lồng nhau** trong bản release `V5.0-RC3`.
