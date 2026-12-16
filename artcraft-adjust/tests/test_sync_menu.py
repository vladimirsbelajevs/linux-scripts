"""Exercise opt-in AppImage watchers without contacting a user manager."""

from pathlib import Path
import subprocess
import tempfile
import unittest

if __package__:
    from .test_repeat_setup import APPIMAGE, APPS, SCRIPT, make_image
else:
    from test_repeat_setup import APPIMAGE, APPS, SCRIPT, make_image


SYSTEMCTL = """#!/usr/bin/python3
from pathlib import Path
import sys

home = Path.home()
args = sys.argv[1:]
with (home / "calls").open("a") as log:
    print(*args, file=log)
assert "--user" in args
command, *units = [arg for arg in args if not arg.startswith("-")]
base = home / ".config/systemd/user"
wants = base / "default.target.wants"
for unit in units:
    link = wants / unit
    if command in ("is-enabled", "is-active"):
        sys.exit(0 if link.exists() else 1)
    if command in ("enable", "disable"):
        assert "--now" in args
        app = unit.removeprefix("artcraft-sync@").removesuffix(".path")
        if command == "enable" or link.is_symlink():
            assert (home / ".local/bin" / (app + "-cli")).is_file()
        if command == "enable":
            wants.mkdir(parents=True, exist_ok=True)
            if not link.is_symlink():
                link.symlink_to(base / "artcraft-sync@.path")
        else:
            link.unlink(missing_ok=True)
"""


class SyncMenuTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="artcraft sync ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.units = self.home / ".config/systemd/user"
        self.calls = self.home / "calls"
        self.calls.touch()
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        for app in APPS:
            make_image(self.home, app)
        for tool in ("codex", "claude", "systemctl"):
            path = self.bin / tool
            path.write_text(SYSTEMCTL if tool == "systemctl" else "#!/bin/sh\nexit 0\n")
            path.chmod(0o755)
        self.env = dict(HOME=self.home, PATH=f"{self.bin}:/usr/bin:/bin",
                        XDG_RUNTIME_DIR=self.home / "run",
                        DBUS_SESSION_BUS_ADDRESS=f"unix:path={self.home}/run/bus")
        self.lib = self.home / ".local/lib/artcraft-adjust"

    def menu(self, answers, expected=0):
        result = subprocess.run([SCRIPT], cwd=self.home, env=self.env, input=answers,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def assert_watching(self, *apps):
        paths = list((self.units / "default.target.wants").glob("artcraft-sync@*.path"))
        self.assertEqual({p.name for p in paths},
                         {f"artcraft-sync@{app}.path" for app in apps})
        for path in paths:
            self.assertTrue(path.is_file(), f"Broken template link: {path}")

    def test_explicit_opt_in_only_starts_path_units(self):
        self.menu("a\na\n")
        self.assert_watching()
        for image in (self.home / "AppImages").glob("*.appimage"):
            image.write_text('#!/bin/sh\ntouch "$HOME/unexpected-run"\nexit 17\n')
        for _ in range(2):
            self.menu("1 3\n5\n")
            self.assert_watching("figcraft", "texturecraft")
        for suffix in ("path", "service"):
            self.assertTrue((self.units / f"artcraft-sync@.{suffix}").is_file())
        path = (self.units / "artcraft-sync@.path").read_text()
        self.assertIn("PathChanged=%h/AppImages/%i.appimage", path)
        self.assertNotIn("PathExists", path)
        service = (self.units / "artcraft-sync@.service").read_text()
        self.assertNotIn("[Install]", service)
        self.assertIn("ExecStart=%h/.local/lib/artcraft-adjust/cli-sync.sh sync %i", service)
        self.assertFalse((self.home / "unexpected-run").exists())
        for call in self.calls.read_text().splitlines():
            if {"start", "restart", "enable"} & set(call.split()):
                self.assertNotIn(".service", call)

    def test_sync_requires_a_managed_cli(self):
        self.menu("1\n5\n", 1)
        cli = self.bin / "figcraft-cli"
        cli.write_text("#!/bin/sh\nexit 0\n")
        cli.chmod(0o755)
        self.menu("1\n5\n", 1)
        self.assert_watching()
        self.assertFalse(cli.is_symlink())

    def test_refuse_symlinked_image_and_unrelated_unit(self):
        image = self.home / "AppImages/figcraft.appimage"
        target = image.rename(image.with_suffix(".original"))
        image.symlink_to(target)
        self.menu("1\n1 5\n", 1)
        self.assertFalse((self.bin / "figcraft-cli").is_symlink())
        self.units.mkdir(parents=True)
        service = self.units / "artcraft-sync@.service"
        service.write_text("unrelated")
        self.menu("2\n1 5\n", 1)
        self.assertEqual(service.read_text(), "unrelated")
        self.assert_watching()

    def test_watch_and_cli_removal_are_per_app(self):
        self.menu("a\n5 1\n")
        self.assert_watching(*APPS)
        self.menu("r\n1\n5\nn\n")
        self.assert_watching(*APPS)
        for _ in range(2):
            self.menu("r\n1\n5\ny\n")
            self.assert_watching("materialcraft", "texturecraft")
            self.assertTrue((self.bin / "figcraft-cli").is_file())
        self.menu("r\n2\n1\ny\n")
        self.assert_watching("texturecraft")
        self.assertFalse((self.bin / "materialcraft-cli").is_symlink())
        self.menu("r\n3\n5 1\ny\n")
        self.assert_watching()
        self.assertFalse((self.lib / "cli-sync.sh").exists())
        self.assertFalse(list(self.units.glob("artcraft-sync@.*")))

    def test_event_refresh_preserves_working_cli(self):
        self.menu("a\n1 5\n")
        image = self.home / "AppImages/figcraft.appimage"
        cli = self.bin / "figcraft-cli"
        other = self.bin / "texturecraft-cli"
        original = other.read_bytes()

        def event(expected=0):
            result = subprocess.run([self.lib / "cli-sync.sh", "sync", "figcraft"],
                                    cwd=self.home, env=self.env, text=True,
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            self.assertEqual(other.read_bytes(), original)
            self.assertFalse(list(self.lib.glob(".install.*")))

        # Simulate another replacement while the first candidate is being extracted.
        delay = self.bin / "sleep"
        delay.write_text("#!/bin/sh\nexit 0\n")
        delay.chmod(0o755)
        candidate = image.with_suffix(".incoming")
        candidate.write_text(APPIMAGE.replace("exit 0", "echo updated"))
        candidate.chmod(0o755)
        image.write_text(APPIMAGE + 'mv "$HOME/AppImages/figcraft.incoming" "$0"\n')
        event()
        self.assertIn(b"echo updated", cli.read_bytes())
        saved = cli.stat().st_ino
        event()
        image.write_text(APPIMAGE.replace("exit 0", "exit 23"))
        event(23)
        image.unlink()
        event()
        self.assertEqual(cli.stat().st_ino, saved)

        # A stale event cannot install a missing CLI or replace a separate one.
        image.write_text('#!/bin/sh\ntouch "$HOME/unexpected-run"\n')
        image.chmod(0o755)
        cli.unlink()
        event()
        self.assertFalse(cli.is_symlink())
        cli.write_text("independent")
        event()
        self.assertEqual(cli.read_text(), "independent")
        self.assertFalse((self.home / "unexpected-run").exists())


if __name__ == "__main__":
    unittest.main()
