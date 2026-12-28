"""Exercise the menu against real MCP clients with isolated user settings."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "setup.sh"
APPS = {"figcraft", "materialcraft", "texturecraft"}
LEGACY_WRAPPER = '#!/bin/sh\nexec "$HOME/AppImages/figcraft.appimage" cli "$@"\n'
APPIMAGE = """#!/bin/sh
set -eu
case "$1" in
  --appimage-extract)
    mkdir -p squashfs-root/usr/bin
    printf '%s\\n' '#!/bin/sh' 'exit 0' > "squashfs-root/$2"
    chmod +x "squashfs-root/$2" ;;
  *) exit 1 ;;
esac
"""


def make_image(home, app):
    image = home / "AppImages" / f"{app}.appimage"
    image.parent.mkdir(exist_ok=True)
    image.write_text(APPIMAGE)
    image.chmod(0o755)
    return image


class RepeatSetupTest(unittest.TestCase):
    def test_native_cli_upgrade_and_removal(self):
        with tempfile.TemporaryDirectory(prefix="artcraft test ") as folder:
            home = Path(folder)
            lib = home / ".local/lib/artcraft-adjust"
            cli = home / ".local/bin/figcraft-cli"
            cli.parent.mkdir(parents=True)
            cli.write_text(LEGACY_WRAPPER)
            cli.chmod(0o755)
            images = {app: make_image(home, app) for app in APPS}

            def menu(answers, expected=0):
                run = subprocess.run([SCRIPT], cwd=home, env=dict(HOME=home, PATH="/usr/bin:/bin"),
                                     input=answers, text=True, capture_output=True, timeout=10)
                self.assertEqual(run.returncode, expected, run.stdout + run.stderr)

            # A broken replacement must leave the working wrapper in place.
            images["figcraft"].write_text(APPIMAGE.replace("exit 0", "exit 23"))
            menu("1\n1\n", 23)
            self.assertEqual(cli.read_text(), LEGACY_WRAPPER)
            self.assertFalse(cli.is_symlink())
            self.assertEqual(list(lib.iterdir()), [])
            images["figcraft"].write_text(APPIMAGE)

            menu("a\n1\n")
            for app in images:
                binary = lib / f"{app}-cli"
                self.assertTrue(os.access(binary, os.X_OK))
                self.assertEqual((cli.parent / binary.name).readlink(), binary)
                self.assertFalse((lib / app).is_symlink())
                self.assertTrue(os.access(lib / app, os.X_OK))
            before = {p: p.lstat() for p in [*lib.iterdir(), *cli.parent.iterdir()]}
            menu("a\n1\n")
            for path, stat in before.items():
                self.assertEqual(path.lstat().st_ino, stat.st_ino)
                self.assertEqual(path.lstat().st_mtime_ns, stat.st_mtime_ns)

            images["figcraft"].write_text(APPIMAGE.replace("exit 0", "echo updated"))
            menu("1\n1\n")
            self.assertEqual(subprocess.check_output([cli, "--version"], text=True), "updated\n")
            for _ in range(2):
                menu("r\na\n1\ny\n")
                self.assertEqual(list(lib.iterdir()), [])
                self.assertEqual(list(cli.parent.iterdir()), [])
                self.assertTrue(all(image.exists() for image in images.values()))

            cli.write_text(LEGACY_WRAPPER)
            menu("r\n1\n1\ny\n")
            self.assertFalse(cli.exists())

            # Do not claim files that have no links from a managed installation.
            unrelated = lib / "figcraft-cli"
            unrelated.write_text("independent installation")
            menu("1\n1\n", 1)
            menu("r\n1\n1\ny\n")
            self.assertEqual(unrelated.read_text(), "independent installation")

    def test_agent_launchers(self):
        with tempfile.TemporaryDirectory(prefix="artcraft launch ") as folder:
            home = Path(folder)
            lib = home / ".local/lib/artcraft-adjust"
            lib.mkdir(parents=True)
            runner = home / "systemd-run"
            runner.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/args"\nexit "${STATUS:-0}"\n')
            runner.chmod(0o755)
            env = dict(PATH=f"{home}:/usr/bin:/bin", HOME=home)
            for app in APPS:
                # Upgrade the direct AppImage symlinks created by earlier installers.
                image = make_image(home, app)
                (lib / app).symlink_to(image)
            subprocess.run([SCRIPT], cwd=home, env=env, input="a\n1\n",
                           text=True, capture_output=True, check=True, timeout=10)
            for app in APPS:
                image = home / "AppImages" / f"{app}.appimage"
                self.assertEqual(image.read_text(), APPIMAGE)
                launcher = lib / app
                args = ["project $HOME with spaces", "--example"]
                result = subprocess.run([launcher, *args], env=env, cwd=home,
                                        text=True, capture_output=True, check=True, timeout=5)
                self.assertEqual(result.stdout, "")
                options = (home / "args").read_text().splitlines()
                self.assertEqual(options[-4:], ["--", str(image), *args])
                self.assertIn("--user", options)
                self.assertIn("--collect", options)
                self.assertIn("--setenv=APPIMAGE_EXTRACT_AND_RUN=1", options)
                self.assertIn(f"--setenv={app.upper()}_NO_DESKTOP_INTEGRATION=1", options)
                self.assertIn("--expand-environment=no", options)
                self.assertFalse({"--wait", "--pipe", "--scope"}.intersection(options))
                failed = subprocess.run([launcher], env=dict(env, STATUS="23"), cwd=home, timeout=5)
                self.assertEqual(failed.returncode, 23)

            custom = lib / "figcraft"
            custom.write_text("#!/bin/sh\nexit 0\n")
            refused = subprocess.run([SCRIPT], env=env, cwd=home, input="1\n1\n",
                                     text=True, capture_output=True, timeout=10)
            self.assertEqual(refused.returncode, 1)
            subprocess.run([SCRIPT], env=env, cwd=home, input="r\na\n1\ny\n",
                           text=True, capture_output=True, check=True, timeout=10)
            self.assertEqual(list(lib.iterdir()), [custom])

    def test_existing_entries_and_errors(self):
        # A stub makes any unexpected client invocation visible.
        with tempfile.TemporaryDirectory(prefix="artcraft test ") as folder:
            home = Path(folder)
            tools = home / ".local/bin"
            tools.mkdir(parents=True)
            make_image(home, "figcraft")
            env = dict(PATH=f"{tools}:/usr/bin:/bin", HOME=home)
            for name in ("codex", "claude", "figcraft-cli"):
                (tools / name).write_text("#!/bin/sh\nexit 23\n")
                (tools / name).chmod(0o755)
            codex = home / ".codex/config.toml"
            codex.parent.mkdir()
            claude = home / ".claude.json"
            cli = tools / "figcraft-cli"
            codex.write_text(f'[mcp_servers.figcraft]\ncommand = "{cli}"\nargs = ["mcp", "--custom"]\n')
            claude.write_text(json.dumps({"mcpServers": {"figcraft": {
                "command": str(cli), "args": ["mcp"], "env": {"CUSTOM": "1"}
            }}}))

            def check(answers, expected):
                before = [f.read_bytes() for f in (codex, claude, cli)]
                run = subprocess.run([SCRIPT], cwd=home, env=env, input=answers,
                                     text=True, capture_output=True, timeout=10)
                self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
                self.assertEqual([f.read_bytes() for f in (codex, claude, cli)], before)

            check("1\n2 3\n", 0)
            check("1\n1\n", 1)  # Independent CLI
            check("r\n1\n1\ny\n", 0)
            claude.write_text('{"mcpServers":{"figcraft":{"command":"/other"}}}')
            check("1\n3\n", 1)
            check("r\n1\n1 3\ny\n", 1)
            codex.write_text("invalid TOML")
            check("1\n2\n", 1)
            claude.write_text("{}")
            check("1\n3\n", 23)  # Propagate real errors when a registration is missing.

    @unittest.skipUnless(shutil.which("codex") and shutil.which("claude"),
                         "requires Codex and Claude Code")
    def test_setup_and_removal_twice(self):
        temp = tempfile.TemporaryDirectory(prefix="artcraft test ")
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        for folder in (".codex", ".claude", "tmp"):
            (home / folder).mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=home, TMPDIR=home / "tmp",
                   CODEX_HOME=home / ".codex", CLAUDE_CONFIG_DIR=home / ".claude",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1")
        for app in APPS:
            make_image(home, app)

        def menu(answers):
            run = subprocess.run([SCRIPT], input=answers, cwd=home, env=env,
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

        codex = home / ".codex/config.toml"
        claude = home / ".claude/.claude.json"

        def servers():
            return (tomllib.loads(codex.read_text()).get("mcp_servers", {}),
                    json.loads(claude.read_text()).get("mcpServers", {}))

        menu("a\na\n")
        # A single FigCraft selection must leave the other client intact.
        original = servers()
        for index, choice in enumerate(("2", "3")):
            menu(f"r\n1\n{choice}\ny\n")
            remaining = servers()
            self.assertNotIn("figcraft", remaining[index])
            self.assertEqual(remaining[1 - index], original[1 - index])
            menu(f"1\n{choice}\n")
            self.assertEqual(servers(), original)

        section = "[mcp_servers.figcraft]"
        codex.write_text(codex.read_text().replace(section, section + '\ndisabled_tools = ["example"]'))
        before = servers()
        self.assertEqual(before[0]["figcraft"]["disabled_tools"], ["example"])
        for entries in before:
            self.assertEqual(set(entries), APPS)
        project = home / "Documents/ArtCraft/Agents/FigCraft/design.figcraft"
        project.write_text("keep me")
        clis = [home / ".local/bin" / f"{app}-cli" for app in APPS]
        versions = [cli.stat().st_mtime_ns for cli in clis]
        configs = [(p.read_bytes(), p.stat().st_mtime_ns) for p in (codex, claude)]

        menu("a\na\n")
        self.assertEqual(servers(), before)
        self.assertEqual([(p.read_bytes(), p.stat().st_mtime_ns) for p in (codex, claude)], configs)
        self.assertEqual([cli.stat().st_mtime_ns for cli in clis], versions)
        menu("r\n2\n3\ny\n")
        self.assertNotIn("materialcraft", servers()[1])
        menu("a\na\n")
        self.assertEqual(servers(), before)
        for _ in range(2):
            menu("r\na\na\ny\n")
            self.assertEqual(servers(), ({}, {}))
            for cli in clis:
                self.assertFalse(os.path.lexists(cli))
            self.assertEqual(project.read_text(), "keep me")


if __name__ == "__main__":
    unittest.main()
