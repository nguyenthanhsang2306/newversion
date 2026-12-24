# Danh mục 34 Agent Skills (`SKILLS_CATALOG.md`)

Dữ liệu sinh trực tiếp từ [../manifests/skills-manifest.json](../manifests/skills-manifest.json) (release `V5.0-RC3-Hardened`).

| # | Skill | Nhóm (`category`) | Phiên bản triển khai | License | Offline | Xác minh | Mô tả ngắn |
|---:|---|---|---|---|---|---|---|
| 1 | `academic-peer-review` | `academic-writing` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when reviewing an unpublished manuscript/preprint, simulating conference/journal peer reviewers, building claim-evidence tr... |
| 2 | `citation-verification` | `academic-writing` | `5.0.0-rc2` | `MIT-Custom` | `CORE_OFFLINE_OPTIONAL_NET` | `V5.0-RC3` | Use when auditing BibTeX (.bib) entries, verifying DOIs/PMIDs/arXiv IDs via CrossRef/OpenAlex, checking if cited sources actual... |
| 3 | `latex-paper-workflow` | `academic-writing` | `5.0.0-rc2` | `MIT-Custom` | `CORE_OFFLINE_OPTIONAL_NET` | `V5.0-RC3` | Use when writing, formatting, or revising LaTeX (.tex), BibTeX/BibLaTeX, TikZ/PGFPlots, algorithm blocks, or Overleaf conferenc... |
| 4 | `scientific-dl-experiment-rigor` | `ai-ml-dl` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use as primary when designing or auditing PyTorch/DL/Continual Learning experiments (forgetting/BWT/FWT/plasticity, multi-seed ... |
| 5 | `computer-vision-workflow` | `computer-vision` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when implementing or auditing standalone computer vision pipelines (OpenCV BGR/RGB/transforms, ViT/CLIP/SAM, mAP/IoU/Dice, ... |
| 6 | `analytics-data-analysis` | `data-analysis` | `4.1.0` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Best practices for analytics, data analysis, and visualization using Python, pandas, matplotlib, seaborn, and Jupyter notebooks... |
| 7 | `sim-to-real-edge-ai` | `edge-ai` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use as primary for end-to-end quantized edge-AI/TinyML system design (INT8/INT4/QAT), model export (ONNX/TFLite Micro/ESP-DL/ST... |
| 8 | `exam-and-lab-strategist` | `education-learning` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when preparing for exams, Cisco Packet Tracer labs (including missing-evidence checks), IELTS reading/listening evidence, o... |
| 9 | `first-principles-tutor` | `education-learning` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when learning concepts from textbooks/slides, building prerequisite roadmaps, teaching via Feynman/Socratic hints, or expla... |
| 10 | `world-explorer-mental-models` | `education-learning` | `4.1.0` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Explore broad interdisciplinary topics and technology trajectories (tech ecosystems, semiconductor geopolitics, economics, hist... |
| 11 | `embedded-bringup` | `esp32` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use for cross-board physical hardware bring-up, schematic power-rail checks, battery/ESD safety stops, USB-UART/SWD wiring tria... |
| 12 | `esp32-firmware` | `esp32` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when developing ESP32, ESP32-S3, or ESP32-CAM firmware (ESP-IDF, Arduino-ESP32, PlatformIO, FreeRTOS, PSRAM/partitions, cam... |
| 13 | `rtl-systemverilog-mentor` | `fpga-rtl` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when architecting synthesizable Verilog/SystemVerilog/VHDL RTL (FSMs, FIFOs, CDC, AXI-Stream, BRAM/DSP/INT8-INT4 accelerato... |
| 14 | `math-engineering-verification` | `math-engineering` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when proving or verifying linear algebra (SVD/Cholesky/QR/Schur/eigen), matrix calculus gradients/Hessians, convex optimiza... |
| 15 | `docx` | `office-automation` | `5.0.0-patched` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Use this skill whenever the user wants to create, read, edit, or manipulate Word documents (.docx files) or Word templates (.do... |
| 16 | `pdf` | `office-automation` | `4.1.0` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Use this skill whenever the user wants to do anything with PDF files. This includes reading or extracting text/tables from PDFs... |
| 17 | `pptx` | `office-automation` | `5.0.0-patched` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Use this skill any time a .pptx or .potx file is involved in any way — as input, output, or both. This includes: creating slide... |
| 18 | `xlsx` | `office-automation` | `5.0.0-patched` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Use this skill any time a spreadsheet file is the primary input or output. This means any task where the user wants to: open, r... |
| 19 | `academic-report-and-paper-writer` | `report-documentation` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when drafting or auditing structured academic, lab, capstone, internship, thesis, progress, or engineering reports (Word .d... |
| 20 | `humanizer` | `report-documentation` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use ONLY when revising existing finished prose (emails, essays, narratives, READMEs) to remove robotic AI phrasing while keepin... |
| 21 | `internal-comms` | `report-documentation` | `4.1.0` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | A set of resources to help me write all kinds of internal communications, using the formats that my company likes to use. Claud... |
| 22 | `technical-writing` | `report-documentation` | `4.1.0` | `Apache-2.0` | `FULL_OFFLINE` | `V5.0-RC3` | Expert technical writing guidelines for creating clear, in-depth developer tutorials and documentation with practical, implemen... |
| 23 | `paper-dissector-reproducer` | `scientific-research` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when dissecting a published paper equation-by-equation, mapping notation, inspecting appendices/repos for missing hyperpara... |
| 24 | `scientific-research-methodology` | `scientific-research` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when formulating research problems, stress-testing methods for hidden assumptions or counterexamples, auditing unsupported/... |
| 25 | `sota-radar-researcher` | `scientific-research` | `5.0.0-rc2` | `MIT-Custom` | `CORE_OFFLINE_OPTIONAL_NET` | `V5.0-RC3` | Use when benchmarking current SOTA models/accelerators, conducting systematic PRISMA literature reviews, logging reproducible q... |
| 26 | `folder-scaffold-organizer` | `skills-management` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when bootstrapping clean directory layouts, AGENTS.md/PROJECT_STATE.md templates, or reorganizing repositories. Not for wri... |
| 27 | `skill-architect` | `skills-management` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when authoring, auditing, refactoring, or evaluating Agent Skills (SKILL.md, YAML triggers, references, discovery evals) or... |
| 28 | `token-budget-guard` | `skills-management` | `5.0.0-rc3` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use for tight-quota summaries, noisy build/test logs, large-repo or repeated reads, or compact handoffs to cut tokens without l... |
| 29 | `git-branch-hygiene` | `software-engineering` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when managing Git branches, worktrees, read-only branch diffs, repo syncing (Kaggle/Colab/GitHub), or preventing accidental... |
| 30 | `plan-first-debugger` | `software-engineering` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when diagnosing bugs, stack traces, build/runtime failures, regressions, or conducting read-only codebase bug audits. Not f... |
| 31 | `software-engineering-workflow` | `software-engineering` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when implementing features with Test-Driven Development (TDD), planning software changes, refactoring, conducting code revi... |
| 32 | `stm32-firmware` | `stm32` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when writing or auditing STM32 / ARM Cortex-M firmware with STM32CubeMX (.ioc), HAL/LL/CMSIS, ARM-GCC CMake, FreeRTOS NVIC ... |
| 33 | `scientific-visualization` | `visualization` | `5.0.0-rc2` | `MIT-Custom` | `FULL_OFFLINE` | `V5.0-RC3` | Use when designing or generating publication-quality scientific figures (Matplotlib/Seaborn/Plotly vector PDF/SVG, confusion ma... |
| 34 | `domain-skill-builder` | `skills-management` | `5.0.0-db4` | `MIT-Custom` | `CORE_OFFLINE_OPTIONAL_NET` | `V5.0-RC3-Hardened` | Use when building, updating, or auditing a project-local domain knowledge base and specialized Agent Skills from courses, resear... |

## Quy tắc phân tách 9 cặp dễ nhầm lẫn (`CP-01..09`)

1. **`CP-01` Bài báo LaTeX vs Báo cáo đồ án:** `.tex`/`.bib` dùng `latex-paper-workflow`; `.docx`/`.pdf` khóa luận/thực tập dùng `academic-report-and-paper-writer`.
2. **`CP-02` Phản biện vs Tái lập:** Đóng vai reviewer/rebuttal dùng `academic-peer-review`; mổ xẻ phương trình & hyperparameter thiếu dùng `paper-dissector-reproducer`.
3. **`CP-03` Debug crash vs Thí nghiệm ML:** Traceback/logic bug dùng `plan-first-debugger`; leakage/seed/forgetting dùng `scientific-dl-experiment-rigor`.
4. **`CP-04` Học khái niệm vs Chứng minh toán:** Feynman/DAG dùng `first-principles-tutor`; Cholesky/SVD/Laplace kèm NumPy dùng `math-engineering-verification`.
5. **`CP-05` ESP32 vs STM32:** `sdkconfig`/PSRAM/FreeRTOS dùng `esp32-firmware`; `.ioc`/DMA IDLE/`USER CODE` dùng `stm32-firmware`; kiểm tra nguồn/chân ban đầu dùng `embedded-bringup`.
6. **`CP-06` FPGA RTL vs Embedded C:** `always_ff`/CDC/FIFO/ModelSim dùng `rtl-systemverilog-mentor`; firmware C/C++ dùng `esp32-firmware` hoặc `stm32-firmware`.
7. **`CP-07` Hình vẽ bài báo vs Phân tích dữ liệu:** Vector PDF/Okabe-Ito/TikZ dùng `scientific-visualization`; EDA CSV/pandas dùng `analytics-data-analysis`.
8. **`CP-08` Học hiểu vs Luyện thi/Anki/Lab:** Bản chất khái niệm dùng `first-principles-tutor`; Anki TSV/đề thử/Packet Tracer/IELTS dùng `exam-and-lab-strategist`.
9. **`CP-09` Xây dựng KB/skill theo lĩnh vực vs Kiến trúc skill trung tâm:** Nghiên cứu lĩnh vực, theo dõi nguồn `.domain-kb/`, cập nhật 3 chiều và sinh `domain-*` cục bộ dùng `domain-skill-builder`; sửa schema/preset thư viện trung tâm, lint `SKILL.md` chung hoặc viết eval tổng thể dùng `skill-architect`.
