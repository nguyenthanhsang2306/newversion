"""Exercise each copy without writing to shared temp, running gcc or opening Office."""
import importlib.util
import io
import os
from pathlib import Path
import socket
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "skills"
SKILLS = ("docx", "pptx", "xlsx")


def load(name):
    path = ROOT / name / "scripts/office/soffice.py"
    spec = importlib.util.spec_from_file_location(name + "_soffice", path)
    module = importlib.util.module_from_spec(spec)
    # The skill trees are checksummed, including hidden and generated files.
    with patch.object(sys, "dont_write_bytecode", True):
        spec.loader.exec_module(module)
    return module


class ShimTests(unittest.TestCase):
    def test_process_isolation(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                self.check_isolation(name)

    def check_isolation(self, name):
        # Use real tempfile name generation with an in-memory filesystem boundary.
        root = ROOT.parent / "virtual-temp"
        shared = {root / ("lo_socket_shim." + ext): b"foreign" for ext in ("so", "c")}
        files = shared.copy()
        dirs = set()
        callbacks = []
        pid = [101]

        def mkdir(path, mode):
            self.assertEqual(mode, 0o700)
            path = Path(path)
            self.assertEqual(path.parent, root)
            self.assertTrue(path.name.startswith("lo_socket_shim_"))
            self.assertNotIn(path, dirs)
            dirs.add(path)

        def compile_shim(args, **kwargs):
            out, src = map(Path, args[4:6])
            self.assertEqual(args[:4], ["gcc", "-shared", "-fPIC", "-o"])
            self.assertIn(out.parent, dirs)
            self.assertEqual(src, out.with_suffix(".c"))
            self.assertEqual(files[src], module._SHIM_SOURCE)
            files[out] = b"compiled"

        def remove(directory, **kwargs):
            dirs.remove(directory)
            for path in list(files):
                if path.parent == directory:
                    del files[path]

        def probe(path):
            self.assertNotIn(path, shared, "probed predictable shared filename")
            return path in files

        with (patch.object(tempfile, "tempdir", str(root)),
              patch("os.getpid", side_effect=lambda: pid[0]),
              patch("os.mkdir", side_effect=mkdir),
              patch("shutil.rmtree", side_effect=remove),
              patch("atexit.register", side_effect=lambda *args: callbacks.append(args)),
              patch.object(Path, "exists", probe),
              patch.object(Path, "is_file", probe),
              patch.object(Path, "write_text", lambda p, s, **kw: files.update({p: s})),
              patch.object(Path, "unlink", lambda p: files.pop(p)),
              patch.object(Path, "open", side_effect=AssertionError("unexpected read")),
              patch("subprocess.run", side_effect=compile_shim) as gcc):
            module = load(name)
            module._needs_shim = lambda: True
            first = Path(module.get_soffice_env()["LD_PRELOAD"])
            self.assertEqual(module._ensure_shim(), first)
            self.assertEqual(gcc.call_count, 1)
            pid[0] = 202
            second = module._ensure_shim()
            self.assertNotEqual(first.parent, second.parent)
            self.assertEqual(gcc.call_count, 2)
            self.assertEqual(set(files), set(shared) | {first, second})
            cleanup, owner, directory = callbacks[0]
            cleanup(owner, directory)  # inherited callback in child
            self.assertIn(first, files)
            pid[0] = 101
            cleanup(owner, directory)
            self.assertEqual(dirs, {second.parent})
            self.assertEqual(files, {**shared, second: b"compiled"})
            pid[0] = 202
            cleanup, owner, directory = callbacks[1]
            cleanup(owner, directory)
            self.assertEqual(files, shared)
            pid[0] = 303
            gcc.side_effect = OSError("failed compiler")
            with self.assertRaises(OSError):
                module._ensure_shim()
            self.assertFalse(dirs)
            self.assertEqual(files, shared)

    def test_socket_probe_and_run(self):
        for name in SKILLS:
            with self.subTest(skill=name), patch.object(socket, "AF_UNIX", 1, create=True):
                m = load(name)
                with patch.object(socket, "socket") as sock:
                    self.assertFalse(m._needs_shim())
                    sock.return_value.close.assert_called_once()
                    with patch("subprocess.run") as run, patch("tempfile.mkdtemp") as new:
                        args = ["-env:UserInstallation=file:///profile", "--headless"]
                        self.assertIs(m.run_soffice(iter(args), timeout=7), run.return_value)
                        self.assertEqual(run.call_args.args[0], ["soffice"] + args)
                        self.assertEqual(run.call_args.kwargs["env"]["SAL_USE_VCLPLUGIN"], "svp")
                        self.assertEqual(run.call_args.kwargs["timeout"], 7)
                        new.assert_not_called()
                    sock.side_effect = OSError()
                    self.assertTrue(m._needs_shim())
                self.assertTrue(m._draws_the_document(["--convert-to", "PDF:writer_pdf_Export"]))
                self.assertTrue(m._draws_the_document(["-convert-to", "png"]))
                self.assertFalse(m._draws_the_document(["--convert-to", "docx"]))
                self.assertFalse(m._draws_the_document(["--convert-to"]))

    def test_relationships_and_archive(self):
        # Only controlled fixtures. This stand-in tests link logic when defusedxml
        # is unavailable and makes no assertions about its parser protections.
        try:
            import defusedxml
        except ImportError:
            defusedxml = types.SimpleNamespace(ElementTree=ET)
        for name in SKILLS:
            with self.subTest(skill=name), patch.dict(sys.modules, defusedxml=defusedxml):
                m = load(name)
                safe = (b'<Relationships><Relationship Target="local.xml"/>'
                        b'<Relationship TargetMode="External" Target="https://example.org"/>'
                        b'<Relationship TargetMode="External" Target="mailto:user@example.org"/>'
                        b'</Relationships>')
                unsafe = safe.replace(b"</Relationships>", b'<Relationship TargetMode="External" '
                                      b'Target="file:///private"/></Relationships>')
                self.assertIsNone(m._cut_outside_links(safe))
                self.assertEqual(m._cut_outside_links(b"<"), m._NO_RELS)
                self.assertEqual([e.get("Target") for e in ET.fromstring(m._cut_outside_links(unsafe))],
                                 ["local.xml", "https://example.org", "mailto:user@example.org", "about:blank"])
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, "w") as z:
                    z.writestr("_rels/.rels", unsafe)
                    z.writestr("content.xml", b"keep")
                output = io.BytesIO()
                source = "input." + name
                folder = Path("virtual")
                real_zip = zipfile.ZipFile

                def open_zip(path, mode="r"):
                    return real_zip(output if mode == "w" else io.BytesIO(archive.getvalue()), mode)

                self.assertEqual(m._without_outside_links("--headless", folder), "--headless")
                with (patch("os.path.isfile", return_value=True),
                      patch("zipfile.is_zipfile", return_value=True),
                      patch("builtins.open", return_value=io.BytesIO(archive.getvalue())),
                      patch.object(Path, "mkdir"), patch("zipfile.ZipFile", open_zip)):
                    self.assertEqual(m._without_outside_links(source, folder), str(folder / source))
                with real_zip(output) as z:
                    self.assertIn(b"about:blank", z.read("_rels/.rels"))
                    self.assertEqual(z.read("content.xml"), b"keep")
                with real_zip(archive) as z:
                    self.assertEqual(z.read("_rels/.rels"), unsafe)


if __name__ == "__main__":
    unittest.main()
