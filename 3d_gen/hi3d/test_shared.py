"""Offline storage and removal checks with fake homes and tiny checkpoint fixtures."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import storage

PROJECTS = Path(__file__).resolve().parents[1]


class SharedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hi3d tests ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.data = self.home / "custom data"
        self.ref = self.data / "hi3d-refine"
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.env = dict(os.environ, HOME=str(self.home), XDG_DATA_HOME=str(self.data))
        for name in ("trellis2", "pixal3d"):
            app = self.data / (name + "-geometry")
            app.mkdir(parents=True)
            (app / ".uses-hi3d").touch()
            (app / (".managed-" + name)).write_text(name + "-geometry-v1\n")
            (app / "run").touch()
            launcher = "trellis2-geometry" if name == "trellis2" else name
            (self.bin / launcher).symlink_to(app / "run")
        self.ref.mkdir()
        (self.ref / ".managed-hi3d").write_text("hi3d-refine-v1\n")
        (self.ref / "run").touch()
        (self.bin / "hi3d-refine").symlink_to(self.ref / "run")

    def remove(self, name, *flags):
        return subprocess.run([PROJECTS / "uninstall.sh", name, *flags],
                              env=self.env, check=True, text=True, capture_output=True).stdout

    def check_order(self, first, last):
        self.assertIn("Keeping shared", self.remove(first, "--dry-run"))
        self.remove(first, "--yes")
        self.remove(first, "--yes")
        self.assertTrue((self.bin / "hi3d-refine").is_file())
        self.assertIn("Last generator", self.remove(last, "--dry-run"))
        self.assertTrue(self.ref.exists())
        self.remove(last, "--yes")
        self.assertFalse(self.ref.exists())
        self.assertFalse((self.bin / "hi3d-refine").is_symlink())

    def test_trellis_removed_first(self):
        self.check_order("trellis2", "pixal3d")

    def test_pixal_removed_first(self):
        self.check_order("pixal3d", "trellis2")

    def test_foreign_shared_folder(self):
        (self.ref / ".managed-hi3d").unlink()
        self.remove("trellis2", "--yes")
        self.remove("pixal3d", "--yes")
        self.assertTrue((self.ref / "run").exists())

    def test_manifests_are_disjoint(self):
        pix = json.loads((PROJECTS / "pixal3d/models.json").read_text())
        self.assertEqual(len(storage.FILES), 12)
        self.assertEqual(sum(f["bytes"] for f in storage.FILES), 10656059963)
        mv = json.loads((PROJECTS / "pixal3d/mv_models.json").read_text())
        self.assertEqual(sum(f["bytes"] for f in mv), 16453359212)
        self.assertEqual(sum(f["name"].endswith("_mv.safetensors") for f in mv), 3)
        self.assertEqual(len({f["digest"] for f in pix + mv + storage.FILES}), 28)
        self.assertTrue(all(f["directory"].startswith("Hi3D/") for f in storage.FILES))

    def test_duplicate_manifest_is_rejected(self):
        manifest = PROJECTS / "pixal3d/mv_models.json"
        result = subprocess.run([sys.executable, "-B", storage.__file__, "--manifest", manifest,
                                 "--manifest", manifest], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Duplicate checkpoint", result.stderr)

    def test_shared_download_only_once(self):
        lib = self.home / "LLM_Models"
        lib.mkdir()
        sample = b"tiny test checkpoint"
        def fake_records(path):
            return [dict(f, bytes=len(sample), digest=hashlib.sha256(sample).hexdigest())
                    for f in json.loads((PROJECTS / path).read_text())]
        records = fake_records("hi3d/models.json")
        pix = fake_records("pixal3d/models.json")
        mv = fake_records("pixal3d/mv_models.json")
        def fetch(argv, check):
            self.assertTrue(check)
            Path(argv[argv.index("-o") + 1]).write_bytes(sample)
        with patch.object(storage, "SSD", self.home), patch.object(storage, "BASE", lib / "3D_Generation"), \
                patch.object(Path, "is_mount", return_value=True), patch.object(storage, "FILES", records), \
                patch.object(storage.subprocess, "run", side_effect=fetch) as curl:
            storage.setup(True)
            self.assertEqual(curl.call_count, len(records))
            curl.reset_mock()
            storage.setup(True)
            storage.require()
            curl.assert_not_called()
            with patch.object(storage, "FILES", pix + records):
                storage.setup(True)
                self.assertEqual(curl.call_count, len(pix))
                curl.reset_mock()
            with patch.object(storage, "FILES", pix + mv + records):
                storage.setup(True)
                self.assertEqual(curl.call_count, len(mv))
                curl.reset_mock()
                storage.setup(True)
                storage.require()
                curl.assert_not_called()
            file = storage.plan()[0][1]
            file.write_bytes(b"x" * len(sample))
            with self.assertRaisesRegex(SystemExit, "Digest mismatch"):
                storage.setup(True)
            curl.assert_not_called()
        self.remove("pixal3d", "--yes")
        self.remove("trellis2", "--yes")
        self.assertTrue(file.exists())


if __name__ == "__main__":
    unittest.main()
