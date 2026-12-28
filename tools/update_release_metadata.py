"""Sync computed SHA-256 hashes, file counts, and CHECKSUMS.sha256 for the skills library.

Strict safety guarantee:
- NEVER alters validation_status, security_status, test_records, or library_version.
- Only recomputes checksums, verification_evidence.skill_tree_sha256,
  third_party_audit release_tree_sha256 / release_file_count, and CHECKSUMS.sha256.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path, PurePosixPath

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from sync_office_common import _assert_no_reparse_ancestors, _is_reparse_point, _lexical_abs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "manifests" / "skills-manifest.json"
AUDIT_PATH = ROOT / "manifests" / "third_party_audit.json"
CHECKSUMS_PATH = ROOT / "CHECKSUMS.sha256"

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
FORBIDDEN_DIRS = frozenset(
    {
        "__pycache__",
        ".git",
        ".github",
        ".venv",
        "venv",
        ".agents",
        ".agents-tx",
        ".domain-kb",
        "node_modules",
        "external-repositories",
        "sandbox",
        "backup",
        "backups",
        "scratch",
        "staging",
        "dist",
        "build",
        ".pytest_cache",
        ".mypy_cache",
        "quarantine",
        "scratch_prompts",
    }
)
FORBIDDEN_DIR_PREFIXES = ("_v5_", "backup-", "backup_", "scratch_")
ALLOWED_FIXTURE_DIRS = frozenset(
    {
        "tests/fixtures/synthetic_repo/.venv",
        "tests/fixtures/synthetic_repo/node_modules",
        "tests/fixtures/synthetic_repo/build",
    }
)
FORBIDDEN_FILENAMES = frozenset({".git", ".env"})
FORBIDDEN_FILE_PREFIXES = (".env.", "_v5_")
FORBIDDEN_SUFFIXES = (".pyc", ".pem", ".key", ".bak", ".tmp", ".swp", ".orig")
ALLOWED_FIXTURE_LOG_PREFIX = "tests/fixtures/synthetic_repo/logs/"
_CI_WORKFLOW_RE = re.compile(r"^\.github/workflows/[A-Za-z0-9._-]+\.ya?ml$")
VALID_SCOPES = ("standalone_release", "dev_workspace")
_DEV_WORKSPACE_MARKERS: tuple[str, ...] = (
    ".github/workflows/verify-library.yml",
    "manifests/skills-manifest.json",
    "tools/verify_release.py",
    "tests/test_release_integrity.py",
    ".gitattributes",
    ".gitignore",
)
_GITDIR_POINTER_RE = re.compile(r"^gitdir:\s+\S")


def _is_valid_root_git(root: Path) -> bool:
    """Return True iff root/.git is a physical directory or a safe single-line worktree pointer file."""
    dot_git = root / ".git"
    if not os.path.lexists(dot_git) or _is_reparse_point(dot_git):
        return False
    if dot_git.is_dir():
        return True
    if not dot_git.is_file():
        return False
    try:
        raw = dot_git.read_bytes()
    except OSError:
        return False
    if len(raw) > 4096 or b"\x00" in raw:
        return False
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return False
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return len(lines) == 1 and bool(_GITDIR_POINTER_RE.match(lines[0]))


def resolve_default_scope(root: Path) -> str:
    """Resolve 'dev_workspace' vs 'standalone_release' without blindly trusting arbitrary .github dirs."""
    env_scope = os.environ.get("RELEASE_INTEGRITY_SCOPE")
    if env_scope:
        if env_scope not in VALID_SCOPES:
            raise ValueError(f"Unsupported RELEASE_INTEGRITY_SCOPE: {env_scope!r}")
        return env_scope
    root_abs = _lexical_abs(root)
    if _is_valid_root_git(root_abs):
        return "dev_workspace"
    if os.path.lexists(root_abs / ".git"):
        return "standalone_release"
    if all(
        os.path.lexists(root_abs / rel)
        and not _is_reparse_point(root_abs / rel)
        and (root_abs / rel).is_file()
        for rel in _DEV_WORKSPACE_MARKERS
    ):
        if not validate_dev_ci_workflows(root_abs):
            return "dev_workspace"
    return "standalone_release"


def validate_dev_ci_workflows(root: Path) -> list[str]:
    """Validate optional .github/workflows/*.yml files strictly (dev_workspace only)."""
    root_abs = _lexical_abs(root)
    gh_dir = root_abs / ".github"
    if not os.path.lexists(gh_dir):
        return []
    if _is_reparse_point(gh_dir) or not gh_dir.is_dir():
        return ["Invalid or reparse .github directory"]

    issues: list[str] = []
    wf_files: list[Path] = []
    for cur_root, dirnames, filenames in os.walk(gh_dir, topdown=True, followlinks=False, onerror=_walk_fail):
        wr = Path(cur_root)
        for d in sorted(dirnames):
            dp = wr / d
            if _is_reparse_point(dp):
                issues.append(f"Reparse point refused in .github: {dp.relative_to(root_abs).as_posix()}")
                continue
            rel_d = dp.relative_to(root_abs).as_posix()
            if rel_d != ".github/workflows":
                issues.append(f"Forbidden directory under .github (dev CI allowlist only permits .github/workflows/): {rel_d}")
        dirnames[:] = [d for d in sorted(dirnames) if (wr / d).relative_to(root_abs).as_posix() == ".github/workflows" and not _is_reparse_point(wr / d)]
        for fn in sorted(filenames):
            fp = wr / fn
            if _is_reparse_point(fp):
                issues.append(f"Reparse point refused in .github: {fp.relative_to(root_abs).as_posix()}")
                continue
            rel_f = fp.relative_to(root_abs).as_posix()
            if not _CI_WORKFLOW_RE.fullmatch(rel_f):
                issues.append(f"Forbidden non-workflow or nested file under .github/: {rel_f}")
                continue
            wf_files.append(fp)

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        yaml = None

    _uses_ref_re = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@(?:[0-9a-f]{40}|v\d+(?:\.\d+)*)$")

    for wf in wf_files:
        rel_w = wf.relative_to(root_abs).as_posix()
        txt = wf.read_text(encoding="utf-8", errors="replace")
        if "secrets." in txt or "write-all" in txt:
            issues.append(f"Disallowed secret or write-all reference in workflow: {rel_w}")
        if yaml is None:
            issues.append(f"PyYAML required for fail-closed workflow parsing ({rel_w})")
            continue
        if not txt.strip():
            issues.append(f"Empty workflow file: {rel_w}")
            continue
        try:
            parsed = yaml.safe_load(txt)
        except Exception as exc:
            issues.append(f"Invalid YAML in workflow {rel_w}: {exc}")
            continue
        if not isinstance(parsed, dict):
            issues.append(f"Workflow {rel_w} YAML root must be a mapping")
            continue
        has_on_key = "on" in parsed
        has_explicit_true_key = bool(re.search(r"(?m)^['\"]?true['\"]?\s*:", txt, re.I))
        has_true_on = (not has_on_key) and (True in parsed) and (not has_explicit_true_key) and bool(re.search(r"(?m)^on\s*:", txt))
        on_val = parsed.get("on") if has_on_key else (parsed.get(True) if has_true_on else None)
        valid_on = (has_on_key or has_true_on) and (
            (isinstance(on_val, str) and bool(on_val.strip()))
            or (isinstance(on_val, list) and len(on_val) > 0 and all(isinstance(x, str) and bool(x.strip()) for x in on_val))
            or (isinstance(on_val, dict) and len(on_val) > 0)
        )
        if not valid_on or has_explicit_true_key:
            issues.append(f"Workflow {rel_w} must define non-empty trigger 'on'")
            continue
        if parsed.get("permissions") != {"contents": "read"}:
            issues.append(f"Workflow {rel_w} must enforce top-level permissions: contents: read")
            continue
        jobs = parsed.get("jobs")
        if not isinstance(jobs, dict) or not jobs:
            issues.append(f"Workflow {rel_w} must define non-empty 'jobs' mapping")
            continue

        def _is_disabled_if(cond: Any) -> bool:
            if cond is False or cond == 0:
                return True
            if isinstance(cond, str):
                s = cond.strip().lower()
                return s in ("false", "0") or bool(re.fullmatch(r"\$\{\{\s*(?:false|0)\s*\}\}", s))
            return False

        def _is_continue_on_error(val: Any) -> bool:
            if val is None or val is False or val == 0:
                return False
            if val is True or val == 1:
                return True
            if isinstance(val, str):
                s = val.strip().lower()
                if s in ("", "false", "0"):
                    return False
                return True
            return True

        def _extract_job_runners(jcfg_obj: dict[str, Any]) -> list[str]:
            raw_ro = jcfg_obj.get("runs-on")
            ro_items = [raw_ro] if isinstance(raw_ro, str) else ([r for r in raw_ro if isinstance(r, str)] if isinstance(raw_ro, list) else [])
            matrix = (jcfg_obj.get("strategy") or {}).get("matrix") if isinstance(jcfg_obj.get("strategy"), dict) else None
            out_r: list[str] = []
            for r_item in ro_items:
                m_mat = re.fullmatch(r"\$\{\{\s*matrix\.([A-Za-z0-9_-]+)\s*\}\}", r_item.strip())
                if m_mat and isinstance(matrix, dict):
                    mkey = m_mat.group(1)
                    vals = matrix.get(mkey)
                    if isinstance(vals, list):
                        out_r.extend(str(v).strip().lower() for v in vals if isinstance(v, str) and v.strip())
                    inc = matrix.get("include")
                    if isinstance(inc, list):
                        for row in inc:
                            if isinstance(row, dict) and isinstance(row.get(mkey), str) and row[mkey].strip():
                                out_r.append(row[mkey].strip().lower())
                else:
                    out_r.append(r_item.strip().lower())
            return out_r

        def _strip_shell_comment(line: str) -> str:
            in_s = False
            in_d = False
            esc = False
            for idx_c, ch in enumerate(line):
                if esc:
                    esc = False
                    continue
                if ch == "\\" and not in_s:
                    esc = True
                    continue
                if ch == "'" and not in_d:
                    in_s = not in_s
                elif ch == '"' and not in_s:
                    in_d = not in_d
                elif ch == "#" and not in_s and not in_d and (idx_c == 0 or line[idx_c - 1].isspace()):
                    return line[:idx_c].strip()
            return line.strip()

        def _split_shell_commands(run_text: str) -> list[list[str]]:
            cmds_out: list[list[str]] = []
            for raw_ln in run_text.splitlines():
                cleaned = _strip_shell_comment(raw_ln)
                if not cleaned:
                    continue
                segs = re.split(r"(\s*(?:&&|\|\||;)\s*)", cleaned)
                skip_next = False
                for seg_i in range(0, len(segs), 2):
                    part = segs[seg_i].strip()
                    op_after = segs[seg_i + 1].strip() if (seg_i + 1) < len(segs) else ""
                    op_before = segs[seg_i - 1].strip() if seg_i >= 2 else ""
                    if skip_next:
                        skip_next = False
                        continue
                    part = re.sub(r"^(?:then|else|do)\s+", "", part)
                    part = re.sub(r"^(?:[A-Za-z_][A-Za-z0-9_]*=[^\s]+\s+)+", "", part).strip()
                    if not part:
                        continue
                    if op_before == "&&" and segs[seg_i - 2].strip().lower() in ("false", "exit 1", "return 1"):
                        continue
                    if re.match(r"^if\s+false\b", part, re.I):
                        skip_next = True
                        continue
                    if op_after == "||" and (seg_i + 2) < len(segs):
                        rhs = segs[seg_i + 2].strip().lower()
                        if re.match(r"^(?:true|:|echo|printf|write-output|write-host|exit\s+0|return\s+0)\b", rhs):
                            continue
                    if re.match(r"^(?:echo|printf|write-output|write-host|true|false|fi|done|esac|:)\b", part, re.I):
                        continue
                    try:
                        toks = shlex.split(part, posix=True)
                    except ValueError:
                        continue
                    if toks:
                        cmds_out.append(toks)
            return cmds_out

        def _parse_python_cmd(tokens: list[str]) -> tuple[str, list[str]] | None:
            if not tokens:
                return None
            exe_name = Path(tokens[0].replace("\\", "/")).name.lower()
            if exe_name in ("pip", "pip3", "pip.exe", "pip3.exe"):
                return ("pip", tokens[1:])
            if not re.fullmatch(r"python(?:\d+(?:\.\d+)*)?(?:\.exe)?", exe_name):
                return None
            i = 1
            safe_flags = {"-b", "-u", "-e", "-s", "-i"}
            while i < len(tokens) and tokens[i].startswith("-") and tokens[i] != "-":
                flag = tokens[i]
                if flag in ("-m",):
                    break
                if flag.lower() in safe_flags:
                    i += 1
                    continue
                return None
            if i + 1 < len(tokens) and tokens[i] == "-m":
                mod_name = tokens[i + 1]
                if mod_name == "unittest":
                    return ("unittest", tokens[i + 2 :])
                if mod_name == "pip":
                    return ("pip", tokens[i + 2 :])
                return None
            if i < len(tokens):
                script_norm = tokens[i].replace("\\", "/").lstrip("./")
                if script_norm.startswith("tools/") and script_norm.endswith(".py"):
                    return (f"script:{script_norm}", tokens[i + 1 :])
            return None

        def _get_opt_value(args_list: list[str], short_f: str, long_f: str) -> str | None:
            for idx_a, tok in enumerate(args_list):
                if tok in (short_f, long_f) and (idx_a + 1) < len(args_list):
                    return args_list[idx_a + 1]
                if tok.startswith(long_f + "="):
                    return tok.split("=", 1)[1]
                if len(tok) > len(short_f) and tok.startswith(short_f):
                    return tok[len(short_f) :]
            return None

        all_uses: list[tuple[str, Any, dict[str, Any]]] = []
        parsed_cmds: list[tuple[str, list[str], bool, str]] = []
        enabled_runners: list[str] = []
        enabled_jobs = 0
        for jname, jcfg in jobs.items():
            if not isinstance(jcfg, dict):
                issues.append(f"Job {jname!r} in {rel_w} must be a mapping")
                continue
            if "permissions" in jcfg:
                jperm = jcfg["permissions"]
                if not isinstance(jperm, dict) or any(v not in ("read", "none") for v in jperm.values()):
                    issues.append(f"Job {jname!r} in {rel_w} escalates permissions beyond read/none: {jperm!r}")
            runs_on = jcfg.get("runs-on")
            valid_runner = (isinstance(runs_on, str) and bool(runs_on.strip())) or (
                isinstance(runs_on, list) and len(runs_on) > 0 and all(isinstance(r, str) and bool(r.strip()) for r in runs_on)
            )
            if not valid_runner:
                issues.append(f"Job {jname!r} in {rel_w} must define valid 'runs-on'")
            job_disabled = _is_disabled_if(jcfg.get("if"))
            job_coe = _is_continue_on_error(jcfg.get("continue-on-error"))
            if not job_disabled:
                enabled_jobs += 1
                enabled_runners.extend(_extract_job_runners(jcfg))
            steps = jcfg.get("steps")
            if not isinstance(steps, list) or not steps:
                issues.append(f"Job {jname!r} in {rel_w} must define non-empty 'steps' list")
                continue
            for s_idx, step in enumerate(steps):
                if not isinstance(step, dict):
                    issues.append(f"Job {jname!r} step {s_idx} in {rel_w} must be a mapping")
                    continue
                uses_val = step.get("uses")
                run_val = step.get("run")
                has_uses = isinstance(uses_val, str) and bool(uses_val.strip())
                has_run = isinstance(run_val, str) and bool(run_val.strip())
                if not has_uses and not has_run:
                    issues.append(f"Job {jname!r} step {s_idx} in {rel_w} must define 'uses' or 'run'")
                step_active = (not job_disabled) and (not _is_disabled_if(step.get("if")))
                step_coe = job_coe or _is_continue_on_error(step.get("continue-on-error"))
                step_if = str(step.get("if") or "").strip()
                if has_uses:
                    u = str(uses_val).strip()
                    if not _uses_ref_re.fullmatch(u):
                        issues.append(f"Job {jname!r} in {rel_w} uses unpinned action reference: {u!r}")
                    if step_active and not step_coe:
                        all_uses.append((u, step.get("with") if isinstance(step.get("with"), dict) else {}, step))
                if has_run and step_active:
                    for toks in _split_shell_commands(str(run_val)):
                        pc = _parse_python_cmd(toks)
                        if pc is not None:
                            parsed_cmds.append((pc[0], pc[1], step_coe, step_if))

        if enabled_jobs == 0:
            issues.append(f"Workflow {rel_w} has no enabled jobs")

        if rel_w == ".github/workflows/verify-library.yml":
            if not any(r.startswith("windows-") for r in enabled_runners):
                issues.append(f"Workflow {rel_w} missing active windows runner in matrix/runs-on")
            if not any(r.startswith(("ubuntu-", "linux")) for r in enabled_runners):
                issues.append(f"Workflow {rel_w} missing active linux runner in matrix/runs-on")
            if not any(u.startswith("actions/checkout@") for u, _, _ in all_uses):
                issues.append(f"Workflow {rel_w} missing active pinned actions/checkout step")
            setup_py = [(u, w) for u, w, _ in all_uses if u.startswith("actions/setup-python@")]
            if not setup_py or not any(str(w.get("python-version") or "").strip() for _, w in setup_py):
                issues.append(f"Workflow {rel_w} missing active pinned actions/setup-python with python-version")

            active_cmds = [(kind, args_l, s_if) for kind, args_l, coe, s_if in parsed_cmds if not coe]
            coe_req_cmds = [
                kind for kind, _args_l, coe, _s_if in parsed_cmds
                if coe and (kind == "unittest" or kind.startswith("script:tools/"))
            ]
            if coe_req_cmds:
                issues.append(f"Workflow {rel_w} forbids continue-on-error on verification step(s): {coe_req_cmds}")
            mutating_cmds = [
                f"{kind} {' '.join(args_l)}"
                for kind, args_l, _s_if in active_cmds
                if (
                    (kind == "script:tools/update_release_metadata.py" and any(f in args_l for f in ("--apply", "--relock-evals", "--relock", "--write")))
                    or (kind == "script:tools/sync_office_common.py" and any(f in args_l for f in ("--apply", "--sync")))
                    or (kind == "script:tools/verify_eval_locks.py" and any(f in args_l for f in ("--apply", "--relock", "--relock-evals", "--update")))
                )
            ]
            if mutating_cmds:
                issues.append(f"Workflow {rel_w} forbids write/mutating verification commands: {mutating_cmds}")

            pip_installs = [
                args_l for kind, args_l, _ in active_cmds
                if kind == "pip" and "install" in args_l and not any(f in args_l for f in ("-h", "--help", "--dry-run"))
            ]
            pip_pkgs = {
                re.split(r"[=<>!~\[]", tok.lower(), 1)[0]
                for args_l in pip_installs
                for tok in args_l
                if tok != "install" and not tok.startswith("-")
            }
            if "pymupdf" not in pip_pkgs:
                issues.append(f"Workflow {rel_w} missing executable pip install for pymupdf")
            if "pyyaml" not in pip_pkgs:
                issues.append(f"Workflow {rel_w} missing executable pip install for pyyaml")

            def _is_valid_unittest(args_l: list[str], s_if: str) -> bool:
                if "discover" not in args_l or any(f in args_l for f in ("-h", "--help", "-k")):
                    return False
                if "runner.os" in s_if:
                    return False
                sd = _get_opt_value(args_l, "-s", "--start-directory")
                pat = _get_opt_value(args_l, "-p", "--pattern")
                if sd is not None and sd.replace("\\", "/").strip("./") != "tests":
                    return False
                if pat is not None and pat not in ("test_*.py", "test*.py"):
                    return False
                return True

            def _has_check_script(script_rel: str) -> bool:
                for kind, args_l, _ in active_cmds:
                    if kind != f"script:{script_rel}":
                        continue
                    if any(f in args_l for f in ("-h", "--help", "--apply", "--sync", "--write", "--relock", "--relock-evals")):
                        continue
                    if "--check" in args_l or "--verify-only" in args_l:
                        return True
                return False

            def _eval_locks_ok() -> bool:
                saw_locks = False
                saw_schemas = False
                for kind, args_l, _ in active_cmds:
                    if kind != "script:tools/verify_eval_locks.py":
                        continue
                    if any(f in args_l for f in ("-h", "--help", "--relock", "--relock-evals", "--apply", "--update")):
                        continue
                    has_cl = "--check-locks" in args_l
                    has_cs = "--check-schemas" in args_l
                    if not has_cl and not has_cs:
                        return True
                    if has_cl:
                        saw_locks = True
                    if has_cs:
                        saw_schemas = True
                return saw_locks and saw_schemas

            def _verify_rel_flag_ok(flag: str) -> bool:
                return any(
                    kind == "script:tools/verify_release.py"
                    and flag in args_l
                    and not any(f in args_l for f in ("-h", "--help"))
                    for kind, args_l, _ in active_cmds
                )

            for req_label, req_ok in (
                ("unittest discovery", any(_is_valid_unittest(a, si) for k, a, si in active_cmds if k == "unittest")),
                ("sync_office_common check", _has_check_script("tools/sync_office_common.py")),
                ("audit_skill_budget check", _has_check_script("tools/audit_skill_budget.py")),
                ("verify_eval_locks check", _eval_locks_ok()),
                ("update_release_metadata check", _has_check_script("tools/update_release_metadata.py")),
                ("verify_release --zip-only", _verify_rel_flag_ok("--zip-only")),
                ("verify_release --package-smoke", _verify_rel_flag_ok("--package-smoke")),
            ):
                if not req_ok:
                    issues.append(f"Workflow {rel_w} missing required valid verification gate ({req_label})")
    return issues


def _walk_fail(exc: OSError) -> None:
    raise exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _iter_clean_files(base: Path, *, root_for_git: Path | None = None, scope: str | None = None) -> list[Path]:
    base_abs = _lexical_abs(base)
    _assert_no_reparse_ancestors(None, base_abs)
    git_root_abs = _lexical_abs(root_for_git) if root_for_git is not None else None
    eff_scope = scope if scope is not None else (resolve_default_scope(git_root_abs) if git_root_abs is not None else "standalone_release")
    if eff_scope not in VALID_SCOPES:
        raise ValueError(f"Unsupported scope: {eff_scope!r}")
    files: list[Path] = []
    for cur_root, dirnames, filenames in os.walk(base_abs, topdown=True, followlinks=False, onerror=_walk_fail):
        wr = Path(cur_root)
        kept: list[str] = []
        for d in sorted(dirnames):
            dp = wr / d
            dl = d.lower()
            if git_root_abs is not None and wr == git_root_abs and dl == ".git":
                if _is_reparse_point(dp):
                    raise RuntimeError(f"Reparse point refused: {dp}")
                if eff_scope == "dev_workspace":
                    continue
                raise RuntimeError(f"Forbidden directory refused in {eff_scope}: {dp}")
            if git_root_abs is not None and wr == git_root_abs and dl == ".github" and eff_scope == "dev_workspace":
                ci_issues = validate_dev_ci_workflows(git_root_abs)
                if ci_issues:
                    raise RuntimeError(f"Invalid CI workflow in dev_workspace: {'; '.join(ci_issues)}")
                continue
            if _is_reparse_point(dp):
                raise RuntimeError(f"Reparse point refused: {dp}")
            rel_dir = dp.relative_to(base_abs).as_posix().lower()
            if (dl in FORBIDDEN_DIRS or dl.startswith(FORBIDDEN_DIR_PREFIXES)) and rel_dir not in ALLOWED_FIXTURE_DIRS:
                raise RuntimeError(f"Forbidden directory refused: {dp}")
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            fp = wr / fn
            fnl = fn.lower()
            rel_file = fp.relative_to(base_abs).as_posix().lower()
            if _is_reparse_point(fp):
                raise RuntimeError(f"Reparse point refused: {fp}")
            if git_root_abs is not None and wr == git_root_abs and fnl == ".git":
                if eff_scope == "dev_workspace" and _is_valid_root_git(git_root_abs):
                    continue
                raise RuntimeError(f"Forbidden file refused in {eff_scope}: {fp}")
            if (
                fnl in FORBIDDEN_FILENAMES
                or fnl.startswith(FORBIDDEN_FILE_PREFIXES)
                or fnl.endswith(FORBIDDEN_SUFFIXES)
                or (fnl.endswith(".log") and not rel_file.startswith(ALLOWED_FIXTURE_LOG_PREFIX))
            ):
                raise RuntimeError(f"Forbidden file refused: {fp}")
            files.append(fp)
    return files


def tree_sha256_and_count(root: Path) -> tuple[str, int]:
    base_abs = _lexical_abs(root)
    files = _iter_clean_files(base_abs)
    entries = sorted((p.relative_to(base_abs).as_posix(), sha256_file(p)) for p in files)
    digest = hashlib.sha256("".join(f"{r}:{h}\n" for r, h in entries).encode("utf-8")).hexdigest().lower()
    return digest, len(files)


def compute_checksums_lines(root: Path, *, scope: str | None = None) -> list[str]:
    base_abs = _lexical_abs(root)
    checksums_abs = base_abs / "CHECKSUMS.sha256"
    files = [
        p for p in _iter_clean_files(base_abs, root_for_git=base_abs, scope=scope)
        if p != checksums_abs
    ]
    rows = sorted((p.relative_to(base_abs).as_posix(), sha256_file(p)) for p in files)
    return [f"{digest}  {rel}" for rel, digest in rows]


def _read_checksums_map(cs_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not cs_path.is_file():
        return out
    for line in cs_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^([a-fA-F0-9]{64})  (.+)$", stripped)
        if not m:
            raise RuntimeError(f"Malformed line in {cs_path.name}: {line!r}")
        digest, rel = m.group(1).lower(), m.group(2)
        if ".." in PurePosixPath(rel.replace("\\", "/")).parts:
            raise RuntimeError(f"Unsafe path in {cs_path.name}: {rel!r}")
        out[rel] = digest
    return out


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _atomic_write_text(path: Path, text: str) -> None:
    _atomic_write_bytes(path, text.encode("utf-8"))


def _validate_skill_slug(sn: object, skills_resolved: Path) -> tuple[str | None, str | None]:
    if not isinstance(sn, str) or not _SLUG_RE.fullmatch(sn):
        return None, f"Invalid skill slug rejected: {sn!r}"
    skill_dir = skills_resolved.parent / "skills" / sn
    if not os.path.lexists(skill_dir):
        return None, f"Missing skill directory: skills/{sn}"
    if _is_reparse_point(skill_dir):
        return None, f"Reparse point refused at skills/{sn}"
    if not skill_dir.is_dir():
        return None, f"Missing skill directory: skills/{sn}"
    if skill_dir.resolve().parent != skills_resolved:
        return None, f"Path traversal outside skills/: {sn!r}"
    return sn, None


def run(*, apply: bool, root: Path = ROOT, scope: str | None = None) -> tuple[int, list[str]]:
    root_abs = _lexical_abs(root)
    _assert_no_reparse_ancestors(None, root_abs)
    structural_errors: list[str] = []
    issues: list[str] = []
    manifest_p = root_abs / "manifests" / "skills-manifest.json"
    audit_p = root_abs / "manifests" / "third_party_audit.json"
    checksums_p = root_abs / "CHECKSUMS.sha256"
    skills_dir_root = root_abs / "skills"

    for p in (manifest_p, audit_p, checksums_p, skills_dir_root):
        if os.path.lexists(p):
            _assert_no_reparse_ancestors(root_abs, p)

    if not manifest_p.is_file():
        return 1, [f"Missing manifest file: {manifest_p}"]
    if not audit_p.is_file():
        return 1, [f"Missing third-party audit file: {audit_p}"]

    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    audit = json.loads(audit_p.read_text(encoding="utf-8"))

    if not isinstance(manifest, dict) or not isinstance(manifest.get("skills"), list):
        return 1, ["Manifest must be an object with a skills list"]
    if not isinstance(audit, dict) or not isinstance(audit.get("skills"), list):
        return 1, ["third_party_audit must be an object with a skills list"]
    if not skills_dir_root.is_dir():
        return 1, [f"Missing skills directory: {skills_dir_root}"]
    skills_resolved = skills_dir_root.resolve()

    manifest_slugs: set[str] = set()
    apache_slugs: set[str] = set()
    for entry in manifest["skills"]:
        if not isinstance(entry, dict):
            structural_errors.append("Manifest skill entry must be an object")
            continue
        sn_raw = entry.get("skill_name")
        if not isinstance(sn_raw, str) or not sn_raw:
            structural_errors.append("Manifest skill entry missing valid skill_name")
            continue
        sn, slug_err = _validate_skill_slug(sn_raw, skills_resolved)
        if slug_err:
            structural_errors.append(slug_err)
            continue
        assert sn is not None
        if sn in manifest_slugs:
            structural_errors.append(f"Duplicate manifest skill_name: {sn}")
            continue
        manifest_slugs.add(sn)
        if entry.get("license") == "Apache-2.0":
            apache_slugs.add(sn)
        skill_md_p = root_abs / "skills" / sn / "SKILL.md"
        if not skill_md_p.is_file() or _is_reparse_point(skill_md_p):
            structural_errors.append(f"Missing or unsafe SKILL.md for skill: skills/{sn}/SKILL.md")
        if not isinstance(entry.get("verification_evidence"), dict):
            structural_errors.append(f"Missing verification_evidence object for skill: {sn}")

    if not isinstance(manifest.get("presets"), list):
        structural_errors.append("Manifest must include a presets list")
    elif not structural_errors:
        for preset in manifest["presets"]:
            if not isinstance(preset, dict):
                structural_errors.append("Manifest preset entry must be an object")
                continue
            tiers = preset.get("tiers")
            if not isinstance(tiers, dict):
                structural_errors.append("Manifest preset entry missing tiers dict")
                continue
            for tier_name, tier_skills in tiers.items():
                if not isinstance(tier_skills, list):
                    structural_errors.append(f"Preset tier '{tier_name}' must be a list")
                    continue
                for ref in tier_skills:
                    if not isinstance(ref, str) or ref not in manifest_slugs:
                        structural_errors.append(f"Preset references unknown skill: {ref!r}")

    audit_slugs: set[str] = set()
    for entry in audit["skills"]:
        if not isinstance(entry, dict):
            structural_errors.append("third_party_audit entry must be an object")
            continue
        sn_raw = entry.get("skill_name")
        if not isinstance(sn_raw, str) or not sn_raw:
            structural_errors.append("third_party_audit entry missing valid skill_name")
            continue
        sn, slug_err = _validate_skill_slug(sn_raw, skills_resolved)
        if slug_err:
            structural_errors.append(f"Missing third-party skill directory: skills/{sn_raw}" if "Missing skill directory" in slug_err else slug_err)
            continue
        assert sn is not None
        if sn in audit_slugs:
            structural_errors.append(f"Duplicate third_party_audit skill_name: {sn}")
            continue
        audit_slugs.add(sn)

    for ap_slug in sorted(apache_slugs - audit_slugs):
        structural_errors.append(f"Apache-2.0 skill missing from third_party_audit: {ap_slug}")

    if structural_errors:
        return 1, structural_errors

    # Preflight scan & single-pass hashing of the entire clean release tree BEFORE any write.
    clean_files = [
        p for p in _iter_clean_files(root_abs, root_for_git=root_abs, scope=scope)
        if p != checksums_p
    ]
    repo_hashes: dict[str, str] = {
        p.relative_to(root_abs).as_posix(): sha256_file(p) for p in clean_files
    }

    def _skill_tree_from_repo_hashes(sn: str) -> tuple[str, int]:
        prefix = f"skills/{sn}/"
        sub = sorted((rel[len(prefix):], h) for rel, h in repo_hashes.items() if rel.startswith(prefix))
        digest = hashlib.sha256("".join(f"{r}:{h}\n" for r, h in sub).encode("utf-8")).hexdigest().lower()
        return digest, len(sub)

    manifest_changed = False
    for entry in manifest["skills"]:
        sn = entry["skill_name"]
        ve = entry["verification_evidence"]
        digest, _ = _skill_tree_from_repo_hashes(sn)
        if entry.get("checksum") != digest:
            issues.append(f"manifest checksum drift for {sn}: {entry.get('checksum')} != {digest}")
            if apply:
                entry["checksum"] = digest
                manifest_changed = True
        if ve.get("skill_tree_sha256") != digest:
            issues.append(f"manifest skill_tree_sha256 drift for {sn}: {ve.get('skill_tree_sha256')} != {digest}")
            if apply:
                ve["skill_tree_sha256"] = digest
                manifest_changed = True

    audit_changed = False
    for entry in audit["skills"]:
        sn = entry["skill_name"]
        digest, fcount = _skill_tree_from_repo_hashes(sn)
        if entry.get("release_tree_sha256") != digest:
            issues.append(f"third_party_audit release_tree_sha256 drift for {sn}: {entry.get('release_tree_sha256')} != {digest}")
            if apply:
                entry["release_tree_sha256"] = digest
                audit_changed = True
        if entry.get("release_file_count") != fcount:
            issues.append(f"third_party_audit release_file_count drift for {sn}: {entry.get('release_file_count')} != {fcount}")
            if apply:
                entry["release_file_count"] = fcount
                audit_changed = True

    manifest_text: str | None = None
    audit_text: str | None = None
    if apply and manifest_changed:
        manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        repo_hashes["manifests/skills-manifest.json"] = sha256_bytes(manifest_text.encode("utf-8"))
    if apply and audit_changed:
        audit_text = json.dumps(audit, indent=2, ensure_ascii=False) + "\n"
        repo_hashes["manifests/third_party_audit.json"] = sha256_bytes(audit_text.encode("utf-8"))

    # Compute CHECKSUMS.sha256 using staged post-update manifest/audit digests before writing any file.
    expected_lines = [f"{digest}  {rel}" for rel, digest in sorted(repo_hashes.items())]
    expected_text = "\n".join(expected_lines) + "\n"
    actual_text = checksums_p.read_text(encoding="utf-8").replace("\r\n", "\n") if checksums_p.is_file() else ""
    checksums_changed = actual_text != expected_text
    if checksums_changed:
        expected_map = repo_hashes
        actual_map = _read_checksums_map(checksums_p)
        added = sorted(set(expected_map) - set(actual_map))
        removed = sorted(set(actual_map) - set(expected_map))
        changed = sorted(k for k in (set(expected_map) & set(actual_map)) if expected_map[k] != actual_map[k])
        issues.append(
            f"CHECKSUMS.sha256 out of sync (added={len(added)}, removed={len(removed)}, changed={len(changed)})"
        )

    if apply:
        staged_writes: list[tuple[Path, str]] = []
        if manifest_text is not None:
            staged_writes.append((manifest_p, manifest_text))
        if audit_text is not None:
            staged_writes.append((audit_p, audit_text))
        if checksums_changed:
            staged_writes.append((checksums_p, expected_text))

        if staged_writes:
            backups: list[tuple[Path, bytes | None]] = [
                (p, p.read_bytes() if p.is_file() else None) for p, _ in staged_writes
            ]
            written: list[tuple[Path, bytes | None]] = []
            try:
                for (target_p, new_text), (_, prev_bytes) in zip(staged_writes, backups):
                    _atomic_write_text(target_p, new_text)
                    written.append((target_p, prev_bytes))
            except BaseException as write_exc:
                rollback_errors: list[str] = []
                for rollback_p, prev_bytes in reversed(written):
                    try:
                        if prev_bytes is None:
                            rollback_p.unlink(missing_ok=True)
                        else:
                            _atomic_write_bytes(rollback_p, prev_bytes)
                    except OSError as rb_exc:
                        rollback_errors.append(f"{rollback_p.name}: {rb_exc}")
                if rollback_errors:
                    raise RuntimeError(f"ROLLBACK_INCOMPLETE: {'; '.join(rollback_errors)}") from write_exc
                raise

        if scope is None:
            return run(apply=False, root=root_abs)
        return run(apply=False, root=root_abs, scope=scope)
    return (0 if not issues else 1), issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check or update release checksums and manifest/audit tree hashes.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Read-only check (default).")
    mode.add_argument("--verify-only", action="store_true", help="Alias for --check.")
    mode.add_argument("--apply", action="store_true", help="Update computed hashes and CHECKSUMS.sha256.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root path.")
    parser.add_argument("--scope", choices=("auto", *VALID_SCOPES), default="auto", help="Validation scope.")
    args = parser.parse_args(argv)

    do_apply = bool(args.apply)
    eff_scope = None if args.scope == "auto" else args.scope
    rc, messages = run(apply=do_apply, root=_lexical_abs(args.root), scope=eff_scope)
    if rc == 0:
        print("OK: metadata and CHECKSUMS.sha256 verified." if not do_apply else "UPDATED: metadata and CHECKSUMS.sha256 synced and verified.")
    else:
        for msg in messages:
            print(msg, file=sys.stderr if not do_apply else sys.stdout)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
