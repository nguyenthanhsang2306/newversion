"""Accept all tracked changes in a DOCX file using LibreOffice.

Requires LibreOffice (soffice) to be installed.
Modified for V5.0 to isolate each macro profile, stage output safely, and report execution failures.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from office.soffice import get_soffice_env

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TRACKED_CHANGE_TAGS = frozenset(
    {
        f"{{{W_NS}}}{local}"
        for local in (
            "ins",
            "del",
            "moveFrom",
            "moveTo",
            "rPrChange",
            "pPrChange",
            "sectPrChange",
            "tblPrChange",
            "trPrChange",
            "tcPrChange",
            "tblGridChange",
            "tblPrExChange",
            "numberingChange",
        )
    }
)


def _verify_clean_docx(docx_path: Path) -> str | None:
    """Validate OOXML ZIP structure and confirm no tracked-change tags remain in word/*.xml."""
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            corrupt_entry = zf.testzip()
            if corrupt_entry is not None:
                return f"Corrupted DOCX ZIP entry: {corrupt_entry}"
            names = zf.namelist()
            if "word/document.xml" not in names:
                return "Missing word/document.xml in output DOCX"
            for name in sorted(names):
                if not (name.startswith("word/") and name.endswith(".xml")):
                    continue
                raw_xml = zf.read(name)
                upper_xml = raw_xml.upper()
                if b"<!DOCTYPE" in upper_xml or b"<!ENTITY" in upper_xml:
                    return f"Disallowed XML declaration in {name}"
                root = ET.fromstring(raw_xml)
                for elem in root.iter():
                    if elem.tag in TRACKED_CHANGE_TAGS:
                        local = elem.tag.rsplit("}", 1)[-1]
                        return f"Unaccepted tracked change <w:{local}> remains in {name}"
    except (zipfile.BadZipFile, ET.ParseError, OSError) as e:
        return f"Invalid DOCX output: {e}"
    return None

ACCEPT_CHANGES_MACRO = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic">
    Sub AcceptAllTrackedChanges()
        Dim document As Object
        Dim dispatcher As Object

        document = ThisComponent.CurrentController.Frame
        dispatcher = createUnoService("com.sun.star.frame.DispatchHelper")

        dispatcher.executeDispatch(document, ".uno:AcceptAllTrackedChanges", "", 0, Array())
        ThisComponent.store()
        ThisComponent.close(True)
    End Sub
</script:module>"""


def accept_changes(
    input_file: str,
    output_file: str,
) -> tuple[None, str]:
    input_path = Path(input_file)
    output_path = Path(output_file)

    if not input_path.exists():
        return None, f"Error: Input file not found: {input_file}"

    if not input_path.suffix.lower() == ".docx":
        return None, f"Error: Input file is not a DOCX file: {input_file}"

    staged_path: Path | None = None
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            prefix=".lo_accept_tmp_",
            suffix=".docx",
            dir=output_path.parent,
            delete=False,
        ) as tmp_file:
            staged_path = Path(tmp_file.name)
        shutil.copy2(input_path, staged_path)
        before_sha256 = hashlib.sha256(staged_path.read_bytes()).hexdigest()
        sentinel_mtime = max(0.0, staged_path.stat().st_mtime - 2.0)
        os.utime(staged_path, (sentinel_mtime, sentinel_mtime))
        before_mtime_ns = staged_path.stat().st_mtime_ns
    except Exception as e:
        if staged_path is not None:
            staged_path.unlink(missing_ok=True)
        return None, f"Error: Failed to stage input file for processing: {e}"

    try:
        with tempfile.TemporaryDirectory(prefix="lo_accept_changes_", ignore_cleanup_errors=True) as profile_dir:
            profile = Path(profile_dir).resolve()
            cmd = ["soffice", "--headless", f"-env:UserInstallation={profile.as_uri()}"]
            env = get_soffice_env()
            init = subprocess.run(
                [*cmd, "--terminate_after_init"],
                capture_output=True, text=True, timeout=10, check=False, env=env,
            )
            if init.returncode != 0:
                return None, f"Error: LibreOffice initialization failed: {init.stderr}"

            macro_dir = profile / "user/basic/Standard"
            macro_dir.mkdir(parents=True, exist_ok=True)
            (macro_dir / "Module1.xba").write_text(ACCEPT_CHANGES_MACRO, encoding="utf-8")
            result = subprocess.run(
                [
                    *cmd,
                    "--norestore",
                    "vnd.sun.star.script:Standard.Module1.AcceptAllTrackedChanges?language=Basic&location=application",
                    str(staged_path.resolve()),
                ],
                capture_output=True, text=True, timeout=30, check=False, env=env,
            )
            if result.returncode != 0:
                return None, f"Error: LibreOffice failed: {result.stderr}"
            if not staged_path.exists() or staged_path.stat().st_size == 0:
                return None, "Error: LibreOffice produced no valid output file"
            after_stat = staged_path.stat()
            after_sha256 = hashlib.sha256(staged_path.read_bytes()).hexdigest()
            if after_sha256 == before_sha256 and after_stat.st_mtime_ns == before_mtime_ns:
                return None, "Error: LibreOffice exited 0 without modifying the staged DOCX file"
            verify_err = _verify_clean_docx(staged_path)
            if verify_err is not None:
                return None, f"Error: LibreOffice output verification failed: {verify_err}"
            os.replace(staged_path, output_path)
            staged_path = None
    except subprocess.TimeoutExpired as e:
        return None, f"Error: LibreOffice timed out after {e.timeout} seconds"
    except FileNotFoundError as e:
        if not e.filename or e.filename == "soffice":
            return None, "Error: LibreOffice (soffice) not found"
        return None, f"Error: LibreOffice setup failed: {e}"
    except OSError as e:
        return None, f"Error: LibreOffice setup or execution failed: {e}"
    finally:
        if staged_path is not None:
            staged_path.unlink(missing_ok=True)

    return (
        None,
        f"Successfully accepted all tracked changes: {input_file} -> {output_file}",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Accept all tracked changes in a DOCX file"
    )
    parser.add_argument("input_file", help="Input DOCX file with tracked changes")
    parser.add_argument(
        "output_file", help="Output DOCX file (clean, no tracked changes)"
    )
    args = parser.parse_args()

    _, message = accept_changes(args.input_file, args.output_file)
    print(message)

    if "Error" in message:
        raise SystemExit(1)
