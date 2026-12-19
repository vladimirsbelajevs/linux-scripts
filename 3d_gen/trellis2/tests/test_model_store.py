"""Exercise all Hub lookups using tiny stand-ins and a temporary model library."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import model_store as store


class Storage(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.ssd = Path(temp)
        self.library = self.ssd / "LLM_Models"
        self.library.mkdir()
        self.cache = self.library / "3D_Generation" / "TRELLIS.2"
        self.enterContext(patch.object(store, "SSD", self.ssd))
        self.mount = self.enterContext(patch.object(Path, "is_mount", return_value=True))

    def test_preflight_has_no_side_effects(self):
        self.assertEqual(store.model_directory(check=True), self.cache)
        self.assertFalse(self.cache.parent.exists())

    def test_unmounted_ssd_never_creates_directory(self):
        self.mount.return_value = False
        for kwargs in ({"download": True}, {"check": True}, {}):
            with self.assertRaisesRegex(SystemExit, "Mount"):
                store.model_directory(**kwargs)
        self.assertFalse(self.cache.parent.exists())

    def test_refuse_redirect_to_another_drive(self):
        self.cache.parent.symlink_to(self.ssd)
        with self.assertRaisesRegex(SystemExit, "real directory"):
            store.model_directory(download=True)

    def test_download_then_offline_reuse(self):
        models = {k: "ckpts/" + k for k in store.NAMES}
        models[store.NAMES[0]] = store.OLD + "/" + models[store.NAMES[0]]
        pipeline = json.dumps({"args": {"models": models}}).encode()
        downloads = []

        def fetch(repo_id, filename, revision, cache_dir, token,
                  local_files_only=False, force_download=False):
            self.assertEqual(Path(cache_dir), self.cache)
            self.assertIs(token, False)
            self.assertEqual(revision, store.REVISIONS[repo_id])
            result = Path(cache_dir) / repo_id / filename
            if local_files_only:
                if not result.is_file():
                    raise FileNotFoundError
            else:
                downloads.append(filename)
                result.parent.mkdir(parents=True, exist_ok=True)
                result.write_bytes(pipeline if filename == "pipeline.json" else b"mock")
            return str(result)

        hub = SimpleNamespace(hf_hub_download=fetch)
        with patch.dict(sys.modules, {"huggingface_hub": hub}), \
             patch.object(store, "DINO_SHA256", hashlib.sha256(b"mock").hexdigest()), \
             contextlib.redirect_stdout(io.StringIO()):
            installed = store.files(download=True)
            self.assertEqual(len(downloads), 12)
            self.assertEqual(sum(f.endswith(".safetensors") for f in downloads), 6)
            downloads.clear()
            self.assertEqual(installed, store.files())
            self.assertEqual(installed, store.files(download=True))
            self.assertFalse(downloads)
