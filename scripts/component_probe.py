from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.qa_render import render_views  # noqa: E402


PALETTE = [
    (0.88, 0.20, 0.16, 1.0),
    (0.16, 0.46, 0.86, 1.0),
    (0.16, 0.67, 0.35, 1.0),
    (0.92, 0.63, 0.15, 1.0),
    (0.56, 0.32, 0.86, 1.0),
    (0.08, 0.62, 0.68, 1.0),
    (0.90, 0.35, 0.62, 1.0),
    (0.42, 0.46, 0.50, 1.0),
]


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
    parser.add_argument("--resolution", type=int, default=1024)
    return parser.parse_args(argv)


def edge_use_counts(mesh):
    counts = Counter()
    for polygon in mesh.polygons:
        for key in polygon.edge_keys:
            counts[tuple(sorted(key))] += 1
    return counts


def component_ids(mesh):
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
    for polygon in mesh.polygons:
        polygon_component[polygon.index] = vertex_component[polygon.vertices[0]]
    return vertex_component, polygon_component, len(roots)


def ensure_component_materials(obj, count):
    obj.data.materials.clear()
    materials = []
    for index in range(count):
        material = bpy.data.materials.new(f"AGRT_Component_{index:02d}")
        color = PALETTE[index % len(PALETTE)]
        material.diffuse_color = color
        material.use_nodes = True
        principled = material.node_tree.nodes.get("Principled BSDF")
        if principled and "Base Color" in principled.inputs:
            principled.inputs["Base Color"].default_value = color
        if principled and "Roughness" in principled.inputs:
            principled.inputs["Roughness"].default_value = 0.65
        obj.data.materials.append(material)
        materials.append(material)
    return materials


def bbox_stats(points):
    min_v = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    max_v = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    dims = max_v - min_v
    center = (min_v + max_v) * 0.5
    return {
        "center": [round(center.x, 6), round(center.y, 6), round(center.z, 6)],
        "dimensions": [round(dims.x, 6), round(dims.y, 6), round(dims.z, 6)],
        "bbox_volume": round(max(dims.x, 0) * max(dims.y, 0) * max(dims.z, 0), 9),
    }


def component_report(obj, vertex_component, polygon_component, component_count):
    mesh = obj.data
    edge_counts = edge_use_counts(mesh)
    component_vertices = defaultdict(list)
    component_faces = Counter(polygon_component.values())
    component_edges = Counter()
    component_boundary = Counter()

    for vertex in mesh.vertices:
        component_vertices[vertex_component[vertex.index]].append(obj.matrix_world @ vertex.co)
    for edge in mesh.edges:
        comp = vertex_component[edge.vertices[0]]
        component_edges[comp] += 1
        key = tuple(sorted(edge.vertices[:]))
        if edge_counts.get(key) == 1:
            component_boundary[comp] += 1

    components = []
    for comp in range(component_count):
        points = component_vertices[comp]
        bbox = bbox_stats(points)
        dims = bbox["dimensions"]
        longest = max(dims) or 1.0
        shortest = min(value for value in dims if value > 0) if any(value > 0 for value in dims) else 0.0
        components.append(
            {
                "component": comp,
                "vertices": len(points),
                "edges": component_edges[comp],
                "faces": component_faces[comp],
                "boundary_edges": component_boundary[comp],
                "bbox": bbox,
                "longest_to_shortest": round(longest / max(shortest, 1e-6), 3),
            }
        )
    return sorted(components, key=lambda item: item["faces"], reverse=True)


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    obj = bpy.data.objects.get(args.object)
    if obj is None:
        raise ValueError(f"Object not found: {args.object}")
    mesh = obj.data
    vertex_component, polygon_component, count = component_ids(mesh)
    ensure_component_materials(obj, count)
    for polygon in mesh.polygons:
        polygon.material_index = polygon_component[polygon.index]

    components = component_report(obj, vertex_component, polygon_component, count)
    renders = render_views([obj], output_dir / "renders", "component_probe", resolution=args.resolution)
    blend_path = output_dir / "component_probe.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": obj.name,
        "component_count": count,
        "components": components,
        "renders": renders,
        "candidate_blend": str(blend_path),
    }
    report_path = output_dir / "component_probe_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(report_path), "component_count": count, "top_components": components[:5]}))


if __name__ == "__main__":
    main()
