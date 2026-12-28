---
name: texturecraft
description: Paint and revise 3D mesh textures in TextureCraft with MCP or the CLI (texturecraft-cli). Use for .tcraft projects, UV and texture set inspection, mesh map baking, masks, .tcmat smart materials and PBR texture exports.
---

# TextureCraft

Use `texturecraft` MCP for interactive painting, live viewport coordinates and unsaved layers. Use `texturecraft-cli` directly for saved projects, scripted edits, previews and repeatable exports. If a task depends on the open project, report a missing live connection. A saved file may lack the latest strokes.

## Saved projects with the CLI

For saved files, run the Bash examples from the job directory. Replace the sample filenames with the intended paths and quote paths containing spaces. Resolve the CLI from `PATH` or set `texturecraft_cli` to a verified absolute executable path. Keep these variables in the same shell.

```bash
cli=${texturecraft_cli:-$(type -P texturecraft-cli)} &&
[[ -n "$cli" && -f "$cli" && -x "$cli" ]] &&
cli=$(realpath -e -- "$cli") &&
"$cli" --help
```

If lookup or verification fails, stop CLI work and report the missing tool. An already connected MCP session can operate independently.

Run `"$cli" info Scout.tcraft` for JSON covering the mesh, UV report, texture sets and layers. For a scripted edit, find parameters with `"$cli" commands --filter layer.add.fill` and save to a new file, for example `"$cli" run Scout.tcraft layer.add.fill '{"name":"Enamel","color":"#10757D"}' -o Scout-v2.tcraft`.

Choose the commands needed for the requested preview or export. Substitute the intended project, preset and resolution. To include the edit above, use `Scout-v2.tcraft` as the input.

```bash
"$cli" render Scout.tcraft preview.png --size 512x384 --samples 4 --cpu
"$cli" run Scout.tcraft export.presets
"$cli" export Scout.tcraft textures --preset "glTF PBR Metal Roughness" --format png --size 1024
```

CPU previews require a positive sample count. Use `WIDTHxHEIGHT` for the preview and a single side length for the exported textures. Check the exact preset name and verify the files and channel packing against the target renderer.

## Find the right mesh with MCP

- With agent access enabled, the server discovers the open window. Read `session_inspect` for the project, mesh, unsaved changes, active texture set, channels and layer stack. For a live edit, verify the current window with `ui_inspect`. A headless session has its own project.
- If a live window is needed and TextureCraft is closed, follow [Locate the desktop app](#locate-the-desktop-app). Preserve unsaved work in existing sessions.
- Check `agent_folders`. Use forward-slash paths relative to the read folder for inputs and the write folder for outputs. Use `project_open` for a `.tcraft` file. Use `mesh_import` to start a new project from a mesh, or `project_new` for a built-in mesh. Protect unsaved work before replacing the active project.
- For a revised mesh in an existing project, review material order and UV changes before `mesh_reimport`. Texture sets map by material index. Check `preserveStrokes` when UVs change and verify reprojection on a copy.

## Locate the desktop app

Only run this lookup when a live window is needed. Prefer a verified `texturecraft_gui` override, then the desktop command on `PATH`, then the launcher beside the resolved CLI. The override can point to an executable AppImage. These are shell variables for the examples. The GUI lookup also works without a CLI when the desktop command or override is available.

```bash
gui=${texturecraft_gui:-$(type -P texturecraft || true)}
if [[ -z "$gui" ]]; then
    candidate=${texturecraft_cli:-$(type -P texturecraft-cli || true)}
    if [[ -f "$candidate" && -x "$candidate" ]] && resolved=$(realpath -e -- "$candidate"); then
        gui="${resolved%/*}/texturecraft"
    fi
fi
[[ -n "$gui" && -f "$gui" && -x "$gui" ]]
```

If lookup fails, consult the installed desktop entry or user configuration for the correct executable, set `texturecraft_gui` and retry. Never evaluate a desktop entry as shell code. If unresolved, report the limitation. After a successful check, launch with `"$gui"` when needed. For a direct AppImage that requires extraction on Linux, use `APPIMAGE_EXTRACT_AND_RUN=1 "$gui"` in a separate process. If GUI access is blocked, request the required permission. Wait for startup, reconnect MCP and confirm the intended window with `ui_inspect`.

## Optional setup and removal

The installed tools work independently of the setup scripts. For setup or removal, set `skill_file` to the absolute path of this loaded `SKILL.md`. The scripts are one directory above `skill-setup`. Resolve the skill symlink first. For a detached copy, set `artcraft_root` to the verified checkout containing `setup.sh`. These variables are local to the example.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
setup_root=$(realpath -e -- "${artcraft_root:-${skill_path%/*}/../..}") &&
[[ -x "$setup_root/setup.sh" && -x "$setup_root/add-craft.sh" &&
   -x "$setup_root/remove-craft.sh" && -f "$setup_root/craft-cli.sh" ]]
```

If lookup fails, report the missing checkout for that operation. For a verified checkout, consult its `README.md` for current AppImage and installation requirements. The CLI and GUI overrides above affect skill commands only.

When setup is requested, run `"$setup_root/setup.sh"` without arguments. Select **3** for TextureCraft. For a removal request, select **R** before the app. Choose only the requested components. Component **1** installs the CLI and desktop launcher, **2** registers Codex MCP and **3** registers Claude Code MCP. Window access (**4**) and automatic CLI refresh (**5**) are separate opt-ins. After installation, repeat the relevant discovery checks.

## Bake, layer and paint

1. Inspect UV coverage, material assignments, resolution and available baked maps. Identify the target renderer's channel packing and normal convention. Use `command_list` to check supported commands, then `command_run` with `textureSet.select` and the target `ts` index.
2. Bake the maps required by the material or generators. Use `bake_mesh_add` for high-resolution geometry or a cage when supplied. For example, `bake` with `{"ts":0,"maps":["ambientOcclusion","curvature"]}` targets the first set. Check the bake at seams and tight edges.
3. Keep base fills, wear, decals and hand-painted details editable on separate named layers or masks. Use commands such as `layer.add.fill` and `layer.add.paint`. Before painting, check the selected layer ID and use `layer.select` to target its content or mask.
4. Capture the surface with `viewport_screenshot` in the open window or `viewport_render` headlessly. If the GPU is unavailable, try `{"cpu":true,"samples":4}` for a 3D preview.
5. Give `paint_stroke` the matching `viewport` dimensions and points in pixels from the top left. Render-only camera overrides can misalign strokes. Test a short stroke, inspect the result, then continue.

## Verify and deliver

- Check the 3D surface from several angles and inspect the 2D UV view for seams, bleed and missed islands. Verify the intended channels and sets changed. If `command_batch` fails, recheck the stack before retrying because earlier steps can persist.
- Save the editable project with `project_save` as `.tcraft`. For a reusable layer or folder, use `material_save` to write a `.tcmat` smart material. Bake the destination mesh's own maps when reusing it.
- For texture delivery, discover presets with `command_run` and `{"id":"export.presets"}`, then use `textures_export` with the requested sets and preset. Use `mesh_export` when a textured mesh is requested. Verify the returned filenames, packing, sizes and warnings. Report the project and output paths. Leave files unchanged for inspection-only requests.
