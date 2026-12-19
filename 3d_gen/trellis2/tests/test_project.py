"""Run from the project directory with python3 -m unittest discover -s tests."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, call

import launcher

PROJECT = Path(__file__).resolve().parents[1]


class Selection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ready = self.root / "native/ready"
        self.ready.parent.mkdir()
        self.enterContext(patch.object(launcher, "ROOT", self.root))
        self.worker = self.enterContext(patch.object(launcher, "run_worker", return_value=0))

    def test_auto_requires_verified_backend(self):
        launcher.launch("auto", ["--demo"])
        self.ready.touch()
        launcher.launch("auto", ["--demo"])
        launcher.launch("pytorch", ["--demo"])
        launcher.launch("auto", ["--download"])
        self.assertEqual(self.worker.call_args_list, [
            call("pytorch", ["--demo"]), call("flexgemm", ["--demo"]),
            call("pytorch", ["--demo"]), call("pytorch", ["--download"])])

    def test_retry_native_once_with_original_arguments(self):
        self.ready.touch()
        args = ["input.png", "out.ply", "--seed", "9"]
        self.worker.side_effect = [70, 0]
        self.assertEqual(launcher.launch("auto", args), 0)
        self.assertEqual(self.worker.call_args_list, [call("flexgemm", args), call("pytorch", args)])

    def test_no_retry_for_forced_backend_or_cli_error(self):
        self.ready.touch()
        self.worker.side_effect = [70, 2]
        self.assertEqual(launcher.launch("flexgemm", ["--demo"]), 70)
        self.assertEqual(launcher.launch("auto", ["--invalid"]), 2)
        self.assertEqual(self.worker.call_count, 2)


class Removal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="trellis test ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.data = self.home / "custom data"
        self.root = self.data / "trellis2-geometry"
        self.link = self.home / ".local/bin/trellis2-geometry"
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.root / "run")
        for d in ("app", "native/site", "models", ".venv", "trellis2", "uv-cache", "assets/example_image"):
            (self.root / d).mkdir(parents=True)
        for f in (".managed-trellis2", "run", "models/test", "geometry.py", "app/launcher.py", "native/ready"):
            (self.root / f).touch()

    def remove(self, *args, answer="", expected=0):
        result = subprocess.run(["bash", str(PROJECT / "uninstall-trellis2.sh"), *args],
            text=True, input=answer, capture_output=True,
            env=dict(os.environ, HOME=str(self.home), XDG_DATA_HOME=str(self.data)))
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_preview_cancel_keep_then_remove(self):
        self.remove("--dry-run", "--yes")
        self.remove(answer="n\n")
        self.assertTrue(self.link.is_symlink())
        self.assertTrue((self.root / "native/ready").is_file())
        self.remove("--keep-models", "--yes")
        self.assertFalse(self.link.is_symlink())
        self.assertEqual({x.name for x in self.root.iterdir()}, {"models", ".managed-trellis2"})
        self.assertTrue((self.root / "models/test").is_file())
        self.remove(answer="y\n")
        self.assertFalse(self.root.exists())
        self.remove("--yes")

    def test_other_files_and_links_survive(self):
        self.link.unlink()
        self.link.symlink_to(self.home / "different")
        (self.root / "my mesh.obj").touch()
        (self.root / "native/outside").symlink_to(self.home)
        self.remove("--yes")
        self.assertTrue(self.link.is_symlink())
        self.assertTrue((self.root / "my mesh.obj").exists())

    def test_reject_foreign_and_linked_installation(self):
        marker = self.root / ".managed-trellis2"
        marker.unlink()
        self.remove("--yes", expected=1)
        marker.touch()
        original = self.root.rename(self.data / "outside")
        self.root.symlink_to(original)
        self.remove("--yes", expected=1)
        self.assertTrue((original / "models/test").is_file())
        self.assertTrue(self.link.is_symlink())
