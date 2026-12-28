---
name: materialcraft
description: Create, inspect or revise procedural PBR graphs in MaterialCraft with MCP or the CLI (materialcraft-cli). Use for .mcraft or .sbs packages, reusable .mcmat materials, tiling surfaces, previews and map exports.
---

# MaterialCraft

Use `materialcraft` MCP for interactive graph work and unsaved changes in an open package. Use `materialcraft-cli` directly to inspect, cook, render or export saved materials. If a live edit is required and the connection is unavailable, report that limitation.

## Saved materials with the CLI

For saved files, run the Bash examples from the job directory. Replace the sample filenames with the intended paths and quote paths containing spaces. Resolve the CLI from `PATH` or set `materialcraft_cli` to a verified absolute executable path. Keep these variables in the same shell.

```bash
cli=${materialcraft_cli:-$(type -P materialcraft-cli)} &&
[[ -n "$cli" && -f "$cli" && -x "$cli" ]] &&
cli=$(realpath -e -- "$cli") &&
"$cli" --help
```

If lookup or verification fails, stop CLI work and report the missing tool. An already connected MCP session can operate independently.

Run `"$cli" info Clay.mcraft` to inspect a saved `.mcraft` or `.sbs` package as JSON. Choose the target from `graphs[].index` and replace the example index `0` below. For a new package, `"$cli" new pbr Clay.mcraft --name Clay --size 256` creates a small PBR graph.

```bash
"$cli" cook Clay.mcraft --graph 0 --full
"$cli" render Clay.mcraft preview.png --graph 0 --scene sphere --size 512x512
"$cli" export Clay.mcraft maps --graph 0 --format png --depth 16 --size 256
"$cli" publish Clay.mcraft Clay.mcmat --graph 0
```

Choose the command for the requested deliverable. Check `nodes[].error` in the cook result. Use fresh output paths and verify the exported channels, dimensions and bit depth. Named export profiles such as `--profile materialx` set their own formats and names, so omit `--format` and `--pattern`. Use `"$cli" info Clay.mcmat` to verify the published interface.

## Find the right package with MCP

- With agent access enabled, the server discovers the open window. Use `session_inspect` to identify the active package, graph, unsaved edits and warnings. For a live edit, verify the window with `ui_inspect`. A separate session may open on a sample graph.
- If a live window is needed and MaterialCraft is closed, follow [Locate the desktop app](#locate-the-desktop-app). Preserve unsaved work in existing sessions.
- Check `agent_folders`. Use forward-slash paths relative to the read folder for inputs and the write folder for outputs. If the folders are null in a headless session, check the server's configured roots. Use `package_open` for an existing `.mcraft` or `.sbs`. Check `package.warnings` for missing resources and unsupported nodes before saving over a source.

## Locate the desktop app

Only run this lookup when a live window is needed. Prefer a verified `materialcraft_gui` override, then the desktop command on `PATH`, then the launcher beside the resolved CLI. The override can point to an executable AppImage. These are shell variables for the examples. The GUI lookup also works without a CLI when the desktop command or override is available.

```bash
gui=${materialcraft_gui:-$(type -P materialcraft || true)}
if [[ -z "$gui" ]]; then
    candidate=${materialcraft_cli:-$(type -P materialcraft-cli || true)}
    if [[ -f "$candidate" && -x "$candidate" ]] && resolved=$(realpath -e -- "$candidate"); then
        gui="${resolved%/*}/materialcraft"
    fi
fi
[[ -n "$gui" && -f "$gui" && -x "$gui" ]]
```

If lookup fails, consult the installed desktop entry or user configuration for the correct executable, set `materialcraft_gui` and retry. Never evaluate a desktop entry as shell code. If unresolved, report the limitation. After a successful check, launch with `"$gui"` when needed. For a direct AppImage that requires extraction on Linux, use `APPIMAGE_EXTRACT_AND_RUN=1 "$gui"` in a separate process. If GUI access is blocked, request the required permission. Wait for startup, reconnect MCP and confirm the intended window with `ui_inspect`.

## Optional setup and removal

The installed tools work independently of the setup scripts. For setup or removal, set `skill_file` to the absolute path of this loaded `SKILL.md`. The scripts are one directory above `skill-setup`. Resolve the skill symlink first. For a detached copy, set `artcraft_root` to the verified checkout containing `setup.sh`. These variables are local to the example.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
setup_root=$(realpath -e -- "${artcraft_root:-${skill_path%/*}/../..}") &&
[[ -x "$setup_root/setup.sh" && -x "$setup_root/add-craft.sh" &&
   -x "$setup_root/remove-craft.sh" && -f "$setup_root/craft-cli.sh" ]]
```

If lookup fails, report the missing checkout for that operation. For a verified checkout, consult its `README.md` for current AppImage and installation requirements. The CLI and GUI overrides above affect skill commands only.

When setup is requested, run `"$setup_root/setup.sh"` without arguments. Select **2** for MaterialCraft. For a removal request, select **R** before the app. Choose only the requested components. Component **1** installs the CLI and desktop launcher, **2** registers Codex MCP and **3** registers Claude Code MCP. Window access (**4**) and automatic CLI refresh (**5**) are separate opt-ins. After installation, repeat the relevant discovery checks.

## Build the graph

1. Identify the target material, surface scale, tiling, output resolution and consuming renderer from the brief or existing assets. For a new standalone package, use `command_run` with `{"id":"file.new","params":{"newPackage":true,"template":"pbr","name":"Clay","size":1024}}`, adapting the name and power-of-two size. Use `graph_new` to add a graph to the current package instead.
2. Inspect the active graph's nodes and connections. Trace each output identifier upstream to its sources. Use `command_list` to find operations such as `graph.open`, and `library_list` to verify available node definitions, inputs, outputs and parameter ranges.
3. Reuse existing branches. Tune parameters with `node_param`, create nodes with `node_add` and wire the returned IDs with `node_connect`. Connecting to an occupied input replaces its previous source. Check which outputs share a node before changing it.
4. Keep base color free of baked lighting. Derive height and normal detail from a consistent relief signal. Use linear values for roughness, metallic and masks. For example, a uniform node feeding roughness can use `[0.72, 0.72, 0.72, 1]` for its color. A hex gray undergoes color conversion. Check the target's normal convention and color spaces.

## Verify and deliver

- Check `graph.nodes[].cooked.error`, disconnected outputs and `material3d.channels` in `session_inspect`. After a failed `command_batch`, inspect completed steps before retrying. Earlier changes can persist.
- Check individual maps in 2D and the combined surface in 3D. Use `view_screenshot` in the open window or `view_render` headlessly. For a tileable material, preview several repeats and inspect seams, surface scale and highlights.
- Save editable work with `package_save`. A `.mcraft` package is self-contained. Keep an `.sbs` file with its adjacent resources. For delivery, use `material_export` for a procedural `.mcmat` or `outputs_export` for baked maps. Check the returned files against the requested channels, format, bit depth and size.
- Report the package path, graph, exports and any unresolved warnings. For inspection-only requests, leave the source unchanged.
