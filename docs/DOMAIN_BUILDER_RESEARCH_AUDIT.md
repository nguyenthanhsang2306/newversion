# Báo cáo Nghiên cứu & Audit Kiến trúc Bên ngoài (`DOMAIN_BUILDER_RESEARCH_AUDIT.md`)

**Ngày kiểm tra:** `2026-12-23`
**Phạm vi:** Nghiên cứu kiến trúc Agent Skills, tạo skill tự động, trích xuất kiến thức, deep research, RAG/local KB, quản lý ngữ cảnh và đóng gói codebase nhằm thiết kế **`domain-skill-builder`** (skill thứ 34) với phụ thuộc tối giản (`Python stdlib` + `Markdown` + `SQLite FTS5` tùy chọn).

> **Nguyên tắc kiểm chứng:**
> - **Không** clone toàn bộ các kho nặng vào repository thư viện.
> - **Không** chạy mã nguồn bên thứ ba chưa kiểm tra.
> - **Không** đánh giá chất lượng chỉ dựa trên stars.
> - Ghi nhận trung thực mức truy cập: **`LOCAL_LOCKED`** (đã khóa commit SHA từ audit V5 trước đó tại `manifests/upstream-lock.json`) vs **`WEB_VERIFIED_META`** (xác minh tồn tại, license, kiến trúc qua tài liệu/trang chính thức trực tuyến, chưa đọc full tree cục bộ).

---

## 1. Bảng tổng hợp các repository đã kiểm tra

| # | Repository | Chủ sở hữu | Tồn tại / Trạng thái | License | Tham chiếu phiên bản / Commit | Mức kiểm tra | Quyết định |
|---:|---|---|---|---|---|---|---|
| 1 | `agentskills/agentskills` | Agent Skills spec | Hoạt động (`agentskills.io`) | `Apache-2.0` (code/spec), `CC-BY-4.0` (docs) | Open spec hiện hành | `WEB_VERIFIED_META` | **Áp dụng đặc tả** |
| 2 | `anthropics/skills` | Anthropic | Hoạt động | `Apache-2.0` (từng skill) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | `LOCAL_LOCKED` | **Áp dụng mô hình** |
| 3 | `openai/skills` | OpenAI | **Deprecated (mid-2026)** → chuyển sang `openai/plugins` | Hỗn hợp (`Apache-2.0`/`MIT`/custom; thiếu root license) | `49f948faa9258a0c61caceaf225e179651397431` | `LOCAL_LOCKED` + `WEB_VERIFIED_META` | **Chỉ tham khảo lịch sử** |
| 4 | `openai/plugins` | OpenAI | Hoạt động | Hỗn hợp (không có root license chung) | `9eb71b6f05d57134d5f7ec35875f9e6bf0338eb4` | `LOCAL_LOCKED` | **Không sao chép** |
| 5 | `vercel-labs/skills` | Vercel Labs | Hoạt động (`npx skills`) | `MIT` | `fbf1a44bbc4ba991ba6efdba08580f82dbbb8c75` | `LOCAL_LOCKED` + CLI `--help` cục bộ | **Hỗ trợ cài đặt (Method C)** |
| 6 | `obra/superpowers` | Jesse Vincent (`obra`) | Hoạt động | `MIT` | `522986dabe61efd8bee711a6ffe30df679cf6195` | `LOCAL_LOCKED` | **Áp dụng Iron Laws & gates** |
| 7 | `K-Dense-AI/scientific-agent-skills` *(tên cũ `claude-scientific-skills`)* | K-Dense Inc. | Hoạt động | `MIT` *(tài nguyên con tách biệt)* | `e4e38c16181e688f379e7fbe287a9fae882b447d` | `LOCAL_LOCKED` | **Áp dụng quy trình khoa học** |
| 8 | `lowwwbank/anything-to-course` | `lowwwbank` | Hoạt động | `MIT` | `f11bbf21572a9864759929946c2c3da6857e1744` | `LOCAL_LOCKED` | **Áp dụng Course DAG** |
| 9 | `yamadashy/repomix` | `yamadashy` | Hoạt động | `MIT` *(lưu ý `12` symlink)* | `f1ce6d620a39a2ebb32da9f0e325afeb96e05e2f` | `LOCAL_LOCKED` + `WEB_VERIFIED_META` | **Không đóng gói; học packing/secret scan** |
| 10 | `yusufkaraaslan/Skill_Seekers` | `yusufkaraaslan` | Hoạt động | `MIT` | Trang GitHub hiện hành | `WEB_VERIFIED_META` | **Không dùng làm dep; học multi-source pipeline** |
| 11 | `OfficialSpicrawl/docs2skill` | `OfficialSpicrawl` | Hoạt động | `Apache-2.0` | Trang GitHub hiện hành | `WEB_VERIFIED_META` | **Chỉ tham khảo khái niệm docs → `SKILL.md`** |
| 12 | `virgiliojr94/book-to-skill` | `virgiliojr94` | Hoạt động | `MIT` | Trang GitHub hiện hành | `WEB_VERIFIED_META` | **Chỉ tham khảo khái niệm book → modular refs** |
| 13 | `microsoft/markitdown` | Microsoft | Hoạt động | `MIT` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không thêm dep bắt buộc** |
| 14 | `docling-project/docling` | LF AI & Data | Hoạt động | `MIT` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (quá nặng)** |
| 15 | `HKUDS/LightRAG` | HKUDS | Hoạt động | `MIT` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (quá nặng); học dual-level index** |
| 16 | `topoteretes/cognee` | Topoteretes | Hoạt động | `Apache-2.0` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (quá nặng); học add→cognify→search** |
| 17 | `mem0ai/mem0` | Mem0 | Hoạt động | `Apache-2.0` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (quá nặng); học scoped state** |
| 18 | `langchain-ai/langchain` | LangChain | Hoạt động | `MIT` *(Open Deep Research đã lưu trữ sang `deepagents`)* | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (framework nặng)** |
| 19 | `run-llama/llama_index` | LlamaIndex | Hoạt động | `MIT` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Không dùng (framework nặng)** |
| 20 | `stanford-oval/storm` | Stanford OVAL | Đóng băng nghiên cứu | `MIT` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Học multi-perspective pre-writing** |
| 21 | `assafelovic/gpt-researcher` | Assaf Elovic | Hoạt động | `Apache-2.0` | Tài liệu hiện hành | `WEB_VERIFIED_META` | **Học planner–executor–publisher** |

---

## 2. Phân tích chi tiết kiến trúc, ưu/nhược điểm & lý do tiếp thu/loại bỏ

### 2.1 Nhóm chuẩn Agent Skills & Skill Authoring
- **`agentskills/agentskills`:** Chuẩn mở định nghĩa `SKILL.md` (`name` `<=64` ký tự `a-z0-9-`, `description` `<=1024` ký tự), phân tầng `scripts/`, `references/`, `assets/`, `evals/`, và công cụ kiểm chứng `skills-ref`. *Tiếp thu:* cấu trúc 3 tầng Progressive Disclosure & quy tắc frontmatter nghiêm ngặt.
- **`anthropics/skills` & `openai/skills` (`openai/plugins`):** Chuẩn hóa `What + When + Not for` trong `description`, ghim commit SHA như dependency lockfile, tách license từng thư mục. Lưu ý thực tế: `openai/skills` đã deprecated giữa năm 2026 và chuyển hướng sang `openai/plugins` (không có root license đồng nhất), nên không mặc định gộp license cấp repo.
- **`vercel-labs/skills`:** CLI `npx skills` hỗ trợ `--skill`, `--agent antigravity codex` (variadic), `--copy` (bản sao vật lý thay vì symlink), `--no-lockfile`, `--no-telemetry`, `--no-gitignore`. *Điểm yếu nếu dùng mặc định:* chế độ symlink và `skills-lock.json` có thể chồng lấn với ownership ledger của `use-skills.ps1`; vì vậy tài liệu khuyến nghị `--copy` và không để hai trình cài đặt cùng quản lý một thư mục skill.
- **`obra/superpowers`:** Kỷ luật Iron Laws, ranh giới âm tường minh, fresh verification gate. *Không dùng:* nghi lễ nhiều worktree rườm rà cho tác vụ đơn lẻ.
- **`K-Dense-AI/scientific-agent-skills`:** Quy trình đa CSDL học thuật, phát hiện bẫy HTTP-200 rỗng/lỗi, kiểm tra bằng chứng. *Không dùng:* API trả phí hay dependency sinh/hóa đặc thù.
- **`lowwwbank/anything-to-course`:** Tách đề cương theo Prerequisite DAG thay vì thứ tự chương sách cơ học. *Tiếp thu:* áp dụng vào `references/course-mode.md`.

### 2.2 Nhóm Automatic Skill Generation & Repository Understanding
- **`yusufkaraaslan/Skill_Seekers`:** Kiến trúc đa nguồn (docs URL, GitHub repo, local codebase, PDF) + phân nhóm `references/` + phân tích AST/test. *Nhược điểm cho thư viện này:* phụ thuộc nhiều gói ngoài (`requests`, `beautifulsoup4`, `httpx`, `PyGithub`, `GitPython`, `PyMuPDF`, `anthropic`, `pydantic`, `click`, `networkx`, `jsonschema`), đòi hỏi API LLM trả phí cho bước enhance. *Tiếp thu:* pipeline phát hiện nguồn → tổng hợp modular → đóng gói; tự viết lại thuần Python stdlib.
- **`OfficialSpicrawl/docs2skill` & `virgiliojr94/book-to-skill`:** Cùng hướng biến tài liệu/sách thành `SKILL.md` tra cứu theo nhu cầu. *Tiếp thu:* không nhồi nguyên văn hàng trăm trang giáo trình vào `references/`, chỉ lưu bản tổng hợp chuẩn hóa có `source_id`.
- **`yamadashy/repomix`:** Đóng gói repo local offline (MIT), lọc secret và bỏ qua `.gitignore`. *Không đóng gói:* nền Node.js nặng và repo gốc có `12` symlink; chúng ta đã có `inspect_workspace.py` thuần stdlib và `context_opt.py`.

### 2.3 Nhóm Document Intelligence (`markitdown`, `docling`)
- **`microsoft/markitdown`:** Offline cho định dạng Office cơ bản nhưng cần extras (`pdf`, `docx`, ...); tính năng ảnh/audio/YouTube cần dịch vụ ngoài.
- **`docling-project/docling`:** Độ chính xác layout/table cao nhưng kéo theo PyTorch + model Hugging Face nặng, khó chạy air-gapped.
- *Quyết định:* Không thêm dependency bắt buộc. `inspect_workspace.py` dùng `zipfile` + `xml.etree.ElementTree` (stdlib) cho `.docx`/`.pptx`/`.xlsx`, JSON bounded cho `.ipynb`, và `pymupdf` **tùy chọn** cho PDF (thiếu thì báo `EXTRACTION_UNAVAILABLE`, tuyệt đối không bịa trang).

### 2.4 Nhóm RAG, Knowledge Graph & Agent Memory (`LightRAG`, `cognee`, `mem0`, `langchain`, `llama_index`)
- **`LightRAG` / `cognee` / `mem0`:** Đều là hệ sinh thái rất mạnh cho đồ thị tri thức và bộ nhớ dài hạn nhưng kéo theo vector DB/graph DB (Qdrant, Milvus, Neo4j, LanceDB...), tokenizer/embedding model, hoặc Docker/server nền. Mặc định `mem0` còn trỏ cloud API nếu không đổi cấu hình — rủi ro rò rỉ dữ liệu nghiên cứu riêng tư.
- **`langchain` / `llama_index`:** Abstraction framework nặng, vượt xa nhu cầu của một Agent Skill cục bộ chạy offline trên mọi project.
- *Quyết định:* Học khái niệm **dual-level retrieval** (`LightRAG`: tra cứu định danh chính xác + tìm kiếm chủ đề), **pipeline `add → index → search`** (`cognee`), và **scoped state** (`mem0`: tách rõ trạng thái dự án `.domain-kb/state.json`), sau đó triển khai tối giản bằng **SQLite FTS5 + BM25 + Vietnamese folding (`đ/Đ → d/D`) + JSON fallback thuần stdlib** (`0` server, `0` cloud embedding, `0` Docker, `0` paid API).

### 2.5 Nhóm Deep Research (`stanford-oval/storm`, `assafelovic/gpt-researcher`)
- **`stanford-oval/storm`:** Đa góc nhìn (multi-perspective) trước khi lập dàn ý và tổng hợp. *Lưu ý:* repo mang tính artifact nghiên cứu đóng băng.
- **`assafelovic/gpt-researcher`:** Vòng lặp planner → executor → publisher với trích dẫn rõ nguồn. *Lưu ý:* không cho phép scrape web tự do không kiểm soát hoặc gửi mã nguồn nội bộ làm truy vấn.
- *Tiếp thu:* Bước Gap Analysis đa chiều (fundamentals, prerequisites, versions, conflicts, experimental requirements) và nguyên tắc kiểm tra nguồn trước khi tổng hợp.

---

## 3. Tóm tắt kiến thức đã chuyển hóa vào `domain-skill-builder`

1. **Progressive Disclosure 3 tầng:** `description` 54 từ (~122 est. tok), `SKILL.md` đầy đủ `5,108` B (~1,276 est. tok cả frontmatter, ~1,147 est. tok body), `9` references nạp lười từng file.
2. **Zero Heavy Dependencies:** 100% Python stdlib (`_common.py`, `inspect_workspace.py`, `validate_sources.py`, `build_knowledge_index.py`, `validate_generated_skills.py`, `detect_knowledge_changes.py`), fallback tự động khi thiếu `pymupdf` hoặc SQLite FTS5.
3. **Provenance & Anti-Fabrication:** 7 lớp uy tín, 8 trạng thái xác minh, 5 mức độ trích xuất, 8 epistemic tags, 6 mức bằng chứng phần cứng.
4. **Local-First Retrieval:** Exact identifier pass (`ESP32-S3`, `C++`) + Unicode NFC + Vietnamese folding (`điện tử` ↔ `dien tu`) + escaped FTS5 BM25 + JSON fallback.
5. **Three-Way Preservation & Containment:** `.domain-kb/state.json`, `generation_id`, bảo toàn chỉnh sửa người dùng, `.conflict.diff`, WAL-safe SQLite checkpoint trước backup, và cách ly tuyệt đối khỏi `.agents/installed-skills.json`.
