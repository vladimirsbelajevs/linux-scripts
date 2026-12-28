"""Run in a fresh background Blender process with -- source.obj candidate.obj report.json."""

import json
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
from mathutils.bvhtree import BVHTree


def load_surface(path):
    if path.suffix.lower() != ".obj" or not path.is_file():
        raise ValueError(f"Expected an OBJ file at {path}")
    before = set(bpy.data.objects)
    result = bpy.ops.wm.obj_import(
        filepath=str(path.resolve()), use_split_objects=False, use_split_groups=False,
        forward_axis="NEGATIVE_Y", up_axis="Z", validate_meshes=False,
    )
    objects = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if "FINISHED" not in result or len(objects) != 1 or not objects[0].data.polygons:
        raise ValueError(f"Expected a nonempty surface in {path}")
    mesh = bmesh.new()
    mesh.from_mesh(objects[0].data)
    mesh.transform(objects[0].matrix_world)
    return mesh


def topology(mesh):
    components = 0
    for v in mesh.verts:
        if v.tag:
            continue
        components += 1
        v.tag = True
        pending = [v]
        while pending:
            current = pending.pop()
            for edge in current.link_edges:
                other = edge.other_vert(current)
                if not other.tag:
                    other.tag = True
                    pending.append(other)
    return {
        "vertices": len(mesh.verts),
        "faces": len(mesh.faces),
        "face_sizes": dict(Counter(len(f.verts) for f in mesh.faces)),
        "triangles_after_triangulation": sum(len(f.verts) - 2 for f in mesh.faces),
        "vertex_components": components,
        "boundary_edges": sum(e.is_boundary for e in mesh.edges),
        "wire_edges": sum(e.is_wire for e in mesh.edges),
        "edges_with_over_two_faces": sum(len(e.link_faces) > 2 for e in mesh.edges),
        "inconsistent_winding_edges": sum(e.is_manifold and not e.is_contiguous for e in mesh.edges),
        "zero_area_faces": sum(f.calc_area() == 0 for f in mesh.faces),
        "interior_valences": dict(Counter(len(v.link_edges) for v in mesh.verts if not v.is_boundary)),
    }


def deviation(mesh, target):
    # Bound query cost on dense sculpts. Include face centers to sample between vertices.
    tree = BVHTree.FromBMesh(target)
    distances = []
    for items, point in ((mesh.verts, lambda v: v.co), (mesh.faces, lambda f: f.calc_center_median())):
        stride = max(1, (len(items) + 9999) // 10000)
        items.ensure_lookup_table()
        for i in range(0, len(items), stride):
            distance = tree.find_nearest(point(items[i]))[3]
            if distance is None:
                raise ValueError("Nearest surface query failed")
            distances.append(distance)
    distances.sort()
    return {"samples": len(distances), "max": distances[-1], "p95": distances[int(.95 * (len(distances) - 1))]}


def main():
    source, candidate, report = map(Path, sys.argv[sys.argv.index("--") + 1:])
    a, b = load_surface(source), load_surface(candidate)
    data = {
        "source": {"file": str(source), **topology(a)},
        "candidate": {"file": str(candidate), **topology(b)},
        "sampled_distance_obj_units": {
            "source_to_candidate": deviation(a, b),
            "candidate_to_source": deviation(b, a),
        },
    }
    with report.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")
    print(f"Review {report} against the asset tolerances and inspect guide placement in Blender.")


if __name__ == "__main__":
    main()
