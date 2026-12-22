"""Cài từ bản ARM đã xác minh vào thư viện newversion (nguồn duy nhất tại skills/).
Mặc định kích hoạt trong workspace qua .agents/skills.json (không tạo bản sao trùng lặp
trong .agents/skills/, vì Antigravity không tự nhận diện NTFS Junction và .agents/skills.json
là cơ chế chính thức giúp đọc trực tiếp từ skills/).
Không cần mạng hoặc pip. Chạy từ PowerShell với python Cai_7_skill_Antigravity.py
Thêm --check để chỉ kiểm tra. Mã 0 nếu đủ và không trùng lặp, 1 nếu thiếu/cần đồng bộ, 2 nếu lỗi.
Thêm --presets để sao lưu và cập nhật README.md và use-skills.ps1 nếu vẫn ở bản V4 gốc.
Không cài toàn cục. Có thể chạy lại nếu bị ngắt giữa các skill.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import uuid

EXPECTED = {
    "analytics-data-analysis": "0bf1c436a7d308dc65556ec1d1f29126c955583c137c1c8e2081d850ef01977f",
    "docx": "749a284a8c945ab48915e35fb155972e06e520e18bc4dac5b7219d357e9ce09f",
    "internal-comms": "b02c67787e3532495df46633e407bff093e8d6c510653032afa7da798c26ca53",
    "pdf": "c7efd99d15664403c7fb640489f936fce460ea9866ad6b0669446f8113dbade0",
    "pptx": "b751c482fed0bc4db5dbf1228cc1a2e9fbd56c3a2d098d99d009fb12ad02707f",
    "technical-writing": "10eeba68dde2afd742837257e8d06cf56fbb04bce3e51bca91e07f6310d94d07",
    "xlsx": "089a048b3807d6571918880a0919615c7413cb681ce40d85aed57505ae7e383d",
}

def direct(path):
    if os.path.lexists(path) and (path.is_symlink() or
            getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"Phát hiện liên kết, giữ nguyên {path}")

def digest(root):
    direct(root)
    if not root.is_dir():
        raise ValueError(f"Thiếu thư mục {root}")
    def files(p):
        for item in p.iterdir():
            direct(item)
            if item.is_dir():
                yield from files(item)
            elif item.is_file():
                yield item
            else:
                raise ValueError(f"Tệp không hợp lệ {item}")
    h = hashlib.sha256()
    for f in sorted(files(root), key=lambda t: t.as_posix()):
        h.update(f.relative_to(root).as_posix().encode("utf8") + b"\0")
        h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()

PRESETS = {
    "office": (["pdf", "docx", "pptx", "xlsx"], "Office documents and PDFs"),
    "report": (["technical-writing", "academic-report-and-paper-writer",
                "internal-comms", "docx", "pdf"], "Technical reports and team updates"),
    "analytics": (["analytics-data-analysis", "xlsx", "pptx"], "Data analysis and presentation"),
}
DESCRIPTIONS = {
    "technical-writing": "Technical guides and developer documentation",
    "analytics-data-analysis": "Exploration, data checks and visualizations",
    "internal-comms": "Team updates and progress reports",
    "pdf": "Read, produce and process PDFs",
    "docx": "Edit Word documents",
    "pptx": "Create and edit presentations",
    "xlsx": "Process and format spreadsheets",
}
# Only update the reviewed V4 files or accept their exact updated / V4.1 versions.
HASHES = {
    "README.md": ("7cba78e2ee614f4faefc4d8784a0cc9c981413db886900350831036ddfcd1e60", "beb5fc31ac04fa4b33947c823a6f6398e947b0e01bdf80e572114b69703b6841"),
    "use-skills.ps1": ("b5cf86235d7f9a6bc03ebec587f191bdc206475b333fdd4a0a9831deaf0003d5", "1ba191d87d476f6dcc9039a8f0e2870846b6507b7f66a230f17c4dc786411269"),
}

def already_has_v41_presets(filename, raw):
    text = raw.decode("utf8", errors="replace")
    if filename == "use-skills.ps1":
        return all(f'"{k}"' in text for k in PRESETS)
    return all(f"| **`{k}`**" in text for k in PRESETS)

def render(name, raw, original_count=9):
    s = raw.decode("utf8")
    nl = "\r\n" if "\r\n" in s else "\n"
    def insert(s, prefix, rows, after=False):
        lines = s.splitlines(keepends=True)
        idx, = [i for i, line in enumerate(lines) if line.startswith(prefix)]
        lines.insert(idx+int(after), nl.join(rows)+nl)
        return "".join(lines)
    if name == "use-skills.ps1":
        rows = ['    "'+key+'" = @("'+'", "'.join(names)+'")'
                for key, (names, _) in PRESETS.items()]
        s = insert(s, '    "all"', rows)
        s = s.replace('Get-ChildItem -LiteralPath $SkillsRoot -Directory | Sort-Object Name',
                      'Get-ChildItem -LiteralPath $SkillsRoot -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "SKILL.md") -PathType Leaf } | Sort-Object Name')
        s = s.replace("explore, meta, all", "explore, meta, office, report, analytics, all")
    else:
        rows = [f"| `{key}` | {'Mindrally' if key in ('technical-writing','analytics-data-analysis') else 'Anthropic'} | {desc} | [SKILL.md](./skills/{key}/SKILL.md) |"
                for key, desc in DESCRIPTIONS.items()]
        s = insert(s, "| `skill-architect`", rows, True)
        rows = ["| **`"+key+"`** | `"+"`, `".join(names)+"` | "+desc+" |"
                for key, (names, desc) in PRESETS.items()]
        s = insert(s, "| **`all`**", rows)
        s = s.replace("**16 open-standard", "**23 open-standard").replace("16 Skills)", "23 Skills)")
        s = s.replace("16 skills", "23 skills").replace(f"and {original_count} presets", f"and {original_count+3} presets")
        s = s.replace("## 3. Quick Start", "The library contains 23 skills. The offline installer adds only the seven external skills to this workspace. Select a preset for each target project."+nl+nl+"## 3. Quick Start")
    return s.encode("utf8")

def preset_edits(lib):
    edits = {}
    for filename, (before, after) in HASHES.items():
        path = lib/filename
        direct(path)
        raw = path.read_bytes()
        key = hashlib.sha256(raw).hexdigest()
        if key == after or already_has_v41_presets(filename, raw):
            continue
        if key != before:
            raise ValueError(f"{filename} khác bản V4 đã kiểm tra. Giữ nguyên. Bỏ --presets để chỉ cài skill.")
        revised = render(filename, raw)
        if hashlib.sha256(revised).hexdigest() != after:
            raise ValueError(f"Sai mã kiểm tra phiên bản mới {filename}")
        edits[path] = (raw, revised)
    return edits

def update_presets(lib, edits):
    backup = lib/("backup-presets-" + uuid.uuid4().hex)
    backup.mkdir()
    print("Đã tạo thư mục sao lưu", backup)
    tmp = temp_dir(lib)
    try:
        for path, (old, new) in edits.items():
            (backup/path.name).write_bytes(old)
            (tmp/path.name).write_bytes(new)
            if (backup/path.name).read_bytes()!=old or (tmp/path.name).read_bytes()!=new:
                raise OSError(f"Không xác minh được {path.name}")
        for path, (old, new) in edits.items():
            direct(path)
            if path.read_bytes()!=old:
                raise ValueError(f"Tệp vừa thay đổi, giữ nguyên {path}")
            (tmp/path.name).replace(path)
            if path.read_bytes()!=new:
                raise OSError(f"Kiểm tra thất bại {path}")
    finally:
        cleanup(tmp, lib)

def temp_dir(lib):
    # Keep interrupted work out of skill discovery paths.
    path = lib/(".install-" + uuid.uuid4().hex)
    path.mkdir()
    return path

def cleanup(path, lib):
    if not os.path.lexists(path):
        return
    direct(path)
    if (path.parent != lib or path.resolve(strict=True).parent != lib
            or not path.name.startswith(".install-") or len(path.name) != 41):
        raise ValueError(f"Giữ nguyên đường dẫn không hợp lệ {path}")
    shutil.rmtree(path)

def plan_skills_json(skills_json, expected_names):
    direct(skills_json)
    ordered = sorted(expected_names)
    if not os.path.lexists(skills_json):
        data = {"entries": [{"path": "skills", "include_only": ordered}]}
        return json.dumps(data, indent=2) + "\n"
    if not skills_json.is_file():
        raise ValueError(f"Đích không phải tệp {skills_json}")
    try:
        data = json.loads(skills_json.read_text(encoding="utf8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON không hợp lệ tại {skills_json}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Cấu trúc JSON không hợp lệ tại {skills_json}")
    entries = data.get("entries")
    if entries is None:
        entries = []
        data["entries"] = entries
    if not isinstance(entries, list):
        raise ValueError(f"Trường 'entries' không phải danh sách trong {skills_json}")
    matched = None
    for entry in entries:
        if isinstance(entry, dict) and entry.get("path") == "skills":
            matched = entry
            break
    if matched is None:
        entries.append({"path": "skills", "include_only": ordered})
        return json.dumps(data, indent=2) + "\n"
    inc = matched.get("include_only")
    if inc is None:
        return None  # All skills under skills/ are already included.
    if not isinstance(inc, list):
        raise ValueError(f"Trường 'include_only' không hợp lệ trong {skills_json}")
    if set(ordered).issubset(set(inc)) and not set(ordered) & set(matched.get("exclude") or []):
        return None
    merged = list(inc)
    for name in ordered:
        if name not in merged:
            merged.append(name)
    matched["include_only"] = merged
    if "exclude" in matched and isinstance(matched["exclude"], list):
        matched["exclude"] = [x for x in matched["exclude"] if x not in ordered]
        if not matched["exclude"]:
            del matched["exclude"]
    return json.dumps(data, indent=2) + "\n"

def write_skills_json(lib, skills_json, content):
    skills_json.parent.mkdir(exist_ok=True, parents=True)
    tmp = temp_dir(lib)
    try:
        staged = tmp / "skills.json"
        staged.write_text(content, encoding="utf8")
        direct(skills_json)
        staged.replace(skills_json)
    finally:
        cleanup(tmp, lib)
    print("Đã cập nhật", skills_json)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(r"D:\design_digital\ARM\.agents\skills"))
    parser.add_argument("--library", type=Path, default=Path(r"D:\newversion"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--presets", action="store_true")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--no-workspace-config", action="store_true",
                            help="Chỉ cài vào skills/, không tạo hoặc sửa .agents/skills.json")
    mode_group.add_argument("--copy-workspace", action="store_true",
                            help="Chế độ cũ: sao chép thêm vào .agents/skills/ (không khuyến nghị)")
    args = parser.parse_args()
    src = args.source.resolve(strict=True)
    lib = args.library.resolve(strict=True)
    skills_root = lib / "skills"
    agents_dir = lib / ".agents"
    agents_skills = agents_dir / "skills"
    skills_json = agents_dir / "skills.json"
    if not (lib/"use-skills.ps1").is_file() or not skills_root.is_dir():
        raise ValueError(f"Không tìm thấy bộ newversion trong {lib}")
    for root in [agents_dir, skills_root, agents_skills]:
        direct(root)
        if root.exists() and not root.is_dir():
            raise ValueError(f"Đích không phải thư mục {root}")

    copy_roots = [skills_root, agents_skills] if args.copy_workspace else [skills_root]
    tasks = []
    dedup_tasks = []
    conflicts = []

    for name, expected in EXPECTED.items():
        if digest(src/name) != expected:
            raise ValueError(f"Bản ARM đã thay đổi ở {name}. Cần đối chiếu lại.")
        for root in copy_roots:
            dest = root / name
            if not os.path.lexists(dest):
                tasks.append((src / name, dest, expected))
            elif digest(dest) != expected:
                conflicts.append(str(dest))
        if not args.copy_workspace and not args.no_workspace_config:
            dup = agents_skills / name
            if os.path.lexists(dup):
                if digest(dup) == expected:
                    dedup_tasks.append((dup, expected, name))
                else:
                    conflicts.append(str(dup))

    if conflicts:
        raise ValueError("Bản hiện có khác nguồn, không ghi đè\n" + "\n".join(conflicts))

    json_content = None
    if not args.copy_workspace and not args.no_workspace_config:
        json_content = plan_skills_json(skills_json, EXPECTED.keys())
    edits = preset_edits(lib) if args.presets else {}

    if args.check:
        for _, dest, _ in tasks:
            print("Thiếu", dest)
        for dup, _, _ in dedup_tasks:
            print("Bản sao trùng lặp (chuyển sang .agents/skills.json)", dup)
        if json_content is not None:
            print("Cần cập nhật", skills_json)
        for f in edits:
            print("Cần cập nhật", f)
        print("Đã xác minh nguồn. Thiếu:", len(tasks), "| Trùng lặp cần dọn:", len(dedup_tasks))
        return int(bool(tasks or dedup_tasks or json_content is not None or edits))

    for source, dest, expected in tasks:
        dest.parent.mkdir(exist_ok=True, parents=True)
        tmp = temp_dir(lib)
        try:
            staging = tmp / source.name
            shutil.copytree(source, staging, symlinks=True)
            if digest(staging) != expected:
                raise ValueError(f"Sai mã kiểm tra khi sao chép {source}")
            if os.path.lexists(dest):
                raise FileExistsError(dest)
            staging.rename(dest)
        finally:
            cleanup(tmp, lib)
        print("Đã thêm", dest)

    for root in copy_roots:
        for name, expected in EXPECTED.items():
            if digest(root / name) != expected:
                raise ValueError(f"Kiểm tra lại thất bại {root / name}")
        print(f"OK {len(EXPECTED)}/{len(EXPECTED)}", root)

    if json_content is not None:
        write_skills_json(lib, skills_json, json_content)

    for dup, expected, name in dedup_tasks:
        if digest(skills_root / name) != expected:
            raise ValueError(f"Nguồn {skills_root / name} chưa khớp SHA-256, giữ nguyên {dup}")
        direct(dup)
        if digest(dup) != expected:
            raise ValueError(f"Bản sao vừa thay đổi, giữ nguyên {dup}")
        shutil.rmtree(dup)
        print("Đã dọn bản sao trùng lặp", dup)
    if dedup_tasks and agents_skills.is_dir() and not any(agents_skills.iterdir()):
        agents_skills.rmdir()

    if edits:
        update_presets(lib, edits)
    print("Tổng số skill trong thư viện", sum((d / "SKILL.md").is_file() for d in skills_root.iterdir() if d.is_dir()))
    return 0

if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f"Dừng cài đặt. {error}", file=sys.stderr)
        sys.exit(2)
