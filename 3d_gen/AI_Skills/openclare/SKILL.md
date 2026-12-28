---
name: openclare
description: Clean Hi3D meshes in Blender, guide quad retopology with the local OpenClare CLI, and validate fitted 3D assets. Use for animated character topology, anatomical guides, mesh checks, remesh diagnostics and setup troubleshooting.
---

# OpenClare

Use this for the production mesh after fitting the complete high-poly assembly in Blender and before final UVs, baking or export. Follow the active asset workflow and user scope. For installation questions, explain the commands without starting a build.

## Locate the CLI and bundled tools

Use Bash in the attempt directory. Set `skill_file` to the absolute path of the loaded `SKILL.md` from the session. Keep these variables in the same shell or repeat their initialization. Resolve symlinks before locating sibling files.

```bash
skill_path=$(realpath -e -- "${skill_file:?Supply the loaded SKILL.md path}") &&
skill_dir=${skill_path%/*} &&
inspect_mesh="$skill_dir/scripts/inspect_mesh.py" &&
[[ -f "$inspect_mesh" && -r "$inspect_mesh" ]]
```

Use the installed executable on `PATH`. To select a verified executable outside `PATH`, set `openclare_bin` to its absolute path. This optional variable belongs to the example. The Blender extension is optional.

```bash
cli=${openclare_bin:-$(type -P openclare)} &&
[[ -n "$cli" && -f "$cli" && -x "$cli" ]] &&
cli=$(realpath -e -- "$cli") &&
"$cli" --help &&
"$cli" presets
```

Stop on any failed check. Record the resolved executable, the managed build's adjacent `version` file when present or the external build's known revision, and each invocation. Use the same executable for remeshing, measurement and layout.

### Optional managed setup and removal

An installed CLI works without the installer checkout. For lifecycle requests only, use the project containing this skill when it is under `AI_Skills/openclare`. For a detached copy, set `gen_root` to the verified generator checkout from the workspace or user configuration. Check the project identity before invoking its scripts. If unavailable, report the missing checkout for that operation. Do not guess its location.

```bash
project=$(realpath -e -- "${gen_root:-${skill_dir:?Resolve the skill first}/../..}") &&
[[ -x "$project/setup.sh" && -f "$project/openclare/setup-openclare.sh" &&
   -f "$project/lib/dispatch.sh" ]] &&
"$project/setup.sh" openclare --check
```

A successful check may indicate only that build prerequisites are ready. When installation is requested, run `"$project/setup.sh" openclare` and verify the executable separately. For a removal request, verify the same project and its executable `uninstall.sh` and `openclare/uninstall-openclare.sh`. Preview with `"$project/uninstall.sh" openclare --dry-run`. Only the managed CLI and launcher link are in scope.

## Clean Hi3D meshes in Blender before retopology

Always preserve the raw Hi3D result and clean a copy in Blender before retopology. Repeat for every component and new refinement. Never use raw Hi3D output as the remesher input.

1. Record component counts, intended boundaries, non-manifold edges, degenerate faces, winding and self-intersections before and after cleanup. Remove accidental fragments, internal faces and duplicates. Repair unintended holes, non-manifold regions, zero-area faces, intersections and inverted normals.
2. Prefer local repairs. Reserve voxel remeshing for closed volumes that need it. Preserve openings, thin details, independent parts and contact gaps. Compare the cleaned silhouette and critical close-ups with the raw refinement and references.
3. Save the cleaned mesh and checks. Recheck after assembly. Stop before retopology if defects remain or the fit regressed. Use the same verified, cleaned master for guide projection, candidate comparisons and deviation checks.

## Prepare a run

1. Preserve a versioned master with object names and transforms. Work in a fresh directory per component and attempt. Export a triangulated working OBJ for each continuous surface or independently moving part. Keep connected skin across joints. Retain the transform map and check axes, units, orientation and scale by round trip. If a rigged template must retain vertex order, fit its approved cage to the master instead of remeshing it.
2. Choose `animation` for deforming meshes, `organic` for static organic shapes or `hard-surface` for engineered parts. Start near half the triangle budget in quads. Count actual triangles after triangulation on a copy. Apply symmetry only for an intentional plane through the origin after checking the positive half.
3. Save landmarks, intended paths, density and protected regions in a per-component JSON file. Project and inspect guides in Blender in the working OBJ coordinate frame. Reproject if the surface changes.

**Animated characters and creatures require anatomical guides.** Use `--preset animation` and `--curves` together for deforming anatomy. Use unguided runs only for diagnosis. For an approved cage, use the same guides to check the fit without changing vertex order.

- Follow the actual anatomy. Trace upper and lower lid margins, socket rings, the mouth opening and lip or muzzle contours where present. Keep opposing surfaces separate.
- Guide the neck, shoulders, hips, both sides of bending joints and the tail root where present. Adjust density and pole placement for flexion and contact. For rigid parts, guide important seams, cutouts and mating edges.

| Guide | Native format |
| --- | --- |
| `--curves curves.txt` | One surface point per line as `x y z`, without OBJ prefixes. Separate paths with a blank line. Put `closed` on its own line for a ring. Curves are locked by default. |
| `--density weights.txt` | One number from 0 to 1 per OBJ vertex in file order. Higher values request denser quads. Regenerate after vertex order changes. |
| `--poles poles.txt` | One `x y z valence` per line. Use 3 or 5 in stable regions away from folds, margins and contacts. |

## Run and inspect

Adjust the example budget. Density and pole inputs are optional. Retain anatomical curves for animated characters and creatures. Keep the candidate and all reports separate from the source and earlier attempts. Stop on failure and inspect the log before using any output.

```bash
"$cli" remesh cleaned-fitted.obj candidate.obj --preset animation --quads 8000 \
  --curves curves.txt --density weights.txt --poles poles.txt \
  --poles-out result-poles.txt --notes --save-config settings.txt >remesh.log 2>&1 &&
"$cli" measure cleaned-fitted.obj candidate.obj --target 8000 --json >measure.json &&
"$cli" layout candidate.obj >layout.json
```

- Check guide breaks, dropped constraints, map inversions, actual counts and the validity flag. Investigate a null layout. Even with zero reported breaks, trace each required path on the actual edge graph. For each intended ring, verify a distinct closed loop without repeated vertices. Check spacing, poles and distance in both directions against the projected guide. Set tolerances from local edge length and feature size. Record matches and misses by region.
- Run the bundled [Blender check](scripts/inspect_mesh.py) from the attempt directory. Use the resolved `inspect_mesh` path above.
- The script writes a new JSON report with connectivity, valence, edge and face issues and sampled distances in OBJ units. Decide tolerances and intended boundaries before evaluating the results. Check self-intersections and guide paths separately.

```bash
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python "${inspect_mesh:?Resolve the bundled check first}" \
  -- cleaned-fitted.obj candidate.obj blender-check.json
```

- Reimport alongside the master in Blender. Inspect overlays, Select Linked, joins, internal faces, silhouette and shading. Keep matching wireframe and shaded views. For deforming meshes, test a temporary rig through representative poses and transitions. Record crossings, collapse, volume loss, pinching, sliding and contact failures by frame before and after corrections. For mechanisms, check motion and clearances. Record remaining defects and anything unverified.
- Correct failed regions with revised guides or local Blender edits, then repeat validation. Block final UVs, baking and export until required loops and motion checks pass. Keep processing local and use QuadriFlow only on explicit request. Preserve the last accepted mesh. Report blocked checks before baking or exporting a failed candidate.

In the Lumi test, raw Hi3D input yielded four non-manifold output edges. On the cleaned master, unguided OpenClare matched 7 of 19 target rings and guided OpenClare matched all 19. The guided elbow still needed a local correction in motion. Choose targets for each asset.

[Upstream CLI reference](https://github.com/marcgardent/openclare/blob/v0.44.0/USAGE.md)
