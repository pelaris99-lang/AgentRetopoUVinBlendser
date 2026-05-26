from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.mesh_analysis import mesh_stats  # noqa: E402
from grace_agent_retopo.qa_render import render_views  # noqa: E402


class UnionFind:
    def __init__(self, size):
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, value):
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)
        if root_a == root_b:
            return
        if self.rank[root_a] < self.rank[root_b]:
            self.parent[root_a] = root_b
        elif self.rank[root_a] > self.rank[root_b]:
            self.parent[root_b] = root_a
        else:
            self.parent[root_b] = root_a
            self.rank[root_a] += 1


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--object", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--min-faces", type=int, default=100)
    parser.add_argument("--resolution", type=int, default=1024)
    return parser.parse_args(argv)


def mesh_component_faces(mesh):
    union = UnionFind(len(mesh.vertices))
    for edge in mesh.edges:
        union.union(edge.vertices[0], edge.vertices[1])
    roots = {}
    vertex_component = {}
    for vertex in mesh.vertices:
        root = union.find(vertex.index)
        if root not in roots:
            roots[root] = len(roots)
        vertex_component[vertex.index] = roots[root]
    polygon_component = {}
    counts = Counter()
    for polygon in mesh.polygons:
        comp = vertex_component[polygon.vertices[0]]
        polygon_component[polygon.index] = comp
        counts[comp] += 1
    return polygon_component, counts


def delete_components(obj, polygon_component, component_face_counts, min_faces):
    tiny_components = {comp for comp, count in component_face_counts.items() if count < min_faces}
    if not tiny_components:
        return {"deleted_components": [], "deleted_faces": 0, "deleted_vertices": 0}

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    faces_to_delete = [face for face in bm.faces if polygon_component.get(face.index) in tiny_components]
    deleted_face_count = len(faces_to_delete)
    bmesh.ops.delete(bm, geom=faces_to_delete, context="FACES")
    bm.verts.ensure_lookup_table()
    orphan_verts = [vert for vert in bm.verts if not vert.link_faces]
    deleted_vert_count = len(orphan_verts)
    bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return {
        "deleted_components": sorted(tiny_components),
        "deleted_faces": deleted_face_count,
        "deleted_vertices": deleted_vert_count,
    }


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    obj = bpy.data.objects.get(args.object)
    if obj is None:
        raise ValueError(f"Object not found: {args.object}")

    before = mesh_stats(obj, detailed=False)
    polygon_component, counts = mesh_component_faces(obj.data)
    cleanup = delete_components(obj, polygon_component, counts, args.min_faces)
    after = mesh_stats(obj, detailed=False)
    renders = render_views([obj], output_dir / "renders", "tiny_component_cleanup", resolution=args.resolution)
    blend_path = output_dir / "cleaned_candidate.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": obj.name,
        "min_faces": args.min_faces,
        "component_face_counts": dict(sorted(counts.items())),
        "cleanup": cleanup,
        "before": before,
        "after": after,
        "renders": renders,
        "candidate_blend": str(blend_path),
    }
    report_path = output_dir / "tiny_component_cleanup_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(report_path), "cleanup": cleanup, "before_faces": before["faces"], "after_faces": after["faces"]}))


if __name__ == "__main__":
    main()
