# Kiến trúc Personal AI Skills Library (`V5.1.1-Hardened Final`)

## 1. Mô hình tách 3 tệp trạng thái

| Tệp | Vai trò | Vị trí |
|---|---|---|
| `skills-manifest.json` | Danh mục `34` skill (`27` `MIT-Custom` + `7` `Apache-2.0`), `25` canonical presets, `14` aliases, `11` legacy presets, `verification_evidence` và SHA-256 cây | `manifests/skills-manifest.json` |
| `upstream-lock.json` | Khóa commit SHA, URL và license của `25` repository bên ngoài đã audit | `manifests/upstream-lock.json` |
| `installed-skills.json` | Sổ theo dõi quyền sở hữu & hash các skill và `managed_instructions` (`AGENTS.md`, `rules/language-policy.md`, `policies/skill-routing.md`) do thư viện cài trong từng project | `<Project>/.agents/installed-skills.json` |

## 2. Cấu trúc phân tầng 4 mức (Tiered Loading)

- **`primary`:** Skill lõi giải quyết trực tiếp loại dự án (mặc định được cài).
- **`required_safety_deps`:** Phụ thuộc an toàn bắt buộc (`token-budget-guard`, mặc định được cài).
- **`supporting`:** Skill bổ trợ liên ngành (chỉ cài khi truyền `-IncludeSupporting`).
- **`optional`:** Skill mở rộng ít dùng hơn (chỉ cài khi truyền `-IncludeOptional`).

Nhờ tách tầng, mỗi project thường chỉ nạp **`2–4` skill** thay vì nạp toàn bộ `34` skill vào ngữ cảnh Tier-1.

## 3. Luồng thực thi an toàn của `use-skills.ps1`

```text
use-skills.ps1 (root launcher)
   ├── không tham số / -Menu ──> tools/use-skills-menu.ps1 (menu tiếng Việt; từ chối -Menu kèm cờ CLI khác như -Global/-Preview; cô lập output engine qua Out-Host; chỉ nhận đường dẫn tuyệt đối đầy đủ; hủy ghi ngay nếu -Preview lỗi; bắt buộc -Preview & y/N kể cả Backup)
   └── có tham số CLI ─────────> tools/use-skills.ps1 (engine)
                                    ├── Kiểm tra tên, traversal, ReparsePoint, case collision
                                    ├── Xác minh SHA-256 manifest đã pin (64-hex, cấm PENDING_M3/fallback), release_version/implementation_version nghiêm ngặt, & tương thích agent
                                    ├── Stage ngoài .agents/skills/ trong .agents-tx/<txId>/stage/ (gồm skills + .agents/rules/language-policy.md + .agents/policies/skill-routing.md + AGENTS.md gọn <=1.5 KB nếu chưa có)
                                    ├── Kiểm chứng hash stage -> backup cũ -> move nguyên tử theo từng entry -> committed
                                    └── Ghi /.agents/, /.agents-tx/ & /.domain-kb/ vào .git/info/exclude (tác vụ phụ idempotent hậu commit, ngoài phạm vi -Rollback)
```

*(Lưu ý nguyên tử: giao dịch dùng mutex và journal theo từng entry `Move-Entry`, không phải snapshot filesystem đồng thời cho toàn bộ cây `.agents/`.)*

## 4. Kiến trúc `token-budget-guard` (Adaptive RC3)

- `SKILL.md` (`3,204 B` sau Round 2/Round 3): bảng định tuyến 5 chế độ (`DIRECT`, `COMPACT`, `COMPRESSED`, `INCREMENTAL`, `RAW`) và cú pháp CLI ngay trong tệp để tránh đọc `references/` hay gọi `--help` thừa.
- `scripts/context_opt.py` (+ các module nội bộ `_ctx_*.py`): thuần Python stdlib (`read-guard`, `symbols`, `compress-log`, `repo-delta`, `handoff-pack`, `recommend`).
- `references/`: `token-optimization-protocols.md` và `powershell51-context-playbook.md` (chỉ đọc khi cần tra cứu sâu).

## 5. Điểm khác biệt với V4.1

- Mở rộng `23 → 33 → 34` skills (`+10` chuyên môn hóa V5, `+1` `domain-skill-builder` kèm `.domain-kb/` độc lập tại [DOMAIN_BUILDER_ARCHITECTURE.md](DOMAIN_BUILDER_ARCHITECTURE.md)), đồng thời giữ lại các bảng trace cụ thể từ V4.1 trong `first-principles-tutor/references/dry-run-protocol.md` và cây thư mục 4 stack + mẫu `AGENTS.md` trong `folder-scaffold-organizer/references/four-stack-blueprints.md`.
- Nâng cấp `11` preset V4.1 thành `25` canonical presets + `14` controlled aliases + giữ nguyên tương thích ngược `11` legacy presets (riêng `-Preset office` luôn phân giải đủ `pdf, docx, pptx, xlsx`).
- Cả Codex CLI và Antigravity dùng chung đường dẫn discovery `<Project>\.agents\skills\<skill-name>\SKILL.md`.

## 6. Nâng cấp bảo trì & kiến trúc module hóa (`V5.1.1-Hardened Final`)

- **On-Demand Routing Policy SSOT:** `AGENTS.md` (`1,524` B) giữ nguyên tắc ngôn ngữ, Explicit Intent, Local-First, Token Efficiency và con trỏ nạp theo nhu cầu tới `.agents/policies/skill-routing.md` (`policies/skill-routing.md` ở gốc thư viện), giúp tránh phình ngữ cảnh luôn nạp mà vẫn cài/verify/upgrade/rollback độc lập qua `use-skills.ps1`.
- **Office Single Source of Truth & Progressive Disclosure:** `pptx/SKILL.md` tinh gọn xuống `5,761` B (`1,224.25` est. body tokens) với 3 `references/`; `tools/office_common/` (`50` tệp chuẩn) đồng bộ byte-for-byte sang `skills/{docx,pptx,xlsx}/scripts/office/` qua `tools/sync_office_common.py --check/--apply` (bảo toàn 7/7 skill Apache-2.0 byte-identical với `d0753a8`).
- **Module hóa có chọn lọc dưới `30,000 B/tệp`:** Tách `build_knowledge_index.py`, `research_planner.py`, `_evidence.py`, `detect_knowledge_changes.py` (`_bki_*`, `_rp_*`, `_evidence_*`, `_dkc_*`), `context_opt.py` (`_ctx_*`), `examples/domain-skill-builder-demos/run_local_first_demos.py` (`_demo_*`), và toàn bộ bộ test lớn (`test_domain_skill_builder.py`, `test_domain_builder_research_upgrade.py`, `12` module DB/local-first) dưới `30,000 B/tệp` (giữ nguyên `_common.py` và `validate_generated_skills.py` của V5.1 để tránh tách thừa).
- **Công cụ kiểm tra phát hành, Eval Locks & Cô lập 3 phạm vi:** `tools/update_release_metadata.py`, `tools/audit_skill_budget.py`, `tools/verify_eval_locks.py` (pin độc lập 8 eval lịch sử + holdout `V51`), và `tools/verify_release.py` (`--zip-only` thuần Python / `--package-smoke` cài độc lập `domain-builder` & `software-engineering`) hỗ trợ đầy đủ Git repo, Git worktree (`.git` file), dev copy thiếu `.git`, `standalone_release`, và quét đệ quy `.github` trong `.agents/` (R3-04).
- **Lưu trữ tài liệu lịch sử (`docs/archive/`):** Giữ `docs/` gọn gàng cho tài liệu hướng dẫn/kiến trúc hiện hành; chuyển `10` báo cáo review/audit lịch sử vào `docs/archive/` và lập chỉ mục tại [INDEPENDENT_REVIEWS.md](INDEPENDENT_REVIEWS.md).
