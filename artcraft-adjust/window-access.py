"""Edit the saved window-access preference for the apps selected in setup.sh."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

NAMES = {"figcraft": "FigCraft", "materialcraft": "MaterialCraft", "texturecraft": "TextureCraft"}


def settings_file(app):
    home = Path.home()
    if app == "figcraft":
        base = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
        folder = os.getenv("FIGCRAFT_CONFIG_DIR", str(base / "FigCraft"))
        if not folder:
            raise ValueError("FigCraft preferences are disabled by FIGCRAFT_CONFIG_DIR.")
        return Path(folder) / "state.json"

    if app.upper() + "_NO_PREFS" in os.environ:
        raise ValueError(f"{NAMES[app]} preferences are disabled by {app.upper()}_NO_PREFS.")
    base = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share")
    folder = os.getenv(app.upper() + "_DATA_DIR") or base / app
    return Path(folder) / "agents.json"


def prepare(app, enabled):
    path = settings_file(app)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError(f"Expected an absolute, non-symlink settings file at {path}.")
    running = subprocess.run(["pgrep", "-ixu", str(os.getuid()), app], stdout=subprocess.DEVNULL)
    if running.returncode == 0:
        raise ValueError(f"Close {NAMES[app]} before changing window access, then try again.")
    if running.returncode != 1:
        raise ValueError(f"Could not check whether {NAMES[app]} is running.")

    original = path.read_bytes() if path.exists() else None
    state = json.loads(original) if original is not None else {}
    if not isinstance(state, dict):
        raise ValueError(f"Unexpected settings format in {path}.")
    prefs = state.setdefault("prefs", {}) if app == "figcraft" else state
    if not isinstance(prefs, dict):
        raise ValueError(f"Invalid preferences in {path}.")
    control = prefs.get("agents", {}) if app == "figcraft" else prefs
    if not isinstance(control, dict):
        raise ValueError(f"Invalid agent settings in {path}.")
    if enabled and control.get("allowAgentControl", True) is not True:
        raise ValueError(f"Allow Agent Control is off in {NAMES[app]}. Review it in the app first.")
    if prefs.get("connectAgents", False) is enabled:
        return None

    prefs["connectAgents"] = enabled
    if app == "figcraft":
        # FigCraft uses this timestamp to reconcile decisions across windows.
        prefs["connectAgentsAt"] = time.time_ns() // 1_000_000
    updated = (json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    if app != "figcraft" and len(updated) > 65536:
        raise ValueError(f"{path} would exceed the app's 64 KiB limit.")
    return path, original, updated


def save(path, original, updated):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
    try:
        temp.write_bytes(updated)
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise ValueError(f"{path} changed during setup. Try again.")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def main(action, apps):
    if action not in ("add", "remove") or not apps or any(app not in NAMES for app in apps):
        raise ValueError("Choose window access through ./setup.sh.")
    enabled = action == "add"
    changes = {app: prepare(app, enabled) for app in apps}
    names = ", ".join(NAMES[app] for app in apps if changes[app])
    if not names:
        print("Window access is already set as requested.")
        return
    if enabled:
        print("This lets local AI agents view and edit open projects in " + names + ".")
        print("The permission stays on until you turn it off.")
        if input("Enable window access? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Window access unchanged.")
            return

    for app, change in changes.items():
        if change is None:
            continue
        if app == "figcraft":
            path = change[0]
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.with_suffix(".json.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                save(*change)
        else:
            save(*change)
        print(f"{NAMES[app]} window access preference {'enabled' if enabled else 'disabled'}.")
    print("Reopen the apps and restart your MCP clients.")
    print("If ArtCraft Launcher manages AI agents, its settings take precedence.")


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:])
    except EOFError:
        print("Window access unchanged.")
    except (OSError, ValueError) as error:
        sys.exit(f"Window access setup failed. {error}")
