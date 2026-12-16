---
name: figcraft-design
description: Design, review and implement FigCraft interfaces, wireframes, components and prototypes. Use MCP for live selections and editing or the CLI (figcraft-cli) to inspect .figcraft files, script changes and export frames.
---

# FigCraft design

Use `figcraft` MCP for the current selection, unsaved edits and interactive design work. Use `figcraft-cli` directly for saved designs, scripted changes and repeatable exports. If the task requires the live canvas and MCP cannot reach it, report the missing connection. A file on disk may be out of date.

## Saved designs with the CLI

Run `figcraft-cli info design.figcraft --json` to find page names, top-level frame IDs, missing fonts and import notes. Choose the relevant operation and substitute the actual file, page and layer names.

```sh
figcraft-cli render design.figcraft --page "Page 1" --out page.png
figcraft-cli export design.figcraft --node "Checkout" --out checkout.png --scale 2
```

`render` includes the whole page and its background. For a single layer, use `export --node` with its ID if names repeat. Check the output dimensions against the frame and export scale.

For scripted edits, discover parameters with `figcraft-cli commands --filter frame.create`. Put steps such as `[{"command":"frame.create","params":{"name":"Checkout","width":360,"height":640}}]` in `edits.json`. Run `figcraft-cli run edits.json --in design.figcraft --out revised.figcraft`, omitting `--in` to start a new design. Check each JSON result and inspect the saved copy.

## Find the right design with MCP

- The server discovers the open window when the user enables agent access. Check `inspect_ui` for the backend before acting on a live selection. A headless session has its own document.
- Identify the target from the user's file, layer link, selection or project conventions. When several files match, clarify which to change. Check `agent_folders` for the allowed locations. For files on disk, use `open_file` with an absolute path inside the read folder. Check import warnings and stale or unsaved state before reloading.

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
