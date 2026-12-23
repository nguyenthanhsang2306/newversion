# Hướng dẫn Tích hợp Tùy chọn (`OPTIONAL_INTEGRATIONS.md`)

Các công cụ độc lập, CLI binary, hook và MCP server đã kiểm kê từ nhóm repo tối ưu token được giữ **hoàn toàn ngoài** gói mặc định của thư viện. Tài liệu này không tự động cài gói global, không đăng ký MCP server và không sửa `~/.codex/` hay `~/.gemini/`.

| Công cụ | Hình thức | Giấy phép | Lưu ý bảo mật / Quyền riêng tư | Khuyến nghị sử dụng |
|---|---|---|---|---|
| **`rtk`** (`rtk-ai/rtk`) | Rust CLI proxy + hooks | `Apache-2.0` *(CLI)* + `BUSL-1.1` *(`engine/`, `proxy/`)* | `rtk init -g` sửa hook global; cần tránh bản `BUSL-1.1` cho dịch vụ đa khách hàng thương mại | Chỉ dùng thủ công `rtk-oss` (Apache-2.0) theo từng lệnh nếu thực sự cần. |
| **`context-mode`** (`mksglu/context-mode`) | Node MCP server + hooks | `Elastic-2.0` *(không phải OSI)* | Auto-setup sửa hook/MCP và `~/.context-mode/*.db`; Hosted Gateway gửi phiên ra ngoài | Không bật Hosted Gateway trên dữ liệu nghiên cứu riêng tư. |
| **`token-guard`** (`jaxels1/token-guard`) | Python stdlib hook daemon | `MIT` | **Không chạy `scripts/live_codex_ab.py`** (chứa `--dangerously-bypass-approvals-and-sandbox`) | Các nguyên lý cốt lõi đã tích hợp sẵn trong `skills/token-budget-guard/scripts/context_opt.py`. |
| **`repomix`** (`yamadashy/repomix`) | Node CLI (`npx repomix --compress`) | `MIT` | Có `@secretlint/core`; repo git gốc chứa `12` symlinks | Hữu ích khi đóng gói thủ công một repo lạ (`core.symlinks=false` nếu clone). |
| **`jcodemunch-mcp`** (`jgravelle/jcodemunch-mcp`) | Python MCP (Tree-sitter) | `Dual-Use v1.3` *(cá nhân/học thuật miễn phí)* | Telemetry `share_savings` bật mặc định; sao chép mã nguồn vào `~/.code-index/` | Bắt buộc đặt `JCODEMUNCH_SHARE_SAVINGS=0` & `JCODEMUNCH_TELEMETRY_ENABLED=0` trước khi dùng. |
| **`token-diet`** (`Kulaxyz/token-diet`) | Bash installer + hook | `NO_LICENSE_FILE` | `curl \| bash` sửa global config; giới hạn `<= 10 tests/session` làm giảm độ chặt | **Không cài.** |
| **`codex-cli-token-efficiency-benchmark`** | Bash benchmark | `NO_LICENSE_FILE` | Mặc định `SANDBOX=danger-full-access` và `git reset --hard && git clean -fdx` | **Không chạy script gốc.** |

## Nguyên tắc trước khi bật công cụ ngoài
1. Chỉ dùng phạm vi project cục bộ (tránh đăng ký global).
2. Tắt toàn bộ telemetry và daemon nền trước khi dùng.
3. Không bao giờ vô hiệu hóa sandbox bảo mật của agent.
4. Trên Windows, luôn clone bằng `git -c core.symlinks=false`.
