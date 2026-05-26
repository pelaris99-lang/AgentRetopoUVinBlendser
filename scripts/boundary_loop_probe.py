from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "addon"))

from grace_agent_retopo.qa_render import render_views  # noqa: E402
from grace_agent_retopo.uv_overlay import create_edge_overlay  # noqa: E402


PALETTE = [
    (1.0, 0.08, 0.04, 1.0),
    (0.05, 0.35, 1.0, 1.0),
    (0.12, 0.8, 0.28, 1.0),
    (1.0, 0.7, 0.05, 1.0),
    (0.75, 0.25, 1.0, 1.0),
    (0.0, 0.8, 0.8, 1.0),
]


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


def boundary_components(boundary_edges):
    adjacency = defaultdict(set)
    for a, b in boundary_edges:
        adjacency[a].add(b)
        adjacency[b].add(a)

    unvisited = set(boundary_edges)
    components = []
    while unvisited:
        seed = next(iter(unvisited))
        queue = deque([seed])
        edges = set()
        vertices = set()
        while queue:
            edge = tuple(sorted(queue.popleft()))
            if edge not in unvisited:
                continue
            unvisited.remove(edge)
            edges.add(edge)
            vertices.update(edge)
            for vertex in edge:
                for other in adjacency[vertex]:
                    next_edge = tuple(sorted((vertex, other)))
                    if next_edge in unvisited:
                        queue.append(next_edge)
        degrees = Counter()
        for a, b in edges:
            degrees[a] += 1
            degrees[b] += 1
        closed = bool(edges) and all(degree == 2 for degree in degrees.values())
        components.append({"edges": sorted(edges), "vertices": sorted(vertices), "closed": closed})
    return components


def loop_stats(obj, component, index):
    mesh = obj.data
    world_points = [obj.matrix_world @ mesh.vertices[vertex].co for vertex in component["vertices"]]
    if not world_points:
        center = Vector((0, 0, 0))
        dims = Vector((0, 0, 0))
    else:
        min_v = Vector((min(p.x for p in world_points), min(p.y for p in world_points), min(p.z for p in world_points)))
        max_v = Vector((max(p.x for p in world_points), max(p.y for p in world_points), max(p.z for p in world_points)))
        center = (min_v + max_v) * 0.5
        dims = max_v - min_v
    length = 0.0
    for a, b in component["edges"]:
        length += ((obj.matrix_world @ mesh.vertices[a].co) - (obj.matrix_world @ mesh.vertices[b].co)).length
    longest = max(dims.x, dims.y, dims.z, 1e-6)
    shortest = min((value for value in (dims.x, dims.y, dims.z) if value > 1e-7), default=0.0)
    return {
        "loop": index,
        "edge_count": len(component["edges"]),
        "vertex_count": len(component["vertices"]),
        "closed": component["closed"],
        "length": round(length, 6),
        "center": [round(center.x, 6), round(center.y, 6), round(center.z, 6)],
        "dimensions": [round(dims.x, 6), round(dims.y, 6), round(dims.z, 6)],
        "longest_to_shortest": round(longest / max(shortest, 1e-6), 3),
    }


def main():
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    obj = bpy.data.objects.get(args.object)
    if obj is None:
        raise ValueError(f"Object not found: {args.object}")

    counts = edge_use_counts(obj.data)
    boundary_edges = sorted(key for key, count in counts.items() if count == 1)
    components = boundary_components(boundary_edges)
    loops = [loop_stats(obj, component, index) for index, component in enumerate(components)]
    loops.sort(key=lambda item: item["edge_count"], reverse=True)

    overlays = []
    for index, component in enumerate(components[:24]):
        color = PALETTE[index % len(PALETTE)]
        overlays.append(
            create_edge_overlay(
                obj,
                component["edges"],
                f"AGRT_Boundary_Loop_{index:02d}_{obj.name}",
                f"AGRT_Boundary_Loop_Material_{index:02d}",
                color,
            )
        )

    renders = render_views([obj] + overlays, output_dir / "renders", "boundary_loop_probe", resolution=args.resolution)
    blend_path = output_dir / "boundary_loop_probe.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "blend": bpy.data.filepath,
        "object": obj.name,
        "boundary_edge_count": len(boundary_edges),
        "loop_count": len(components),
        "loops": loops,
        "renders": renders,
        "candidate_blend": str(blend_path),
    }
    report_path = output_dir / "boundary_loop_probe_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(report_path), "boundary_edge_count": len(boundary_edges), "loop_count": len(components), "largest_loops": loops[:6]}))


if __name__ == "__main__":
    main()
