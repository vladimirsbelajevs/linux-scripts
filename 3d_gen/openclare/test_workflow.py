"""Offline launcher and ownership tests using a temporary HOME and a stand-in Cargo."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

PROJECT = Path(__file__).resolve().parents[1]


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="openclare test ")
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.data = home / "xdg"
        self.runtime = self.data / "openclare-cli"
        self.link = home / ".local/bin/openclare"
        tools = home / "tools"
        tools.mkdir()
        self.env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(self.data),
                        PATH=f"{tools}:{self.link.parent}:{os.environ['PATH']}")
        for tool in ("clang", "cmake", "cc", "c++", "make"):
            (tools / tool).symlink_to("/usr/bin/true")
        (tools / "rustc").write_text("#!/bin/sh\necho rustc 1.88.0\n")
        (tools / "cargo").write_text("""#!/bin/bash
set -eu
if [[ $1 == --version ]]; then echo cargo 1.88.0; exit; fi
[[ $1 == install && $2 == --locked ]]
while [[ $1 != --root ]]; do shift; done
mkdir -p "$2/bin"
echo built >> "$HOME/builds"
[[ -z ${FAIL_BUILD:-} ]] || exit 1
printf '%s\\n' '#!/bin/sh' 'echo animation organic hard-surface' > "$2/bin/openclare"
chmod +x "$2/bin/openclare"
""")
        for tool in ("cargo", "rustc"):
            (tools / tool).chmod(0o700)

    def cli(self, action, *options, status=0):
        result = subprocess.run([PROJECT / f"{action}.sh", "openclare", *options],
                                env=self.env, input="n\n", capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)

    def test_lifecycle(self):
        self.cli("setup", "--check")
        self.assertFalse(self.data.exists())
        self.cli("setup")
        self.assertEqual(self.link.resolve(), self.runtime / "openclare")
        self.cli("setup", "--check")
        self.cli("setup")
        self.link.unlink()
        self.cli("setup", "--check", status=1)
        self.cli("setup")
        self.assertEqual((self.data.parent / "builds").read_text(), "built\n")
        self.cli("uninstall", "--dry-run", "--yes")
        self.cli("uninstall")
        self.assertTrue(self.link.is_file())
        other = self.data / "hi3d-refine"
        other.mkdir()
        self.cli("uninstall", "--yes")
        self.assertFalse(self.link.is_symlink())
        self.assertFalse(self.runtime.exists())
        self.assertTrue(other.is_dir())
        self.cli("uninstall", "--yes")

    def test_conflicts(self):
        self.link.parent.mkdir(parents=True)
        self.link.write_text("external")
        self.cli("setup", status=1)
        self.cli("uninstall", "--yes")
        self.assertEqual(self.link.read_text(), "external")
        self.link.unlink()
        self.runtime.mkdir(parents=True, exist_ok=True)
        self.cli("setup", status=1)
        self.cli("uninstall", "--yes", status=1)
        self.assertTrue(self.runtime.is_dir())

    def test_failed_upgrade(self):
        self.cli("setup")
        (self.runtime / "version").write_text("older")
        self.env["FAIL_BUILD"] = "1"
        self.cli("setup", status=1)
        self.assertEqual((self.runtime / "version").read_text(), "older")
        self.assertTrue(self.link.is_file())
        self.assertFalse(list(self.data.glob(".openclare-build.*")))

    def test_unknown_options(self):
        self.cli("setup", "--no-weights", status=2)
        self.cli("uninstall", "--keep-models", status=2)
        self.assertFalse(self.data.exists())


if __name__ == "__main__":
    unittest.main()
