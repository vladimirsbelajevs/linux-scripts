---
name: figcraft
description: Design, review and implement FigCraft interfaces, wireframes, components and prototypes. Use MCP for live selections and editing or the CLI (figcraft-cli) to inspect .figcraft files, script changes and export frames.
---

# FigCraft

Use `figcraft` MCP for the current selection, unsaved edits and interactive design work. Use `figcraft-cli` directly for saved designs, scripted changes and repeatable exports. If the task requires the live canvas and MCP cannot reach it, report the missing connection. A file on disk may be out of date.

## Saved designs with the CLI

For saved files, run the Bash examples from the job directory. Replace the sample filenames with the intended paths and quote paths containing spaces. Resolve the CLI from `PATH` or set `figcraft_cli` to a verified absolute executable path. Keep these variables in the same shell.

```bash
cli=${figcraft_cli:-$(type -P figcraft-cli)} &&
[[ -n "$cli" && -f "$cli" && -x "$cli" ]] &&
cli=$(realpath -e -- "$cli") &&
"$cli" --help
```

If lookup or verification fails, stop CLI work and report the missing tool. An already connected MCP session can operate independently.

Run `"$cli" info design.figcraft --json` to find page names, top-level frame IDs, missing fonts and import notes. Choose the relevant operation and substitute the actual file, page and layer names.

```bash
"$cli" render design.figcraft --page "Page 1" --out page.png
"$cli" export design.figcraft --node "Checkout" --out checkout.png --scale 2
```

`render` includes the whole page and its background. For a single layer, use `export --node` with its ID if names repeat. Check the output dimensions against the frame and export scale.

For scripted edits, discover parameters with `"$cli" commands --filter frame.create`. Put steps such as `[{"command":"frame.create","params":{"name":"Checkout","width":360,"height":640}}]` in `edits.json`. Run `"$cli" run edits.json --in design.figcraft --out revised.figcraft`, omitting `--in` to start a new design. Check each JSON result and inspect the saved copy.

## Find the right design with MCP

- The server discovers the open window when the user enables agent access. Check `inspect_ui` for the backend before acting on a live selection. A headless session has its own document.
- If a live window is needed and FigCraft is closed, follow [Locate the desktop app](#locate-the-desktop-app). Preserve unsaved work in existing sessions.
- Identify the target from the user's file, layer link, selection or project conventions. When several files match, clarify which to change. Check `agent_folders` for the allowed locations. For files on disk, use `open_file` with an absolute path inside the read folder. Check import warnings and stale or unsaved state before reloading.

## Locate the desktop app

Only run this lookup when a live window is needed. Prefer a verified `figcraft_gui` override, then the desktop command on `PATH`, then the launcher beside the resolved CLI. The override can point to an executable AppImage. These are shell variables for the examples. The GUI lookup also works without a CLI when the desktop command or override is available.

```bash
gui=${figcraft_gui:-$(type -P figcraft || true)}
if [[ -z "$gui" ]]; then
    candidate=${figcraft_cli:-$(type -P figcraft-cli || true)}
    if [[ -f "$candidate" && -x "$candidate" ]] && resolved=$(realpath -e -- "$candidate"); then
        gui="${resolved%/*}/figcraft"
    fi
fi
[[ -n "$gui" && -f "$gui" && -x "$gui" ]]
```

If lookup fails, consult the installed desktop entry or user configuration for the correct executable, set `figcraft_gui` and retry. Never evaluate a desktop entry as shell code. If unresolved, report the limitation. After a successful check, launch with `"$gui"` when needed. For a direct AppImage that requires extraction on Linux, use `APPIMAGE_EXTRACT_AND_RUN=1 "$gui"` in a separate process. If GUI access is blocked, request the required permission. Wait for startup, reconnect MCP and confirm the intended window with `inspect_ui`.

## Optional setup and removal

The installed tools work independently of the setup scripts. For setup or removal, set `skill_file` to the absolute path of this loaded `SKILL.md`. The scripts are one directory above `skill-setup`. Resolve the skill symlink first. For a detached copy, set `artcraft_root` to the verified checkout containing `setup.sh`. These variables are local to the example.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
setup_root=$(realpath -e -- "${artcraft_root:-${skill_path%/*}/../..}") &&
[[ -x "$setup_root/setup.sh" && -x "$setup_root/add-craft.sh" &&
   -x "$setup_root/remove-craft.sh" && -f "$setup_root/craft-cli.sh" ]]
```

If lookup fails, report the missing checkout for that operation. For a verified checkout, consult its `README.md` for current AppImage and installation requirements. The CLI and GUI overrides above affect skill commands only.

When setup is requested, run `"$setup_root/setup.sh"` without arguments. Select **1** for FigCraft. For a removal request, select **R** before the app. Choose only the requested components. Component **1** installs the CLI and desktop launcher, **2** registers Codex MCP and **3** registers Claude Code MCP. Window access (**4**) and automatic CLI refresh (**5**) are separate opt-ins. After installation, repeat the relevant discovery checks.

## Understand the layout

1. Use `run_command` with `{"command":"doc.list"}` to identify open files. Refresh the document ID after creating, opening or reloading a file. Pass it as `document` when multiple tabs are open.
2. Call `inspect_document` with `{"outline":true}` to locate pages and frames. Use `get_node` for the target subtree and `screenshot` with the frame IDs for the visual baseline.
3. Read `design_documents` when available. Use `design_context` to identify components, variables, applied styles, computed dimensions and missing responsive behavior. Check the project's tokens and nearby screens for conventions.
4. For an inspection or review, report findings against the relevant frame or layer IDs. Leave the file unchanged.

## Design and verify

- For a new state, duplicate a similar frame with `run_command` → `edit.duplicate`. Set `params.ids` to the source IDs and `params.map` to true to find the copied children. When the source contains main components, use `params.mains` set to `"instances"` to keep copies linked.
- For in-place revisions, preserve referenced names, links and IDs. For a new document use `file.new` and size frames for the intended viewport.
- Use `list_commands` to confirm command parameters. Place shared controls with `instance.create` and bind existing variables. Use `create_node` and `set_properties` for new content and targeted edits. Positions are relative to the parent frame. In auto layout, adjust gap, padding, alignment and sizing.
- Use real interface copy and include relevant states such as loading, empty and error. Group related edits with `batch` for one undo step. Check the resulting nodes and screenshots for clipping, spacing, contrast and text wrapping at the requested sizes.
- Save intended changes with `save_file`. Supply an absolute path under the write folder for a new `.figcraft` file or a copy. Verify the saved document and report its path, page and frame names.

## Implementation handoff

For code work, check `component_mappings` and reuse the project's components and assets. Compare the rendered UI at the frame's viewport using `compare_design` when available. Explain intentional differences. Follow the project's review and version-control conventions.
