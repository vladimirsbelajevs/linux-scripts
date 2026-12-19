"""Offline regression tests. Run using the project's Python environment."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image
import trimesh

import geometry
import storage
import views


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.image = self.root / "sample.png"
        image = Image.new("RGBA", (16, 16))
        image.paste("red", (4, 4, 12, 12))
        image.save(self.image)
        self.output = self.root / "object.obj"
        self.coarse = self.root / "object.coarse.glb"

    def run_job(self, *args):
        def generate(command):
            self.assertIn("pixal3d", command)
            self.assertIn("--no-texture", command)
            trimesh.creation.box().export(command[command.index("--output") + 1])

        with patch("sys.argv", ["pixal3d", str(self.image), str(self.output), *args]), \
                patch.object(storage, "require"), patch.object(geometry, "engine", side_effect=generate):
            geometry.main()

    def test_failed_refine_and_retry(self):
        with patch.object(geometry, "refine", side_effect=RuntimeError("out of memory")):
            with self.assertRaises(RuntimeError):
                self.run_job()
        self.assertTrue(self.coarse.exists())
        self.assertFalse(self.output.exists())
        def reprocess(command):
            self.assertEqual(command[0], geometry.ROOT.parent / "hi3d-refine/run")
            self.assertEqual(command[2], self.coarse)
            self.assertEqual(command[command.index("--refine") + 1], "512")
            trimesh.load_mesh(command[2]).export(command[3])
            return geometry.subprocess.CompletedProcess(command, 0)
        with patch.object(geometry.subprocess, "run", side_effect=reprocess):
            self.run_job("--mesh", str(self.coarse), "--refine", "512")
        self.assertEqual(len(trimesh.load_mesh(self.output).faces), 12)
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            self.run_job("--no-refine")

    def test_coarse_only(self):
        self.run_job("--no-refine")
        self.assertTrue(self.output.exists())
        self.assertFalse(self.coarse.exists())

    def view_set(self):
        files = [self.image]
        for i in range(3):
            file = self.root / f"{i}.png"
            file.write_bytes(self.image.read_bytes())
            files.append(file)
        meta = views.orbit_views(files)
        for frame in meta["frames"]:
            frame["file_path"] = Path(frame["file_path"]).name
        (self.root / "transforms.json").write_text(json.dumps(meta))
        return list(map(str, files)), meta

    def test_multiview(self):
        files, _ = self.view_set()
        for args, count, size in [
                (["--views-dir", str(self.root), "--num-views", "2"], "2", "1024"),
                (["--orbit", *files, "--resolution", "512", "--no-refine"], "4", "512")]:
            def worker(command):
                if command[0] == geometry.ROOT.parent / "hi3d-refine/run":
                    self.assertEqual(command[1:4], [self.image, self.coarse, self.output])
                    trimesh.load_mesh(command[2]).export(command[3])
                else:
                    self.assertEqual(command[2], geometry.ROOT / "mv/mv_backend.py")
                    self.assertEqual(command[command.index("--count")+1], count)
                    self.assertEqual(command[command.index("--resolution")+1], size)
                    self.assertEqual(len(list(command[4].glob("view*.png"))), int(count))
                    trimesh.creation.box().export(command[5])
                return geometry.subprocess.CompletedProcess(command, 0)
            with patch("sys.argv", ["pixal3d", *args, str(self.output)]), \
                    patch.object(storage, "require") as require, \
                    patch.object(geometry.subprocess, "run", side_effect=worker) as run:
                geometry.main()
                records = require.call_args.args[0]
                self.assertEqual({r["name"] for r in records if r["name"].endswith(".gguf")},
                                 {"dinov3.gguf", "ss_dec.gguf", "shape_dec.gguf", "pixal3d_naf.gguf"})
                self.assertEqual(len(records), 13)
                self.assertEqual(run.call_count, 1 if "--no-refine" in args else 2)
            self.assertTrue(self.output.is_file())
            self.assertEqual(self.coarse.exists(), "--no-refine" not in args)
            self.output.unlink()
            self.coarse.unlink(missing_ok=True)

    def test_check_views(self):
        files, meta = self.view_set()
        with patch.object(geometry.subprocess, "run") as run, patch.object(storage, "require") as require:
            for args in (["--views-dir", str(self.root)], ["--orbit", *files]):
                with patch("sys.argv", ["pixal3d", "--check-views", *args]):
                    geometry.main()
            meta["frames"][1]["transform_matrix"] = meta["frames"][0]["transform_matrix"]
            (self.root / "transforms.json").write_text(json.dumps(meta))
            for args in (["--views-dir", str(self.root)], ["--orbit", *([files[0]]*4)],
                         ["--views-dir", str(self.root), "--num-views", "1"]):
                with patch("sys.argv", ["pixal3d", "--check-views", *args]), \
                        patch("sys.stderr"), self.assertRaises(SystemExit) as result:
                    geometry.main()
                self.assertEqual(result.exception.code, 2)
            run.assert_not_called()
            require.assert_not_called()

    def test_manifest(self):
        self.assertEqual(sum(r["bytes"] for r in storage.FILES), 9936965952)
        self.assertEqual(len(set((r["directory"], r["name"]) for r in storage.FILES)), 7)
        self.assertFalse(any("tex_" in r["name"] for r in storage.FILES))

    def test_missing_ssd(self):
        with patch.object(storage, "SSD", self.root), self.assertRaises(SystemExit):
            storage.setup(True)

    def test_ssd_symlink(self):
        library = self.root / "LLM_Models"
        library.mkdir()
        (library / "3D_Generation").symlink_to(self.root)
        with patch.object(storage, "SSD", self.root), patch.object(storage, "BASE", library / "3D_Generation"), \
                patch.object(Path, "is_mount", return_value=True), self.assertRaises(SystemExit):
            storage.plan()


if __name__ == "__main__":
    unittest.main()
