# Third-Party Notices & Attribution (`THIRD_PARTY_NOTICES.md`)

Tài liệu này liệt kê đầy đủ nguồn gốc, license và thông báo sửa đổi cho các thành phần bên thứ ba đi kèm **Personal AI Skills Library V5.1.1-Hardened** (`34` skills = `27` custom `MIT-Custom` + `7` Apache-2.0), cũng như phân biệt rõ nhóm repo **được phép phân phối**, **chỉ chưng cất khái niệm (clean-room)** và **chỉ tham khảo / bị loại trừ**.

---

## 1. Thành phần bên thứ ba ĐƯỢC PHÂN PHỐI trong release (`7/34` skills — Apache-2.0)

| Skill trong thư viện | Upstream Repo & Đường dẫn | Commit đã khóa | License | Trạng thái & Thông báo sửa đổi (Apache-2.0 §4(b)) |
|---|---|---|---|---|
| `skills/docx` | `https://github.com/anthropics/skills` (`skills/docx`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | **Apache-2.0** (`skills/docx/LICENSE.txt`) | **ĐÃ SỬA ĐỔI (`5.0.0-patched`):** `scripts/office/soffice.py` (`patches/soffice_hardening.patch`) và `scripts/accept_changes.py` (`patches/accept_changes_hardening.patch`) để cô lập profile LibreOffice tạm, stage đầu ra trước khi `os.replace` nguyên tử (Round 2 `F-07`), kiểm tra no-op/`mtime_ns`/SHA-256 và hậu điều kiện OOXML không còn tracked changes (Round 3 `R3-04`), và báo lỗi tường minh. |
| `skills/pdf` | `https://github.com/anthropics/skills` (`skills/pdf`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | **Apache-2.0** (`skills/pdf/LICENSE.txt`) | Nguyên bản chưa sửa đổi (`VERIFIED_UNMODIFIED`). |
| `skills/pptx` | `https://github.com/anthropics/skills` (`skills/pptx`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | **Apache-2.0** (`skills/pptx/LICENSE.txt`) | **ĐÃ SỬA ĐỔI (`5.0.0-patched`, cập nhật `V5.1-Hardened`):** `scripts/office/soffice.py` (`patches/soffice_hardening.patch`), và tinh gọn `SKILL.md` bằng cách tổ chức lại phần tổng quan và di chuyển hướng dẫn chi tiết/ví dụ từ `SKILL.md` sang `references/*.md` theo chuẩn progressive disclosure (giữ nguyên YAML frontmatter và nội dung kỹ thuật cốt lõi). |
| `skills/xlsx` | `https://github.com/anthropics/skills` (`skills/xlsx`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | **Apache-2.0** (`skills/xlsx/LICENSE.txt`) | **ĐÃ SỬA ĐỔI (`5.0.0-patched`):** `scripts/office/soffice.py` (`patches/soffice_hardening.patch`). |
| `skills/internal-comms` | `https://github.com/anthropics/skills` (`skills/internal-comms`) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | **Apache-2.0** (`skills/internal-comms/LICENSE.txt`) | Nguyên bản chưa sửa đổi (`VERIFIED_UNMODIFIED`). |
| `skills/analytics-data-analysis` | `https://github.com/Mindrally/skills` (`analytics-data-analysis`) | `7682ca77710e0971eab4e0ae5dddfa281aea0ba5` | **Apache-2.0** (`skills/analytics-data-analysis/LICENSE.txt`, SHA-256 `1eb85fc9...` từ root repo upstream) | Nội dung `SKILL.md` nguyên bản chưa sửa đổi (`VERIFIED_UNMODIFIED`); bổ sung bản sao `LICENSE.txt` Apache-2.0 vào thư mục skill ở bản đóng gói Round 2 (`F-16`) để tuân thủ §4(a) khi cài lẻ. |
| `skills/technical-writing` | `https://github.com/Mindrally/skills` (`technical-writing`) | `7682ca77710e0971eab4e0ae5dddfa281aea0ba5` | **Apache-2.0** (`skills/technical-writing/LICENSE.txt`, SHA-256 `1eb85fc9...` từ root repo upstream) | Nội dung `SKILL.md` nguyên bản chưa sửa đổi (`VERIFIED_UNMODIFIED`); bổ sung bản sao `LICENSE.txt` Apache-2.0 vào thư mục skill ở bản đóng gói Round 2 (`F-16`) để tuân thủ §4(a) khi cài lẻ. |

Đối chiếu SHA-256 chi tiết cho cả `7` skill: [manifests/third_party_audit.json](manifests/third_party_audit.json).

---

## 2. Nguồn chỉ chưng cất ý tưởng / quy trình (Permissive MIT / Apache-2.0 — viết lại độc lập)

Không sao chép nguyên văn script/companion server/hooks. Các nguyên lý kỹ thuật phổ quát (TDD, RCA 4 pha, PRISMA 2020, DAG học tập, kiểm thử RTL, KV-prefix immutability) được viết lại độc lập trong các skill `MIT-Custom`:

- `obra/superpowers` (`MIT`, `522986dabe`)
- `openai/skills` *(chỉ các thư mục `Apache-2.0` / `MIT`; loại trừ Figma)* (`49f948faa9`)
- `Orchestra-Research/AI-Research-SKILLs` (`MIT`, `773a52944b`)
- `K-Dense-AI/scientific-agent-skills` *(chỉ phần MIT/Apache-2.0/BSD-3-Clause; loại trừ bio/chem GPL/NC/Proprietary)* (`e4e38c1618`)
- `lowwwbank/anything-to-course` (`MIT`, `f11bbf2157`)
- `grantwilk/espressif-skills` (`MIT`, `7e910f2b01`)
- `lao-xian-a/stm32cubemx-cmake` (`MIT`, `30e94690f4`)
- `Eriemon/verilog-generator` *(chỉ phần skill Apache-2.0; loại trừ tuyệt đối `assets/offline/` GPL-2.0)* (`25bbb7c9e8`)
- `phamcuong21478/rtl-skills` (`Apache-2.0`, `1800fd191f`)
- `alexex1993/mcu-skills` (`MIT`, `816967f30a`)
- `jaxels1/token-guard` (`MIT`, `d0ebf28d18` — loại bỏ cờ bypass sandbox trong script bench gốc)

---

## 3. Nguồn KHÔNG phân phối / Chưa xác minh được license / Bị cách ly

**KHÔNG** có mã nguồn, tài liệu hay binary nào từ các repo sau được đóng gói trong bản release này:

- **Thiếu file `LICENSE` chính thức (`NO_LICENSE_FILE` / copyright default):** `adamlipecz/esp32-firmware-engineer-skill`, `Aidankong/embedded-development-skill`, `lijie-wansui/stm32-skills`, `QingquanYao/xilinx-skill` *(README ghi MIT nhưng không có file LICENSE — đã cách ly)*, `Kulaxyz/token-diet`, `doggy8088/codex-cli-token-efficiency-benchmark`.
- **Giấy phép hỗn hợp / source-available / thương mại / GPL:** `rtk-ai/rtk` (`Apache-2.0` + `BUSL-1.1`), `mksglu/context-mode` (`Elastic-2.0`), `jgravelle/jcodemunch-mcp` (`Dual-Use v1.3`), `openai/plugins` *(mixed/no root LICENSE)*, `vercel-labs/skills` *(CLI tool, không đóng gói)*.
- **Tích hợp tùy chọn:** `yamadashy/repomix` (`MIT`, `f1ce6d620a` — chỉ tham khảo trong [docs/OPTIONAL_INTEGRATIONS.md](docs/OPTIONAL_INTEGRATIONS.md), không đóng gói).

Xem bảng phân tích đầy đủ 25 repo tại [docs/UPSTREAM_AUDIT_SUMMARY.md](docs/UPSTREAM_AUDIT_SUMMARY.md) và commit lock tại [manifests/upstream-lock.json](manifests/upstream-lock.json).
