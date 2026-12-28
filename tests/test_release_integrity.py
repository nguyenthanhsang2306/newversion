"""Standalone integrity, link, privacy, and PowerShell syntax checks for V5.1.1-Hardened."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
AUDIT_PATH = ROOT / "manifests" / "third_party_audit.json"

BANNED_PATTERNS = (
    re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<|\.\.\.)[^\\/\r\n\"'*?<>|\s][^\\/\r\n\"'*?<>|]*(?=[\\/]|$)", re.I),
    re.compile(r"(?<![A-Za-z0-9_])/Users/(?!<|\.\.\.)[^/\r\n\s\"'<>]+(?=/|$)"),
    re.compile(r"(?<![A-Za-z0-9_])/home/(?!<|\.\.\.)[^/\r\n\s\"'<>]+(?=/|$)"),
    re.compile(r"Users[\\/]+[A-Z0-9_]+~[0-9]", re.I),
    re.compile(r"[_]v5_workspace", re.I),
)

_SKILL_NAME_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9-]{0,62}\Z")
_RESERVED_WIN_NAMES = re.compile(r"^(?:con|prn|aux|nul|com[0-9]|lpt[0-9])$", re.I)

VALID_SCOPES = ("standalone_release", "dev_workspace")
FORBIDDEN_RELEASE_DIRS = frozenset(
    {
        "_" + "v5_workspace",
        ".github",
        "external-repositories",
        "sandbox",
        "backup",
        "backups",
        "scratch",
        "staging",
        "dist",
        "build",
        ".venv",
        "venv",
        ".agents",
        ".agents-tx",
        ".domain-kb",
        "node_modules",
        ".pytest_cache",
        ".mypy_cache",
        "quarantine",
        "scratch_prompts",
    }
)
FORBIDDEN_DIR_PREFIXES = ("_" + "v5_", "backup-", "backup_", "scratch_")
ALLOWED_FIXTURE_DIRS = frozenset(
    {
        "tests/fixtures/synthetic_repo/.venv",
        "tests/fixtures/synthetic_repo/node_modules",
        "tests/fixtures/synthetic_repo/build",
    }
)
ALLOWED_FIXTURE_LOG_PREFIX = "tests/fixtures/synthetic_repo/logs/"
LIBRARY_TREES = ("skills", "manifests", "tools", "presets", "policies", "docs", "tests", "patches", "examples", "evals")

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_DOT_ONLY_RE = re.compile(r"^\.{3,}$")
_REF_DEF_RE = re.compile(r"^ {0,3}\[([^\]]+)\]:[ \t]*(<[^>\n]*>|[^\s]+)(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?[ \t]*$")
_REF_USE_RE = re.compile(r"(!?)\[([^\[\]]*)\]\[([^\[\]]*)\]")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def tree_sha256(root: Path) -> str:
    files = [p for p in root.rglob("*") if p.is_file()]
    entries = sorted((p.relative_to(root).as_posix(), sha256_file(p)) for p in files)
    return hashlib.sha256("".join(f"{r}:{h}\n" for r, h in entries).encode("utf-8")).hexdigest().lower()


def _is_root_git(p: Path, root: Path = ROOT) -> bool:
    git_dir = root / ".git"
    return p == git_dir or git_dir in p.parents


def _resolve_powershell_exe() -> str:
    """Resolve powershell.exe / powershell / pwsh consistently across Windows and non-Windows hosts."""
    if sys.platform == "win32":
        exe = shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh")
        if exe:
            return exe
        raise AssertionError("No PowerShell executable (powershell.exe/powershell/pwsh) found on Windows host")
    pwsh = shutil.which("pwsh") or shutil.which("powershell.exe")
    if pwsh:
        return pwsh
    raise unittest.SkipTest("BLOCKED_ENVIRONMENT: powershell.exe/pwsh unavailable on non-Windows host")


def _strip_inline_code_spans(line: str) -> str:
    """Remove CommonMark inline code spans delimited by matched backtick runs."""
    out: list[str] = []
    n = len(line)
    i = 0
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] == "`":
            out.append(line[i:i + 2])
            i += 2
            continue
        if ch != "`":
            out.append(ch)
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        tick_len = j - i
        k = j
        found = -1
        while k < n:
            if line[k] == "`":
                m = k
                while m < n and line[m] == "`":
                    m += 1
                if m - k == tick_len:
                    found = m
                    break
                k = m
            else:
                k += 1
        if found != -1:
            # Preserve character positions loosely with spaces so neighboring links stay separated.
            out.append(" " * (found - i))
            i = found
        else:
            out.append(line[i:j])
            i = j
    return "".join(out)


def _strip_optional_title(dest: str) -> str:
    """Parse angle-bracketed destinations verbatim (preserving trailing spaces) and unescape punctuation."""
    raw = dest.strip()
    if raw.startswith("<"):
        i = 1
        while i < len(raw):
            if raw[i] == "\\" and i + 1 < len(raw):
                i += 2
                continue
            if raw[i] == ">":
                inner = raw[1:i]
                return re.sub(r"\\([\\<>()\"'])", r"\1", inner)
            i += 1
        return raw
    # Strip trailing ' "title"' / " 'title'" / ' (title)' outside destination
    m = re.match(r"^(.*?)\s+(?:\"(?:\\.|[^\"])*\"|'(?:\\.|[^'])*'|\((?:\\.|[^)])*\))$", raw)
    core = m.group(1).strip() if m else raw
    return re.sub(r"\\([\\<>()\"'])", r"\1", core)


def _strip_blockquote_prefix(line: str) -> str:
    while re.match(r"^ {0,3}>", line):
        line = re.sub(r"^ {0,3}> ?", "", line, count=1)
    return line


def _is_escaped_at(text: str, pos: int) -> bool:
    bs = 0
    i = pos - 1
    while i >= 0 and text[i] == "\\":
        bs += 1
        i -= 1
    return (bs % 2) == 1


def _strip_inline_code_paragraph(para: str) -> str:
    """Strip CommonMark inline code spans across a full paragraph (handles multiline backtick spans)."""
    out: list[str] = []
    n = len(para)
    i = 0
    while i < n:
        ch = para[i]
        if ch == "`" and not _is_escaped_at(para, i):
            j = i
            while j < n and para[j] == "`":
                j += 1
            tick_len = j - i
            k = j
            found = -1
            while k < n:
                if para[k] == "`":
                    m = k
                    while m < n and para[m] == "`":
                        m += 1
                    if m - k == tick_len:
                        found = m
                        break
                    k = m
                else:
                    k += 1
            if found != -1:
                out.append("".join("\n" if c == "\n" else " " for c in para[i:found]))
                i = found
                continue
            out.append(para[i:j])
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _scan_inline_links_in_text(text: str, start_line: int, out: list[tuple[int, str, str]]) -> None:
    """Extract inline links and images recursively so nested '[outer ![img](x)](y)' emits both."""
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch == "[" and not _is_escaped_at(text, i):
            is_img = i > 0 and text[i - 1] == "!" and not _is_escaped_at(text, i - 1)
            depth = 0
            j = i
            while j < n:
                if text[j] == "[" and not _is_escaped_at(text, j):
                    depth += 1
                elif text[j] == "]" and not _is_escaped_at(text, j):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth == 0 and j + 1 < n and text[j + 1] == "(":
                # Recurse inside label first to catch nested images/links.
                label_text = text[i + 1:j]
                label_line = start_line + text[:i + 1].count("\n")
                _scan_inline_links_in_text(label_text, label_line, out)

                p = j + 2
                while p < n and text[p] in (" ", "\t", "\n"):
                    p += 1
                close_p = -1
                if p < n and text[p] == "<":
                    q = p + 1
                    while q < n:
                        if text[q] == ">":
                            r = q + 1
                            while r < n and text[r] != ")":
                                r += 1
                            if r < n:
                                close_p = r
                            break
                        if text[q] == "\\" and q + 1 < n:
                            q += 2
                            continue
                        q += 1
                else:
                    paren_depth = 1
                    in_quote: str | None = None
                    q = p
                    while q < n and paren_depth > 0:
                        c = text[q]
                        if c == "\\" and q + 1 < n:
                            q += 2
                            continue
                        if in_quote:
                            if c == in_quote:
                                in_quote = None
                        else:
                            if c in ('"', "'"):
                                in_quote = c
                            elif c == "(":
                                paren_depth += 1
                            elif c == ")":
                                paren_depth -= 1
                                if paren_depth == 0:
                                    close_p = q
                                    break
                        q += 1
                if close_p != -1:
                    raw_dest = text[p:close_p]
                    line_no = start_line + text[:i].count("\n")
                    out.append((line_no, _strip_optional_title(raw_dest), "image" if is_img else "link"))
                    i = close_p + 1
                    continue
        i += 1


def extract_markdown_links(text: str) -> list[tuple[int, str, str]]:
    """Extract real Markdown links/images [(line_no, target, kind)], handling fences, indents, blockquotes, spans & refs."""
    results: list[tuple[int, str, str]] = []
    lines = text.splitlines()
    fence_char: str | None = None
    fence_len = 0
    ref_defs: dict[str, str] = {}
    paragraphs: list[tuple[int, str]] = []
    cur_para_lines: list[str] = []
    cur_para_start = 1

    def flush_para() -> None:
        nonlocal cur_para_lines
        if cur_para_lines:
            paragraphs.append((cur_para_start, "\n".join(cur_para_lines)))
            cur_para_lines = []

    for idx, raw_line in enumerate(lines, 1):
        line = _strip_blockquote_prefix(raw_line)
        if fence_char is not None:
            close_re = re.compile(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$")
            if close_re.match(line):
                fence_char = None
                fence_len = 0
            continue
        m_open = _FENCE_OPEN_RE.match(line)
        if m_open:
            ticks, info = m_open.group(1), m_open.group(2)
            if not (ticks[0] == "`" and "`" in info):
                flush_para()
                fence_char = ticks[0]
                fence_len = len(ticks)
                continue
        if not line.strip():
            flush_para()
            continue
        # 4-space or tab indented code block (when not continuing a paragraph)
        if not cur_para_lines and (line.startswith("    ") or line.startswith("\t")):
            continue
        m_ref = _REF_DEF_RE.match(line)
        if not cur_para_lines and m_ref:
            ref_defs[m_ref.group(1).strip().lower()] = _strip_optional_title(m_ref.group(2))
            continue
        if not cur_para_lines:
            cur_para_start = idx
        cur_para_lines.append(line)
    flush_para()

    for p_start, p_text in paragraphs:
        cleaned = _strip_inline_code_paragraph(p_text)
        _scan_inline_links_in_text(cleaned, p_start, results)
        for m_use in _REF_USE_RE.finditer(cleaned):
            if _is_escaped_at(cleaned, m_use.start()):
                continue
            ref_key = (m_use.group(3) or m_use.group(2)).strip().lower()
            if ref_key in ref_defs:
                ln_no = p_start + cleaned[:m_use.start()].count("\n")
                results.append((ln_no, ref_defs[ref_key], "image" if m_use.group(1) == "!" else "link"))

    results.sort(key=lambda item: item[0])
    return results


def _has_unsafe_windows_dot_segment(rel_part: str) -> bool:
    """Catch Win32 silent normalization of '...', '....', and trailing dots/spaces."""
    for seg in re.split(r"[\\/]", rel_part):
        if not seg or seg in (".", ".."):
            continue
        if _DOT_ONLY_RE.match(seg) or seg.endswith((".", " ")):
            return True
    return False


def find_broken_markdown_links(root: Path, md_files: list[Path] | None = None, *, scope: str = "standalone_release") -> list[str]:
    """Return formatted broken or root-escaping relative links/images across md_files."""
    resolved_root = root.resolve()
    if md_files is None:
        md_files = [
            p for p in _iter_scoped_files(root, scope)
            if p.suffix.lower() == ".md" and "tests/fixtures/" not in p.relative_to(root).as_posix()
        ]
    broken: list[str] = []
    for mf in md_files:
        text = mf.read_text(encoding="utf-8")
        for idx, target, kind in extract_markdown_links(text):
            if not target:
                broken.append(f"{mf.relative_to(root).as_posix()}:L{idx} ({kind}) -> <empty>")
                continue
            if target.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                continue
            rel_part = target.split("#", 1)[0].split("?", 1)[0]
            if not rel_part:
                continue
            if _has_unsafe_windows_dot_segment(rel_part):
                broken.append(f"{mf.relative_to(root).as_posix()}:L{idx} ({kind}) -> {target}")
                continue
            raw_candidates = [rel_part]
            decoded = unquote(rel_part)
            if decoded != rel_part:
                if _has_unsafe_windows_dot_segment(decoded):
                    broken.append(f"{mf.relative_to(root).as_posix()}:L{idx} ({kind}) -> {target}")
                    continue
                raw_candidates.append(decoded)
            found_valid = False
            for rc in raw_candidates:
                if Path(rc).is_absolute() or re.match(r"^[A-Za-z]:[\\/]", rc) or rc.startswith(("/", "\\")):
                    continue
                cand = (mf.parent / rc).resolve()
                # Enforce containment BEFORE calling .exists() so package links cannot escape root.
                if cand.is_relative_to(resolved_root) and cand.exists():
                    found_valid = True
                    break
            if not found_valid:
                broken.append(f"{mf.relative_to(root).as_posix()}:L{idx} ({kind}) -> {target}")
    return broken


def _is_reparse_point(path: Path) -> bool:
    if path.is_symlink():
        return True
    attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    return bool(attrs & 0x0400)


def _walk_fail(exc: OSError) -> None:
    raise exc


def _iter_scoped_files(root: Path, scope: str = "standalone_release") -> list[Path]:
    if scope not in VALID_SCOPES:
        raise ValueError(f"Unsupported scope: {scope!r}; expected one of {VALID_SCOPES}")
    bases = [root] if scope == "standalone_release" else [root / t for t in LIBRARY_TREES if (root / t).is_dir()]
    if scope == "dev_workspace":
        bases.extend(
            p for p in sorted(root.iterdir())
            if p.is_file() and p.name.lower() != ".git" and not _is_reparse_point(p)
        )
    files: list[Path] = []
    for base in bases:
        if base.is_file():
            files.append(base)
            continue
        for cur_root, dirnames, filenames in os.walk(base, topdown=True, followlinks=False, onerror=_walk_fail):
            wr = Path(cur_root)
            kept: list[str] = []
            for d in sorted(dirnames):
                if wr == root and d.lower() == ".git":
                    continue
                dp = wr / d
                if _is_reparse_point(dp):
                    continue
                kept.append(d)
            dirnames[:] = kept
            for fn in sorted(filenames):
                fp = wr / fn
                if wr == root and fn.lower() == ".git":
                    continue
                if not _is_reparse_point(fp):
                    files.append(fp)
    return files


def _scan_dir_hygiene(root: Path, base: Path, *, check_forbidden: bool, allow_root_git: bool = False) -> list[str]:
    issues: list[str] = []
    if base != root and _is_reparse_point(base):
        return [f"Symlink/reparse point found: {base.relative_to(root).as_posix()}"]
    for cur_root, dirnames, filenames in os.walk(base, topdown=True, followlinks=False, onerror=_walk_fail):
        wr = Path(cur_root)
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            dp = wr / d
            rel = dp.relative_to(root).as_posix()
            dl = d.lower()
            if wr == root and dl == ".git":
                if _is_reparse_point(dp):
                    issues.append(f"Symlink/reparse point found: {rel}")
                    continue
                if allow_root_git:
                    continue
                issues.append(f"Root .git refused in standalone_release: {rel}")
                continue
            if _is_reparse_point(dp):
                issues.append(f"Symlink/reparse point found: {rel}")
                continue
            if dl == "__pycache__":
                issues.append(f"__pycache__ found: {rel}")
                continue
            if dl == ".git":
                issues.append(f"Nested .git found: {rel}")
                continue
            if check_forbidden and (dl in FORBIDDEN_RELEASE_DIRS or dl.startswith(FORBIDDEN_DIR_PREFIXES)) and rel.lower() not in ALLOWED_FIXTURE_DIRS:
                issues.append(f"Forbidden dev/workspace dir in release tree: {rel}")
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fn in sorted(filenames):
            fp = wr / fn
            rel = fp.relative_to(root).as_posix()
            fnl = fn.lower()
            if _is_reparse_point(fp):
                issues.append(f"Symlink/reparse point found: {rel}")
            elif wr == root and fnl == ".git":
                if allow_root_git:
                    continue
                issues.append(f"Root .git file refused in standalone_release: {rel}")
            elif fnl == ".git":
                issues.append(f"Nested .git file found: {rel}")
            elif (
                fnl == ".env"
                or fnl.startswith((".env.", "_" + "v5_"))
                or fnl.endswith((".pem", ".key", ".bak", ".tmp", ".swp", ".orig"))
                or (fnl.endswith(".log") and not rel.lower().startswith(ALLOWED_FIXTURE_LOG_PREFIX))
            ):
                issues.append(f"Forbidden/secret artifact found: {rel}")
            elif fnl.endswith(".pyc"):
                issues.append(f".pyc found: {rel}")
    return issues


def _default_scope(root: Path = ROOT) -> str:
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import update_release_metadata as URM  # noqa: E402
    return URM.resolve_default_scope(root)


def _validate_dev_ci_dir(root: Path) -> list[str]:
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import update_release_metadata as URM  # noqa: E402
    return URM.validate_dev_ci_workflows(root)


def audit_tree_hygiene(root: Path, *, scope: str | None = None) -> list[str]:
    """Check tree cleanliness under explicit scope: 'standalone_release' (strict) or 'dev_workspace'."""
    eff_scope = scope or _default_scope(root)
    if eff_scope not in VALID_SCOPES:
        raise ValueError(f"Unsupported scope: {eff_scope!r}; expected one of {VALID_SCOPES}")
    if eff_scope == "standalone_release":
        return _scan_dir_hygiene(root, root, check_forbidden=True, allow_root_git=False)
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import update_release_metadata as URM  # noqa: E402
    issues: list[str] = []
    issues.extend(_validate_dev_ci_dir(root))
    for entry in sorted(root.iterdir()):
        en = entry.name.lower()
        if en == ".github":
            continue
        if _is_reparse_point(entry):
            issues.append(f"Symlink/reparse point found: {entry.name}")
        elif en == ".git":
            if not URM._is_valid_root_git(root):
                issues.append(f"Invalid root .git entry in dev_workspace: {entry.name}")
            continue
        elif entry.is_file() and (
            en == ".env"
            or en.startswith((".env.", "_" + "v5_"))
            or en.endswith((".pem", ".key", ".bak", ".tmp", ".swp", ".orig", ".pyc"))
        ):
            issues.append(f"Forbidden/secret artifact found: {entry.name}")
    for tree in LIBRARY_TREES:
        sub = root / tree
        if sub.is_dir():
            issues.extend(_scan_dir_hygiene(root, sub, check_forbidden=True, allow_root_git=False))
    return issues


def audit_installed_project(project_root: Path) -> list[str]:
    """Verify ONLY validated single-component managed entries inside <project>/.agents/skills/."""
    issues: list[str] = []
    agents_dir = project_root / ".agents"
    rules_dir = agents_dir / "rules"
    policies_dir = agents_dir / "policies"
    skills_dir = agents_dir / "skills"
    ledger = agents_dir / "installed-skills.json"
    for p in (project_root, agents_dir, rules_dir, policies_dir, skills_dir, ledger):
        if os.path.lexists(p) and _is_reparse_point(p):
            return [f"Reparse point refused: {p.name}"]
    if not ledger.is_file():
        return [f"Missing ownership ledger: {ledger.name}"]
    try:
        data = json.loads(ledger.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Unreadable ownership ledger: {type(exc).__name__}"]
    if data.get("schema_version") != "5.0.0" or not isinstance(data.get("managed_skills"), list):
        return ["Invalid ownership ledger schema"]
    if not skills_dir.is_dir():
        return ["Managed skills directory missing"]

    managed_root_dirs = {
        (skills_dir / row["skill_name"])
        for row in data["managed_skills"]
        if isinstance(row, dict)
        and isinstance(row.get("skill_name"), str)
        and _SKILL_NAME_RE.match(row["skill_name"])
        and not _RESERVED_WIN_NAMES.match(row["skill_name"])
    }
    if agents_dir.is_dir():
        for cur_root, dirnames, filenames in os.walk(agents_dir, topdown=True, followlinks=False, onerror=_walk_fail):
            wr = Path(cur_root)
            kept_dirs: list[str] = []
            for d in sorted(dirnames):
                dp = wr / d
                rel = dp.relative_to(agents_dir).as_posix()
                if d.lower() == ".github":
                    issues.append(f"Forbidden CI entry inside .agents/: {rel}")
                    continue
                if _is_reparse_point(dp):
                    if dp not in managed_root_dirs:
                        issues.append(f"Reparse point refused inside .agents/: {rel}")
                    continue
                if dp in managed_root_dirs:
                    continue
                kept_dirs.append(d)
            dirnames[:] = kept_dirs
            for fn in sorted(filenames):
                fp = wr / fn
                rel = fp.relative_to(agents_dir).as_posix()
                if fn.lower() == ".github":
                    issues.append(f"Forbidden CI entry inside .agents/: {rel}")
                elif _is_reparse_point(fp):
                    issues.append(f"Reparse point refused inside .agents/: {rel}")
    resolved_skills = skills_dir.resolve()
    for row in data["managed_skills"]:
        if not isinstance(row, dict):
            issues.append("Invalid managed_skills row type")
            continue
        name = row.get("skill_name")
        expected = row.get("tree_sha256")
        if (
            not isinstance(name, str)
            or not _SKILL_NAME_RE.match(name)
            or _RESERVED_WIN_NAMES.match(name)
            or not isinstance(expected, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected)
        ):
            issues.append(f"Invalid managed_skills entry rejected: {name!r}")
            continue
        target_dir = skills_dir / name
        if not target_dir.exists():
            issues.append(f"Managed skill missing: {name}")
            continue
        if _is_reparse_point(target_dir):
            issues.append(f"Managed skill is symlink/reparse point: {name}")
            continue
        resolved_target = target_dir.resolve()
        if not resolved_target.is_relative_to(resolved_skills) or resolved_target.parent != resolved_skills:
            issues.append(f"Managed skill escaped skills directory: {name}")
            continue
        if not resolved_target.is_dir():
            issues.append(f"Managed skill is not a directory: {name}")
            continue
        # Reject reparse points inside descendants before hashing
        reparse_inside = False
        for cur_r, dns, fns in os.walk(resolved_target, followlinks=False, onerror=_walk_fail):
            if any(d.lower() == ".github" for d in dns) or any(fn.lower() == ".github" for fn in fns):
                issues.append(f"Forbidden CI directory inside installed skill: {name}")
                reparse_inside = True
                break
            for entry in dns + fns:
                if _is_reparse_point(Path(cur_r) / entry):
                    issues.append(f"Descendant reparse point refused in managed skill: {name}")
                    reparse_inside = True
                    break
            if reparse_inside:
                break
        if reparse_inside:
            continue
        actual = tree_sha256(resolved_target)
        if actual != expected:
            issues.append(f"Managed skill checksum mismatch: {name}")
    if "managed_instructions" in data:
        if not isinstance(data["managed_instructions"], list):
            issues.append("Invalid managed_instructions type")
        else:
            for inst in data["managed_instructions"]:
                if not isinstance(inst, dict):
                    issues.append("Invalid managed_instructions row type")
                    continue
                ip = inst.get("path")
                ih = inst.get("sha256")
                if ip not in ("AGENTS.md", "rules/language-policy.md", "policies/skill-routing.md") or not isinstance(ih, str) or not re.fullmatch(r"[a-f0-9]{64}", ih):
                    issues.append(f"Invalid managed_instructions entry rejected: {ip!r}")
                    continue
                fp = project_root / ip if ip == "AGENTS.md" else agents_dir / ip
                parent_reparse = (
                    (ip.startswith("rules/") and _is_reparse_point(rules_dir))
                    or (ip.startswith("policies/") and _is_reparse_point(policies_dir))
                )
                if _is_reparse_point(project_root) or _is_reparse_point(agents_dir) or parent_reparse:
                    issues.append(f"Managed instruction ancestor reparse point refused: {ip}")
                    continue
                if not fp.is_file() or _is_reparse_point(fp):
                    issues.append(f"Managed instruction missing or reparse point: {ip}")
                    continue
                if sha256_file(fp) != ih:
                    issues.append(f"Managed instruction checksum mismatch: {ip}")
    return issues


def verify_internal_checksums(root: Path, *, require_present: bool = False, scope: str | None = None) -> list[str]:
    """Verify CHECKSUMS.sha256 inside root with strict containment and scope isolation before hashing."""
    eff_scope = scope or _default_scope(root)
    if eff_scope not in VALID_SCOPES:
        return [f"Unsupported scope: {eff_scope!r}"]
    scope_issues: list[str] = []
    if eff_scope == "dev_workspace":
        scope_issues.extend(_validate_dev_ci_dir(root))
    else:
        if os.path.lexists(root / ".github"):
            scope_issues.append("Forbidden .github directory in standalone_release scope")
        if os.path.lexists(root / ".git"):
            scope_issues.append("Forbidden .git in standalone_release scope")
    cs_path = root / "CHECKSUMS.sha256"
    if not cs_path.is_file():
        return scope_issues + (["Missing required internal CHECKSUMS.sha256"] if require_present else [])
    resolved_root = root.resolve()
    issues: list[str] = list(scope_issues)
    listed: dict[str, str] = {}
    for line_no, line in enumerate(cs_path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^([a-fA-F0-9]{64})  (.+)$", stripped)
        if not m:
            issues.append(f"CHECKSUMS.sha256:L{line_no}: malformed line")
            continue
        digest, rel = m.group(1).lower(), m.group(2)
        if (
            Path(rel).is_absolute()
            or re.match(r"^[A-Za-z]:[\\/]", rel)
            or rel.startswith(("/", "\\"))
            or ".." in PurePosixPath(rel.replace("\\", "/")).parts
        ):
            issues.append(f"CHECKSUMS.sha256:L{line_no}: unsafe path rejected: {rel}")
            continue
        if rel in listed:
            issues.append(f"CHECKSUMS.sha256:L{line_no}: duplicate entry {rel}")
        listed[rel] = digest
    actual_files = {
        p.relative_to(root).as_posix()
        for p in _iter_scoped_files(root, eff_scope)
        if p != cs_path
    }
    for missing in sorted(set(listed) - actual_files):
        issues.append(f"CHECKSUMS.sha256 missing file: {missing}")
    for extra in sorted(actual_files - set(listed)):
        issues.append(f"CHECKSUMS.sha256 unlisted file: {extra}")
    for rel, expected in sorted(listed.items()):
        fp = (root / rel).resolve()
        if not fp.is_relative_to(resolved_root):
            issues.append(f"CHECKSUMS.sha256 path escaped root: {rel}")
            continue
        if fp.is_file():
            actual = sha256_file(fp)
            if actual != expected:
                issues.append(f"CHECKSUMS.sha256 mismatch: {rel}")
    return issues


class TestReleaseIntegrity(unittest.TestCase):
    def test_catalog_counts_and_hashes(self) -> None:
        m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(m["library_version"], "V5.1.1-Hardened")
        self.assertEqual(len(m["skills"]), 34)
        self.assertEqual(len(m["presets"]), 25)
        aliases = [a for p in m["presets"] for a in p["aliases"]]
        self.assertEqual(len(aliases), 14)
        self.assertEqual(len(set(aliases)), 14)
        self.assertEqual(len(m["legacy_v4_1_presets"]), 11)

        dsb_scripts = str(ROOT / "skills" / "domain-skill-builder" / "scripts")
        if dsb_scripts not in sys.path:
            sys.path.insert(0, dsb_scripts)
        import _common as dsb_common
        self.assertEqual(dsb_common.CENTRAL_V5_SKILL_NAMES, frozenset(s["skill_name"] for s in m["skills"]))

        # Dependency cycle check
        deps = {s["skill_name"]: s["dependencies"] for s in m["skills"]}
        state: dict[str, int] = {}

        def dfs(node: str) -> None:
            st = state.get(node, 0)
            self.assertNotEqual(st, 1, f"Dependency cycle at {node}")
            if st == 2:
                return
            state[node] = 1
            for d in deps[node]:
                self.assertIn(d, deps, f"Unknown dep {d} from {node}")
                dfs(d)
            state[node] = 2

        for s in m["skills"]:
            dfs(s["skill_name"])
            sn = s["skill_name"]
            actual = tree_sha256(ROOT / "skills" / sn)
            self.assertEqual(actual, s["checksum"], f"Checksum mismatch: {sn}")
            self.assertRegex(s["checksum"], r"^[a-f0-9]{64}$", f"Unpinned checksum: {sn}")
            ve = s["verification_evidence"]
            self.assertEqual(actual, ve["skill_tree_sha256"], f"Evidence SHA mismatch: {sn}")
            for req in ("release_version", "implementation_version", "last_verified_version", "verification_scope", "environment", "test_records"):
                self.assertIn(req, ve, f"Missing {req} in {sn}")
            self.assertEqual(ve["release_version"], "V5.1.1-Hardened")
            for rec in ve["test_records"]:
                origin = rec.get("evidence_origin")
                self.assertIn(origin, ("standalone_release", "historical_staging_archive"), f"Invalid evidence_origin in {sn}: {rec}")
                if origin == "standalone_release":
                    for ref in (r.strip() for r in rec["evidence_ref"].split(";") if r.strip()):
                        self.assertTrue((ROOT / ref).resolve().exists(), f"Missing standalone evidence_ref in {sn}: {ref}")
                else:
                    summary_ref = rec.get("standalone_summary_ref", "")
                    self.assertTrue(summary_ref and (ROOT / summary_ref).resolve().exists(),
                                    f"Missing standalone_summary_ref in {sn}: {summary_ref}")

    def test_third_party_audit_parity(self) -> None:
        audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(audit["skills"]), 7)
        for s in audit["skills"]:
            sn = s["skill_name"]
            skill_dir = ROOT / "skills" / sn
            actual = tree_sha256(skill_dir)
            expected = s.get("release_tree_sha256") or s["candidate_tree_sha256"]
            self.assertEqual(actual, expected, sn)
            self.assertTrue((skill_dir / "LICENSE.txt").is_file(), f"Missing bundled LICENSE.txt in {sn}")

    def test_office_common_parity(self) -> None:
        common_dir = ROOT / "tools" / "office_common"
        self.assertTrue(common_dir.is_dir(), "Missing tools/office_common SSOT directory")
        self.assertFalse(_is_reparse_point(common_dir), "Reparse point refused in tools/office_common")
        expected_hash = tree_sha256(common_dir)
        for sk in ("docx", "pptx", "xlsx"):
            office_dir = ROOT / "skills" / sk / "scripts" / "office"
            self.assertTrue(office_dir.is_dir(), f"Missing {office_dir}")
            self.assertEqual(
                tree_sha256(office_dir),
                expected_hash,
                f"Office scripts drift between tools/office_common and skills/{sk}/scripts/office",
            )
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools" / "sync_office_common.py"), "--check"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)

    def test_clean_tree_no_cache_git_or_symlinks(self) -> None:
        scope = _default_scope(ROOT)
        issues = audit_tree_hygiene(ROOT, scope=scope)
        self.assertEqual(issues, [], f"Tree hygiene violations ({scope}):\n" + "\n".join(issues))

    def test_internal_checksums_if_present(self) -> None:
        req = os.environ.get("REQUIRE_INTERNAL_CHECKSUMS", "0") == "1"
        issues = verify_internal_checksums(ROOT, require_present=req, scope=_default_scope(ROOT))
        self.assertEqual(issues, [], "Internal CHECKSUMS.sha256 errors:\n" + "\n".join(issues))

    def test_no_ignored_fixtures_in_gitignore(self) -> None:
        gitattr = ROOT / ".gitattributes"
        self.assertTrue(gitattr.is_file(), "Missing .gitattributes to preserve exact byte checksums")
        self.assertIn("* -text", gitattr.read_text(encoding="utf-8"))
        gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for req in (
            "!tests/fixtures/synthetic_repo/.venv/",
            "!tests/fixtures/synthetic_repo/.venv/**",
            "!tests/fixtures/synthetic_repo/logs/",
            "!tests/fixtures/synthetic_repo/logs/*.log",
        ):
            self.assertIn(req, gi, f"Missing .gitignore fixture exception: {req}")

    def test_no_hardcoded_staging_or_personal_paths(self) -> None:
        scope = _default_scope(ROOT)
        file_scheme = "file:" + "///"
        for p in _iter_scoped_files(ROOT, scope):
            rel = p.relative_to(ROOT).as_posix()
            for pat in BANNED_PATTERNS:
                self.assertIsNone(pat.search(rel), f"Banned pattern {pat.pattern} in filename {rel}")
            if p.suffix.lower() in {".png", ".pdf", ".docx", ".pptx", ".xlsx", ".elf", ".zip"}:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if rel == ".gitignore":
                # Permit explicit ignore rules excluding the local dev workspace name.
                txt = "\n".join(
                    line for line in txt.splitlines()
                    if not re.match(r"^/?_" + r"v5_workspace(?:/|\.zip)?$", line.strip(), re.I)
                )
            for pat in BANNED_PATTERNS:
                self.assertIsNone(pat.search(txt), f"Banned pattern {pat.pattern} in {rel}")
            if p.suffix.lower() == ".md":
                self.assertNotIn(file_scheme, txt.lower(), f"{file_scheme} link found in {rel}")

    def test_relative_markdown_links_resolve(self) -> None:
        scope = _default_scope(ROOT)
        broken = find_broken_markdown_links(ROOT, scope=scope)
        self.assertEqual(broken, [], "Broken markdown links:\n" + "\n".join(broken))

    def test_powershell_syntax_clean(self) -> None:
        ps_exe = _resolve_powershell_exe()
        ps_files = [
            ROOT / "use-skills.ps1",
            ROOT / "tools" / "use-skills.ps1",
            ROOT / "tools" / "use-skills-menu.ps1",
            *sorted((ROOT / "examples").glob("*.ps1")),
        ]
        script = (
            "$errs = 0; "
            + "; ".join(
                f"$e = $null; [void][Management.Automation.Language.Parser]::ParseFile('{str(p)}', [ref]$null, [ref]$e); "
                f"if ($e) {{ Write-Output ('ERR {p.name}: ' + ($e -join ' | ')); $errs++ }}"
                for p in ps_files
            )
            + "; exit $errs"
        )
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)

    def test_eval_locks_independent_integrity(self) -> None:
        tools_dir = str(ROOT / "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import verify_eval_locks as VEL  # noqa: E402

        lock_rep = VEL.check_eval_locks(ROOT)
        self.assertTrue(lock_rep["passed"], lock_rep)
        self.assertEqual(lock_rep["historical_verified"], 8)
        schema_rep = VEL.check_eval_schemas(ROOT)
        self.assertTrue(schema_rep["passed"], schema_rep)


if __name__ == "__main__":
    unittest.main()
