# Figcraft AppImage setup

These scripts set up the Figcraft CLI, configure Gear Lever to launch Figcraft with control port 7979, and register the Figcraft MCP server in Codex or Claude Code.

## Setup

Place the Figcraft AppImage at `~/AppImages/figcraft.appimage` and integrate it with Gear Lever. Then run these commands from this folder.

```sh
./add-figcraft-cli.sh
./set-figcraft-gearlever-control.sh
```

Launch or restart Figcraft from Gear Lever so it starts with `--control 7979`. Register the MCP server with whichever client you use. The corresponding client executable must be on your `PATH`.

```sh
./add-figcraft-mcp-codex.sh
./add-figcraft-mcp-claude.sh
```

To run `figcraft-cli` directly from any folder, add `~/.local/bin` to your `PATH`. The MCP registrations use the wrapper’s absolute path.

## Scripts

| Script | What it does |
| --- | --- |
| [add-figcraft-cli.sh](add-figcraft-cli.sh) | Installs an executable wrapper at `~/.local/bin/figcraft-cli` that forwards arguments to the AppImage’s `cli` subcommand. |
| [remove-figcraft-cli.sh](remove-figcraft-cli.sh) | Removes the wrapper from `~/.local/bin`. Remove any MCP registrations you no longer need before removing the wrapper. |
| [set-figcraft-gearlever-control.sh](set-figcraft-gearlever-control.sh) | Sets `--control 7979` in the main launch command in Gear Lever’s `figcraft.desktop` entry. It looks under `$XDG_DATA_HOME/applications` or `~/.local/share/applications` and preserves the other launch arguments. |
| [add-figcraft-mcp-codex.sh](add-figcraft-mcp-codex.sh) | Registers the global `figcraft` MCP server in Codex using `figcraft-cli mcp --attach 7979`. |
| [remove-figcraft-mcp-codex.sh](remove-figcraft-mcp-codex.sh) | Removes the global `figcraft` registration from Codex. |
| [add-figcraft-mcp-claude.sh](add-figcraft-mcp-claude.sh) | Registers `figcraft` as a user-level stdio MCP server in Claude Code using `figcraft-cli mcp --attach 7979`. |
| [remove-figcraft-mcp-claude.sh](remove-figcraft-mcp-claude.sh) | Removes the user-level `figcraft` registration from Claude Code. |
