# ArtCraft AppImage setup

Run the interactive installer from this folder.

```sh
./setup.sh
```

**To set up all three apps**, enter `A` at the app prompt. Then enter `1 2` for the CLI and Codex, `1 3` for the CLI and Claude Code, or `A` for the CLI and both clients. Window access and automatic CLI refresh are separate choices.

## Menu

1. Select the apps using **1** for FigCraft, **2** for MaterialCraft or **3** for TextureCraft. Enter **R** first to switch to removal.
2. Select the components using **1** for the CLI, **2** for Codex MCP, **3** for Claude Code MCP, **4** for access to open windows or **5** for automatic CLI refresh.

Separate multiple numbers with spaces. Enter `1 2 3 4` to include window access in a new installation. Press **B** to go back or **Q** to quit. MCP setup and removal require Python 3.11 or newer and the selected clients on your `PATH`. Both clients use the absolute CLI path. Add `~/.local/bin` to your `PATH` to run the CLIs directly.

## Running setup again

You can repeat **A → A** to refresh all three CLIs and fill in missing MCP registrations. The installer leaves unchanged binaries and links in place. It keeps existing registrations, including custom arguments, environment variables, disabled tools and other client settings. Window access stays as you set it.

If a CLI path belongs to another installation or a server name points to another command, setup stops and leaves the conflicting item untouched. Review the conflict before retrying. To reset a managed registration to its defaults, remove just that client registration and add it again.

## AppImages and MCP

Keep the executable AppImages under `~/AppImages/` with the filenames below. The installer uses the CLI bundled with each app.

| AppImage | CLI in `~/.local/bin` | MCP server name |
| --- | --- | --- |
| `figcraft.appimage` | `figcraft-cli` | `figcraft` |
| `materialcraft.appimage` | `materialcraft-cli` | `materialcraft` |
| `texturecraft.appimage` | `texturecraft-cli` | `texturecraft` |

All three apps use `add-craft.sh` and `remove-craft.sh`. The shared CLI installer extracts the native `usr/bin/<app>-cli` from each AppImage into `~/.local/lib/artcraft-adjust/` and links it into `~/.local/bin/`. Component **1** also installs an agent launcher beside each native CLI.

**Upgrading from the FigCraft wrapper?** Choose **1 → 1** for FigCraft alone or **A → 1** for all three CLIs. Setup replaces the original wrapper only after the extracted binary passes its version check. The CLI path stays the same, so existing MCP registrations continue to work.

To refresh a CLI manually after an AppImage update, select that app and component **1**.

## Automatic CLI refresh

Choose **5** to watch the selected AppImages for updates. This is optional and requires a running systemd user session, regular executable AppImage files and CLIs installed by these scripts. **Enable it only for trusted updates.** The watcher runs the changed AppImage under your account to extract its CLI and runs the new binary with `--version` before replacing the old one.

| Goal | Menu choices |
| --- | --- |
| Watch all three installed CLIs | **A → 5** |
| Install FigCraft's CLI and enable its watcher | **1 → 1 5** |
| Stop watching FigCraft and keep its CLI | **R → 1 → 5 → Y** |
| Stop all three watchers | **R → A → 5 → Y** |

Only the selected `artcraft-sync@<app>.path` units start with your session. **There is no login check, timer or periodic scan.** Enabling a watcher leaves the existing CLI alone. If an AppImage changed while the watcher was off, use **1** at the component prompt to refresh the CLI manually.

Each watcher listens for changes to its exact filename in `~/AppImages/`. A change starts a short-lived service for that app. It waits for the file to settle and leaves the previous CLI in place if extraction or validation fails. Removing a CLI through the menu stops its watcher. MCP settings stay unchanged. Restart a running MCP client to pick up a refreshed CLI.

For FigCraft, check the watcher with `systemctl --user status artcraft-sync@figcraft.path` and view refresh logs with `journalctl --user -u artcraft-sync@figcraft.service`. Replace `figcraft` with `materialcraft` or `texturecraft` for the other apps.

## Automatic window discovery

The installer registers stdio servers globally in Codex and at user scope in Claude Code. Each app has a separate folder for reading and writing project files under `~/Documents/ArtCraft/Agents/` named `FigCraft`, `MaterialCraft` or `TextureCraft`. The installer leaves desktop launchers alone.

### Starting a window from an agent

When MCP requests a closed app, the native CLI calls the launcher beside it. To upgrade older direct AppImage links, run **A → 1** once. No MCP re-registration is needed. Agents can also open a specific app explicitly when a live window is required.

```sh
"$HOME/.local/lib/artcraft-adjust/figcraft"
"$HOME/.local/lib/artcraft-adjust/materialcraft"
"$HOME/.local/lib/artcraft-adjust/texturecraft"
```

Each launcher uses `systemd-run --user --collect` and sets `APPIMAGE_EXTRACT_AND_RUN=1` inside the transient service. This avoids FUSE and keeps the window alive when the agent shell exits. Only the GUI runs in the service. Saved-file commands and MCP stdio still run directly. Nothing starts at login.

Launching requires access to the graphical session's systemd user bus. If the agent cannot reach it, use an approved desktop launch or open the app normally. Check that MCP sees the intended live window before editing. A client already in a headless session may need to reconnect.

### Allow agents to edit open windows

1. Save your work and close the selected apps.
2. Run `./setup.sh` and choose the apps. For all three, press **A**.
3. Enter **4** and confirm with **Y**. This lets local AI agents view and edit open projects. Press Enter to leave access unchanged.
4. Reopen the apps and restart Codex or Claude Code so the servers discover the windows.

To turn off access for all three apps, close them and choose **R → A → 4 → Y**. This keeps the CLIs and MCP registrations installed. With window access off, MCP works in a separate session.

Option **4** uses Python 3 and `pgrep` on Linux. It writes the saved `connectAgents` preference directly because the apps' CLIs have no command to grant access. It preserves the separate **Allow Agent Control** setting, custom folders and ports. If the ArtCraft Launcher manages agent access, use its **Settings → AI agents** switch instead.

You can also change **Let AI agents use this window** in each app.

- [FigCraft 0.21.0](https://github.com/storytold/figcraft/blob/v0.21.0/docs/mcp.md) uses **Preferences → AI agents**.
- [MaterialCraft 0.5.0](https://github.com/storytold/materialcraft/blob/v0.5.0/docs/control-protocol.md) uses **Edit → Preferences → AI Agents**.
- [TextureCraft 0.7.3](https://github.com/storytold/texturecraft/blob/v0.7.3/docs/control-protocol.md) uses **Edit → Settings → AI Agents**.

FigCraft 0.20.0 requires the ArtCraft Launcher for live access. For older installations, remove any fixed control port from the desktop launch command and restart FigCraft before using discovery.

## Removal

Choose **R**, select the apps, select the components, and confirm with **Y**. Press Enter at the confirmation prompt to cancel. For example, **R → 2 3 → A → Y** removes both new CLIs and both clients' registrations for those apps. Use **1 2 3 4** instead of **A** at the component prompt to revoke window access as well.

Select the registrations along with the CLI to remove them first. Repeating removal skips missing registrations and CLIs. The installer leaves AppImages, desktop entries and project folders in place.

If a step fails, the script stops and keeps any changes already made.
