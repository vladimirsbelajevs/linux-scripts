"""Manage ArtCraft stdio registrations without replacing existing client settings."""

import json
import os
from pathlib import Path
import sys
import tomllib

NAMES = {"figcraft": "FigCraft", "materialcraft": "MaterialCraft", "texturecraft": "TextureCraft"}


def registration(client, app):
    # Read only the scope we manage. Claude's list/get also check project servers
    # and can start the registered processes just to check their health.
    if client == "codex":
        path = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
        key, load = "mcp_servers", tomllib.load
    else:
        path = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home()) / ".claude.json"
        key, load = "mcpServers", json.load

    try:
        with path.open("rb") as file:
            config = load(file)
    except FileNotFoundError:
        return None
    except ValueError:
        sys.exit(f"Could not parse {path}. Check the file before retrying setup.")

    servers = config.get(key, {}) if isinstance(config, dict) else None
    if not isinstance(servers, dict) or (app in servers and not isinstance(servers[app], dict)):
        sys.exit(f"Invalid MCP configuration in {path}.")
    return servers.get(app)


def main(action, app, client):
    if action not in ("add", "remove") or app not in NAMES or client not in ("codex", "claude"):
        sys.exit("Choose an app and MCP client through ./setup.sh.")

    cli = Path.home() / ".local/bin" / f"{app}-cli"
    current = registration(client, app)
    if current is not None and (
        current.get("type", "stdio") != "stdio" or current.get("command") != str(cli)
    ):
        sys.exit(f"{client} already uses the name {app} for another command. Leaving it unchanged.")

    command = [client, "mcp", action]
    if client == "claude":
        command.extend(["--scope", "user"])
    if action == "remove":
        if current is None:
            print(f"{client} has no {app} registration. Skipping.")
            return
        os.execvp(client, [*command, app])

    if not cli.is_file() or not os.access(cli, os.X_OK):
        sys.exit(f"Install {app}-cli first.")
    root = Path.home() / "Documents/ArtCraft/Agents" / NAMES[app]
    prefix = "--automation-" if app == "figcraft" else "--"
    args = ["mcp", prefix + "read-root", str(root), prefix + "write-root", str(root)]
    if current is not None and current.get("args") != args:
        print(f"{client} has custom arguments for {app}. Keeping them unchanged.")
        return

    root.mkdir(parents=True, exist_ok=True)
    if current is not None:
        print(f"{app} is already registered in {client}. Keeping existing settings.")
        return

    if client == "claude":
        command.extend(["--transport", "stdio"])
    command.append(app)
    if app == "figcraft":
        command.extend(["--env", "APPIMAGE_EXTRACT_AND_RUN=1"])
    os.execvp(client, [*command, "--", str(cli), *args])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("Choose an app and MCP client through ./setup.sh.")
    try:
        main(*sys.argv[1:])
    except OSError as error:
        sys.exit(f"MCP setup failed. {error}")
