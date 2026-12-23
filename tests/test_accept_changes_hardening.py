"""Exercise real profile files with mocked subprocesses.

The host lacks soffice. These tests cannot verify LibreOffice macro execution
or the resulting document's tracked changes.
"""
import io
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch


def _build_docx(doc_xml: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            "</Types>",
        )
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


SOURCE_DOCX_BYTES = _build_docx(
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:body><w:p><w:ins w:id="1" w:author="T"><w:r><w:t>tracked</w:t></w:r></w:ins></w:p></w:body>'
    "</w:document>"
)
CLEAN_DOCX_BYTES = _build_docx(
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    "<w:body><w:p><w:r><w:t>accepted_docx_bytes</w:t></w:r></w:p></w:body>"
    "</w:document>"
)

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/docx/scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
    import accept_changes as subject


class ProfileTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "private profiles #1"
        self.root.mkdir()
        self.source = self.root / "tracked.docx"
        self.source.write_bytes(SOURCE_DOCX_BYTES)
        self.output = self.root / "clean.docx"
        self.foreign = self.root / "lo_accept_changes_foreign"
        self.foreign.mkdir()
        self.marker = self.foreign / "Module1.xba"
        self.marker.write_bytes(b"unrelated")
        self.profiles = []
        self.enterContext(patch.object(tempfile, "tempdir", str(self.root)))
        self.enterContext(patch.object(subject, "get_soffice_env", return_value={"TEST": "1"}))

    def invoke(self, failure=None, stage="macro"):
        def fake_soffice(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["soffice", "--headless"])
            self.assertEqual(kwargs["env"], {"TEST": "1"})
            self.assertTrue(kwargs["capture_output"])
            initializing = "--terminate_after_init" in cmd
            self.assertEqual(kwargs["timeout"], 10 if initializing else 30)
            profile, = set(self.root.glob("lo_accept_changes_*")) - {self.foreign}
            self.assertIn(f"-env:UserInstallation={profile.as_uri()}", cmd)
            self.assertTrue(profile.is_dir())
            macro = profile / "user/basic/Standard/Module1.xba"
            if initializing:
                self.assertFalse(macro.exists())
                self.profiles.append(profile)
            else:
                self.assertEqual(profile, self.profiles[-1])
                self.assertEqual(macro.read_text(encoding="utf-8"), subject.ACCEPT_CHANGES_MACRO)
                self.assertIn("Standard.Module1.AcceptAllTrackedChanges", cmd[-2])
                staged = Path(cmd[-1]).resolve()
                self.assertEqual(staged.parent, self.output.parent.resolve())
                self.assertNotEqual(staged, self.output.resolve())
                self.assertTrue(staged.name.startswith(".lo_accept_tmp_"))
            if stage == ("init" if initializing else "macro"):
                if failure == "timeout":
                    raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])
                if failure == "missing":
                    raise FileNotFoundError("soffice")
                if failure == "exit":
                    return subprocess.CompletedProcess(cmd, 1, "", "mock failure")
            if not initializing and failure is None:
                Path(cmd[-1]).write_bytes(CLEAN_DOCX_BYTES)
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with patch.object(subject.subprocess, "run", side_effect=fake_soffice) as run:
            value, message = subject.accept_changes(str(self.source), str(self.output))
        self.assertIsNone(value)
        self.assertEqual(run.call_count, 1 if stage == "init" or failure == "write" else 2)
        self.assertFalse(self.profiles[-1].exists())
        self.assertEqual(list(self.output.parent.glob(".lo_accept_tmp_*.docx")), [])
        self.assertEqual(self.marker.read_bytes(), b"unrelated")
        return message

    def test_separate_profiles_and_cleanup(self):
        for _ in range(2):
            self.assertTrue(self.invoke().startswith("Successfully accepted"))
        self.assertEqual(len(set(self.profiles)), 2)
        self.assertEqual(self.output.read_bytes(), CLEAN_DOCX_BYTES)

    def test_existing_output_preserved_on_every_failure(self):
        sentinel = b"existing_output_preserved"
        for failure, stage in (
            ("exit", "init"),
            ("exit", "macro"),
            ("timeout", "init"),
            ("timeout", "macro"),
            ("missing", "init"),
            ("missing", "macro"),
        ):
            with self.subTest(failure=failure, stage=stage):
                self.output.write_bytes(sentinel)
                message = self.invoke(failure, stage)
                self.assertTrue(message.startswith("Error:"), message)
                self.assertEqual(self.output.read_bytes(), sentinel)
        with self.subTest(failure="write", stage="macro"):
            self.output.write_bytes(sentinel)
            with patch.object(Path, "write_text", side_effect=PermissionError("macro denied")):
                message = self.invoke("write")
            self.assertRegex(message, r"^Error: .*macro denied")
            self.assertEqual(self.output.read_bytes(), sentinel)

    def test_no_shared_profile(self):
        self.assertNotIn("/tmp/libreoffice_docx_profile", Path(subject.__file__).read_text(encoding="utf-8"))
        self.assertFalse(hasattr(subject, "MACRO_DIR"))
        self.assertFalse(hasattr(subject, "LIBREOFFICE_PROFILE"))

    def test_nonzero_exit_cleanup(self):
        for stage in ("init", "macro"):
            with self.subTest(stage=stage):
                self.assertRegex(self.invoke("exit", stage), r"^Error: .*mock failure")

    def test_timeout_is_never_success(self):
        for stage in ("init", "macro"):
            with self.subTest(stage=stage):
                message = self.invoke("timeout", stage)
                self.assertTrue(message.startswith("Error: LibreOffice timed out"), message)
                self.assertNotIn("Successfully", message)

    def test_missing_soffice_cleanup(self):
        for stage in ("init", "macro"):
            with self.subTest(stage=stage):
                self.assertRegex(self.invoke("missing", stage), r"^Error: .*soffice.*not found")

    def test_macro_write_failure_cleanup(self):
        with patch.object(Path, "write_text", side_effect=PermissionError("macro denied")):
            self.assertRegex(self.invoke("write"), r"^Error: .*macro denied")


if __name__ == "__main__":
    unittest.main()
