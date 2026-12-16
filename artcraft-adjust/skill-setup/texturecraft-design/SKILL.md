---
name: texturecraft-design
description: Paint and revise 3D mesh textures in TextureCraft with MCP or the CLI (texturecraft-cli). Use for .tcraft projects, UV and texture set inspection, mesh map baking, masks, .tcmat smart materials and PBR texture exports.
---

# TextureCraft design

Use `texturecraft` MCP for interactive painting, live viewport coordinates and unsaved layers. Use `texturecraft-cli` directly for saved projects, scripted edits, previews and repeatable exports. If a task depends on the open project, report a missing live connection. A saved file may lack the latest strokes.

## Saved projects with the CLI

Run `texturecraft-cli info Scout.tcraft` for JSON covering the mesh, UV report, texture sets and layers. For a scripted edit, find parameters with `texturecraft-cli commands --filter layer.add.fill` and save to a new file, for example `texturecraft-cli run Scout.tcraft layer.add.fill '{"name":"Enamel","color":"#10757D"}' -o Scout-v2.tcraft`.

Choose the commands needed for the requested preview or export. Substitute the intended project, preset and resolution. To include the edit above, use `Scout-v2.tcraft` as the input.

```sh
texturecraft-cli render Scout.tcraft preview.png --size 512x384 --samples 4 --cpu
texturecraft-cli run Scout.tcraft export.presets
texturecraft-cli export Scout.tcraft textures --preset "glTF PBR Metal Roughness" --format png --size 1024
```

CPU previews require a positive sample count. Use `WIDTHxHEIGHT` for the preview and a single side length for the exported textures. Check the exact preset name and verify the files and channel packing against the target renderer.

## Find the right mesh with MCP

- With agent access enabled, the server discovers the open window. Read `session_inspect` for the project, mesh, unsaved changes, active texture set, channels and layer stack. For a live edit, verify the current window with `ui_inspect`. A headless session has its own project.
- Check `agent_folders`. Use forward-slash paths relative to the read folder for inputs and the write folder for outputs. Use `project_open` for a `.tcraft` file. Use `mesh_import` to start a new project from a mesh, or `project_new` for a built-in mesh. Protect unsaved work before replacing the active project.
- For a revised mesh in an existing project, review material order and UV changes before `mesh_reimport`. Texture sets map by material index. Check `preserveStrokes` when UVs change and verify reprojection on a copy.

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
